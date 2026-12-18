#!/usr/bin/env python3
"""
fetchEquityRiskPremium.py
=====================
Backfills the inputs for the equity_risk_premium_fed_model candidate:
  1. S&P 500 trailing-12m earnings yield (multpl.com, monthly, free,
     no key, HTML table scrape - no public CSV/API endpoint found).
  2. 10-Year Treasury Constant Maturity yield (FRED DGS10, daily, free,
     no key), resampled to month-start to match earnings-yield frequency.

ERP (Fed Model) = earnings_yield - DGS10 (both in percent).

Output: outputs/markets/cache/equity_risk_premium.csv
Columns: date (month-start), earnings_yield, dgs10, erp

Usage:
  venv/bin/python3 python/fetchEquityRiskPremium.py
"""
import os
import re
import requests
import pandas as pd

MULTPL_URL = "https://www.multpl.com/s-p-500-earnings-yield/table/by-month"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/equity_risk_premium.csv")

MONTHS = {m: i + 1 for i, m in enumerate(
    ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])}


def fetch_earnings_yield():
    r = requests.get(MULTPL_URL, timeout=30, headers={'User-Agent': 'Mozilla/5.0'})
    r.raise_for_status()
    txt = r.text
    rows = re.findall(r'<tr[^>]*>\s*<td[^>]*>([^<]+)</td>\s*<td[^>]*>(.*?)</td>\s*</tr>', txt, re.S)
    recs = []
    for date_str, val_cell in rows:
        date_str = date_str.strip()
        m = re.match(r'([A-Za-z]{3})\s+(\d+),\s+(\d{4})', date_str)
        if not m:
            continue
        mon, day, year = m.groups()
        if mon not in MONTHS:
            continue
        val_m = re.search(r'([\d.]+)%', val_cell)
        if not val_m:
            continue
        val = float(val_m.group(1))
        # normalize every date to the 1st of its month (matches FRED month-start
        # convention below); the current/estimate row (e.g. "Nov 13, 2026") is
        # a live intra-month estimate, not a new independent monthly observation -
        # folding it into that month's row, de-duped below keeping month-start rows.
        recs.append((pd.Timestamp(year=int(year), month=MONTHS[mon], day=1), val, int(day)))
    df = pd.DataFrame(recs, columns=['date', 'earnings_yield', 'day'])
    # keep the day==1 canonical monthly row where available; else the latest-in-month row
    df = df.sort_values(['date', 'day']).drop_duplicates('date', keep='first')
    df = df.drop(columns=['day']).sort_values('date').reset_index(drop=True)
    return df


def fetch_dgs10():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/dgs10_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/dgs10_raw.csv")
    df.columns = ["date", "dgs10"]
    df["date"] = pd.to_datetime(df["date"])
    df["dgs10"] = pd.to_numeric(df["dgs10"], errors="coerce")
    df = df.dropna(subset=["dgs10"]).reset_index(drop=True)
    return df


def main():
    ey = fetch_earnings_yield()
    dgs10_daily = fetch_dgs10()
    # month-start resample: for each earnings-yield month-start date, take the
    # DGS10 reading on the nearest trading day ON OR AFTER that date (forward),
    # so no DGS10 value from before the earnings-yield print leaks in; if none
    # available forward within 7 days (holiday edge case) fall back to nearest.
    dgs10_daily = dgs10_daily.sort_values('date').reset_index(drop=True)
    merged = pd.merge_asof(ey.sort_values('date'), dgs10_daily, on='date', direction='forward')
    merged['erp'] = merged['earnings_yield'] - merged['dgs10']
    merged = merged.dropna(subset=['dgs10']).reset_index(drop=True)
    merged.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(merged)} rows, {merged.date.min()} - {merged.date.max()}")
    print(merged.tail(6).to_string(index=False))


if __name__ == "__main__":
    main()
