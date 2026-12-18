#!/usr/bin/env python3
"""
fetchYieldCurve.py
=====================
Backfills the 10y-2y and 10y-3mo Treasury yield spreads (FRED T10Y2Y,
T10Y3M, free, no key) for the yield_curve_inversion_regime candidate.

Output: outputs/markets/cache/yield_curve.csv
Columns: date, t10y2y, t10y3m

Usage:
  venv/bin/python3 python/fetchYieldCurve.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=T10Y2Y,T10Y3M"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/yield_curve.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/yc_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/yc_raw.csv")
    df.columns = ["date", "t10y2y", "t10y3m"]
    df["t10y2y"] = pd.to_numeric(df["t10y2y"], errors="coerce")
    df["t10y3m"] = pd.to_numeric(df["t10y3m"], errors="coerce")
    df = df.dropna(subset=["t10y2y", "t10y3m"], how="all").reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min()} - {df.date.max()}")


if __name__ == "__main__":
    main()
