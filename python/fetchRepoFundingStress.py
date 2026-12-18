#!/usr/bin/env python3
"""
fetchRepoFundingStress.py
===========================
Backfills overnight secured/unsecured funding rate series for the
repo_funding_stress candidate (FRED, free, no key):
  SOFR  - Secured Overnight Financing Rate (since 2018-04-03)
  EFFR  - Effective Federal Funds Rate (since 2000-07-03, used as the
          longer-history unsecured-rate baseline for the SOFR-EFFR spread)
  IORB  - Interest Rate on Reserve Balances (since 2021-07-29, the Fed's
          administered ceiling rate; SOFR trading above IORB is the
          textbook definition of a repo-market technical dislocation)

NOTE on FRED multi-series CSV format: fredgraph.csv?id=SOFR,IORB,EFFR
returns a ZIP archive (not plain CSV) when series have different native
publication-frequency groupings -- SOFR+EFFR land in 'daily.csv', IORB
(grouped under FRED's internal "daily, 7-day" bucket) lands in a second
member 'daily,_7-day.csv' inside the same zip. Both are extracted and
outer-merged on date here.

Output: outputs/markets/cache/repo_funding_stress.csv
Columns: date, sofr, effr, iorb

Usage:
  venv/bin/python3 python/fetchRepoFundingStress.py
"""
import io
import os
import zipfile

import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=SOFR,IORB,EFFR"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/repo_funding_stress.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = z.namelist()
    daily_name = next(n for n in names if n == "daily.csv")
    other_name = next(n for n in names if n != "daily.csv" and n != "README.txt")

    with z.open(daily_name) as f:
        d1 = pd.read_csv(f)
    with z.open(other_name) as f:
        d2 = pd.read_csv(f)

    d1["observation_date"] = pd.to_datetime(d1["observation_date"])
    d2["observation_date"] = pd.to_datetime(d2["observation_date"])
    df = d1.merge(d2, on="observation_date", how="outer").sort_values("observation_date")
    df = df.rename(columns={"observation_date": "date", "SOFR": "sofr", "EFFR": "effr", "IORB": "iorb"})
    for c in ["sofr", "effr", "iorb"]:
        if c not in df.columns:
            df[c] = pd.NA
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[["date", "sofr", "effr", "iorb"]]
    # drop pure-future placeholder rows (FRED sometimes lists IORB a few
    # days/weeks forward since it's an administered rate known in advance)
    today = pd.Timestamp.today().normalize()
    df = df[df["date"] <= today]
    df = df.dropna(subset=["sofr", "effr", "iorb"], how="all").reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min().date()} - {df.date.max().date()}")
    print(f"  sofr non-null: {df['sofr'].notna().sum()} from {df.dropna(subset=['sofr'])['date'].min().date()}")
    print(f"  effr non-null: {df['effr'].notna().sum()} from {df.dropna(subset=['effr'])['date'].min().date()}")
    print(f"  iorb non-null: {df['iorb'].notna().sum()} from {df.dropna(subset=['iorb'])['date'].min().date()}")


if __name__ == "__main__":
    main()
