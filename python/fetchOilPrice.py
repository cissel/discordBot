#!/usr/bin/env python3
"""
fetchOilPrice.py
=====================
Backfills WTI crude oil spot price (FRED DCOILWTICO, free, no key) for the
oil_price_shock_regime candidate.

Output: outputs/markets/cache/oil_price_wti.csv
Columns: date, wti

Usage:
  venv/bin/python3 python/fetchOilPrice.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILWTICO"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/oil_price_wti.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/oil_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/oil_raw.csv")
    df.columns = ["date", "wti"]
    df["wti"] = pd.to_numeric(df["wti"], errors="coerce")
    df = df.dropna(subset=["wti"]).reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min()} - {df.date.max()}")


if __name__ == "__main__":
    main()
