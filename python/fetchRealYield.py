#!/usr/bin/env python3
"""
fetchRealYield.py
=====================
Backfills the 10-year TIPS real yield (FRED DFII10, free, no key) for the
real_yield_tips_regime candidate.

Output: outputs/markets/cache/real_yield.csv
Columns: date, dfii10

Usage:
  venv/bin/python3 python/fetchRealYield.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFII10"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/real_yield.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/ry_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/ry_raw.csv")
    df.columns = ["date", "dfii10"]
    df["dfii10"] = pd.to_numeric(df["dfii10"], errors="coerce")
    df = df.dropna(subset=["dfii10"]).reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min()} - {df.date.max()}")


if __name__ == "__main__":
    main()
