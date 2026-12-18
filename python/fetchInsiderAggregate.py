#!/usr/bin/env python3
"""
fetchInsiderAggregate.py
===========================
Downloads SEC's quarterly Insider Transactions Data Sets (Forms 3/4/5,
https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets,
free, no key) from 2011 Q2 through the latest available quarter (matches
this repo's SPX price history start, spy_gex_daily.csv ~2011-05-02), and
aggregates MARKET-WIDE open-market insider purchase/sale dollar volume by
FILING_DATE (not transaction date -- filing date is what the market can
actually observe; using it avoids any lookahead even though this script
processes a quarterly batch release after the fact. A live version of this
signal would need continuous Form-4 monitoring, e.g. EDGAR full-text search
RSS, since the quarterly data sets are themselves released well after the
fact -- flagged here, not hidden, since it matters for live-feasibility
even though it does NOT invalidate the hypothesis-test backtest below).

Methodology (Seyhun 1988/1992, Lakonishok & Lee 2001 Net Purchase Ratio):
only OPEN-MARKET purchases (TRANS_CODE='P') and open-market sales
(TRANS_CODE='S') count -- excludes option exercises (M), grants/awards (A),
gifts (G), tax withholding (F), and all other non-discretionary codes, since
those are not informative voluntary trades.

Disk-conscious: downloads one quarter zip at a time, extracts only
SUBMISSION.tsv (small, accession->filing_date map) and NONDERIV_TRANS.tsv
(the transactions), aggregates, deletes the zip+extracted files, moves on.
Resumable: skips quarters already aggregated into the output cache.

Output: outputs/markets/cache/insider_aggregate.csv
Columns: date (filing_date), purchase_dollars, sale_dollars, purchase_count, sale_count

Usage:
  venv/bin/python3 python/fetchInsiderAggregate.py
"""
import os
import io
import csv
import sys
import time
import zipfile
import datetime as dt

import requests

CACHE = os.path.expanduser("~/discordBot/outputs/markets/cache")
OUT_PATH = os.path.join(CACHE, "insider_aggregate.csv")
TMP_DIR = "/home/jhcv/.hermes/cache/scratch/insider_fetch"
os.makedirs(CACHE, exist_ok=True)
os.makedirs(TMP_DIR, exist_ok=True)

UA = "discordBot structural-edge research (contact: jhcv, non-commercial academic use)"
HEADERS = {"User-Agent": UA}

START_Y, START_Q = 2011, 2
END_Y, END_Q = 2026, 3
# path changed partway through 2026 -- SEC moved the hosting directory
NEW_PATH_QUARTERS = {(2026, 2), (2026, 3)}


def quarter_list():
    out = []
    y, q = START_Y, START_Q
    while (y, q) <= (END_Y, END_Q):
        out.append((y, q))
        q += 1
        if q > 4:
            q = 1
            y += 1
    return out


def url_for(y, q):
    sub = "datastandardsinnovation" if (y, q) in NEW_PATH_QUARTERS else "structureddata"
    return f"https://www.sec.gov/files/{sub}/data/insider-transactions-data-sets/{y}q{q}_form345.zip"


def parse_date(s):
    # format: "31-JAN-2019"
    s = s.strip()
    if not s:
        return None
    try:
        return dt.datetime.strptime(s, "%d-%b-%Y").date().isoformat()
    except ValueError:
        return None


def process_quarter(y, q):
    url = url_for(y, q)
    zpath = os.path.join(TMP_DIR, f"{y}q{q}.zip")
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=60)
            if r.status_code == 200 and len(r.content) > 1000:
                with open(zpath, "wb") as f:
                    f.write(r.content)
                break
            print(f"    {y}Q{q}: HTTP {r.status_code}, len={len(r.content)}, retrying...")
            time.sleep(2)
        except Exception as e:
            print(f"    {y}Q{q}: {e}, retrying...")
            time.sleep(2)
    else:
        print(f"    {y}Q{q}: FAILED after retries, skipping")
        return {}

    accession_filing = {}
    agg = {}  # date -> [purchase_dollars, sale_dollars, purchase_count, sale_count]
    try:
        with zipfile.ZipFile(zpath) as zf:
            with zf.open("SUBMISSION.tsv") as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter="\t")
                for row in reader:
                    fd = parse_date(row.get("FILING_DATE", ""))
                    if fd:
                        accession_filing[row["ACCESSION_NUMBER"]] = fd

            with zf.open("NONDERIV_TRANS.tsv") as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter="\t")
                for row in reader:
                    code = (row.get("TRANS_CODE") or "").strip()
                    if code not in ("P", "S"):
                        continue
                    fd = accession_filing.get(row["ACCESSION_NUMBER"])
                    if not fd:
                        continue
                    try:
                        shares = float(row.get("TRANS_SHARES") or 0)
                        price = float(row.get("TRANS_PRICEPERSHARE") or 0)
                    except ValueError:
                        continue
                    if shares <= 0 or price <= 0:
                        continue
                    dollars = shares * price
                    rec = agg.setdefault(fd, [0.0, 0.0, 0, 0])
                    if code == "P":
                        rec[0] += dollars
                        rec[2] += 1
                    else:
                        rec[1] += dollars
                        rec[3] += 1
    except (KeyError, zipfile.BadZipFile) as e:
        print(f"    {y}Q{q}: parse error {e}, skipping")
    finally:
        if os.path.exists(zpath):
            os.remove(zpath)
    return agg


def main():
    done_dates = set()
    if os.path.exists(OUT_PATH):
        with open(OUT_PATH) as f:
            r = csv.DictReader(f)
            done_dates = {row["date"] for row in r}
    done_quarters = set()
    for d in done_dates:
        y, m = int(d[:4]), int(d[5:7])
        done_quarters.add((y, (m - 1) // 3 + 1))

    quarters = quarter_list()
    write_header = not os.path.exists(OUT_PATH)
    with open(OUT_PATH, "a", newline="") as outf:
        writer = csv.writer(outf)
        if write_header:
            writer.writerow(["date", "purchase_dollars", "sale_dollars", "purchase_count", "sale_count"])
        for (y, q) in quarters:
            if (y, q) in done_quarters:
                print(f"[{y}Q{q}] already done, skip")
                continue
            print(f"[{y}Q{q}] fetching...")
            agg = process_quarter(y, q)
            for date in sorted(agg):
                p, s, pc, sc = agg[date]
                writer.writerow([date, round(p, 2), round(s, 2), pc, sc])
            outf.flush()
            print(f"[{y}Q{q}] {len(agg)} filing-days aggregated")

    print(f"\n[insider_aggregate] done -> {OUT_PATH}")


if __name__ == "__main__":
    main()
