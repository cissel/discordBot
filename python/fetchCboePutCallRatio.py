#!/usr/bin/env python3
"""
fetchCboePutCallRatio.py
=========================
Downloads and stitches together Cboe's free historical Total/Index/Equity
Put/Call Ratio CSV archives into one daily series.

Cboe publishes these as several non-overlapping-but-adjacent free CDN files
(no key, no login) rather than one continuous series:
  - pcratioarchive.csv   : TOTAL only 1995-09-27..2003-12-31, INDEX/EQUITY
                           from 2003-10-21..2003-12-31
  - totalpcarchive.csv / indexpcarchive.csv / equitypcarchive.csv
                         : TOTAL/INDEX/EQUITY, 2003-10-17..2012-06-07
  - totalpc.csv / indexpc.csv / equitypc.csv
                         : TOTAL/INDEX/EQUITY, 2006-11-01..2019-10-04

IMPORTANT LIMITATION (documented, not hidden): Cboe has NOT published a free
continuation of this series past 2019-10-04. Starting Sept 2019 they moved
historical options volume behind the "Historical Options Data" per-symbol
query tool, and full put/call ratio history now requires a paid Cboe
DataShop subscription. The live "Daily Market Statistics" page
(cboe.com/us/options/market_statistics/daily/?dt=YYYY-MM-DD) does show a
single day's ratio at a time, but it sits behind Cloudflare bot-management
(blocks plain HTTP/requests clients; only a full JS-executing browser
session gets through), making a multi-year daily backfill impractical as a
"moderate effort, no paywall" fetch script. So this cache covers
1995/2003-10-04/2019-10-04 only -- the 2019-2026 modern-market period
(including COVID) is NOT in this data. Any study using this file must state
that limitation up front.

Output: outputs/markets/cache/cboe_putcall_ratio.csv
Columns: date, total_pc, index_pc, equity_pc
  (ratio = puts/calls; higher = more put volume relative to calls)

Usage:
  venv/bin/python3 python/fetchCboePutCallRatio.py
"""
import os
import sys
import requests
import pandas as pd

BASE_DIR = os.path.expanduser("~/discordBot")
OUT_PATH = os.path.join(BASE_DIR, "outputs", "markets", "cache", "cboe_putcall_ratio.csv")
CDN = "https://cdn.cboe.com/resources/options/volume_and_call_put_ratios"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
TIMEOUT = 30


def _get(name):
    url = f"{CDN}/{name}.csv"
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return r.text


def _pcratioarchive():
    """1995-09-27 .. 2003-12-31, TOTAL from 1995, INDEX/EQUITY from 2003-10-21."""
    from io import StringIO
    txt = _get("pcratioarchive")
    df = pd.read_csv(StringIO(txt), skiprows=5, header=None,
                      names=["date", "total_pc", "index_pc", "equity_pc", "extra"],
                      encoding="latin1")
    df = df[["date", "total_pc", "index_pc", "equity_pc"]]
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return df.dropna(subset=["date"])


def _ratio_archive(name, ratio_col_out):
    """2003-10-17 .. 2012-06-07 single-product archive files."""
    from io import StringIO
    txt = _get(name)
    df = pd.read_csv(StringIO(txt), skiprows=2, encoding="latin1")
    df.columns = [c.strip() for c in df.columns]
    date_col = df.columns[0]
    ratio_col = [c for c in df.columns if "Ratio" in c][0]
    out = df[[date_col, ratio_col]].rename(columns={date_col: "date", ratio_col: ratio_col_out})
    out["date"] = pd.to_datetime(out["date"], errors="coerce")
    return out.dropna(subset=["date"])


def _ratio_recent(name, ratio_col_out):
    """2006-11-01 .. 2019-10-04 single-product 'recent' files."""
    from io import StringIO
    txt = _get(name)
    df = pd.read_csv(StringIO(txt), skiprows=2, encoding="latin1")
    df.columns = [c.strip() for c in df.columns]
    date_col = df.columns[0]
    ratio_col = [c for c in df.columns if "Ratio" in c][0]
    out = df[[date_col, ratio_col]].rename(columns={date_col: "date", ratio_col: ratio_col_out})
    out["date"] = pd.to_datetime(out["date"], errors="coerce")
    return out.dropna(subset=["date"])


def build():
    pieces = {"total_pc": [], "index_pc": [], "equity_pc": []}

    base = _pcratioarchive()
    for col in pieces:
        pieces[col].append(base[["date", col]].dropna(subset=[col]))

    arch_total = _ratio_archive("totalpcarchive", "total_pc")
    arch_index = _ratio_archive("indexpcarchive", "index_pc")
    arch_equity = _ratio_archive("equitypcarchive", "equity_pc")
    pieces["total_pc"].append(arch_total)
    pieces["index_pc"].append(arch_index)
    pieces["equity_pc"].append(arch_equity)

    rec_total = _ratio_recent("totalpc", "total_pc")
    rec_index = _ratio_recent("indexpc", "index_pc")
    rec_equity = _ratio_recent("equitypc", "equity_pc")
    pieces["total_pc"].append(rec_total)
    pieces["index_pc"].append(rec_index)
    pieces["equity_pc"].append(rec_equity)

    # For each ratio column: concat oldest-source-first, then newest-source-last,
    # drop_duplicates(keep='last') so the most-recently-appended (=most authoritative
    # for that date range, since recent files supersede archive files on overlap) wins.
    merged = None
    for col, dfs in pieces.items():
        allc = pd.concat(dfs, ignore_index=True).sort_values("date")
        allc = allc.drop_duplicates(subset="date", keep="last")[["date", col]]
        merged = allc if merged is None else merged.merge(allc, on="date", how="outer")

    merged = merged.sort_values("date").reset_index(drop=True)
    merged["date"] = merged["date"].dt.strftime("%Y-%m-%d")
    return merged


def main():
    df = build()
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df['date'].min()} -> {df['date'].max()}")
    print(df.tail(3))
    print("\nNOTE: free Cboe CDN coverage ends 2019-10-04. No free continuation to present exists")
    print("(post-2019 requires paid Cboe DataShop, or an impractical Cloudflare-gated per-day scrape).")


if __name__ == "__main__":
    main()
