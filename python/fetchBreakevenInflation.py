#!/usr/bin/env python3
"""
fetchBreakevenInflation.py
=====================
Backfills the 10-year breakeven inflation rate (FRED T10YIE = DGS10 nominal
yield minus DFII10 TIPS real yield, computed and published directly by FRED)
for the ten_year_breakeven_inflation candidate. Free, no key.

Output: outputs/markets/cache/breakeven_inflation.csv
Columns: date, t10yie

Usage:
  venv/bin/python3 python/fetchBreakevenInflation.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=T10YIE"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/breakeven_inflation.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/t10yie_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/t10yie_raw.csv")
    df.columns = ["date", "t10yie"]
    df["t10yie"] = pd.to_numeric(df["t10yie"], errors="coerce")
    df = df.dropna(subset=["t10yie"]).reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min()} - {df.date.max()}")


if __name__ == "__main__":
    main()
