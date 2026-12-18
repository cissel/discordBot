#!/usr/bin/env python3
"""
fetchBuffettIndicator.py
=========================
Backfills the inputs for the buffett_indicator_valuation candidate:
  1. Nonfinancial Corporate Business; Corporate Equities; Liability, Level
     (FRED NCBEILQ027S) - the Z.1 Financial Accounts market-value-of-equity
     series FRED still maintains (quarterly, $ billions, not seasonally adj).
  2. Nominal GDP (FRED GDP, quarterly, $ billions, SAAR).

Buffett Indicator = NCBEILQ027S / GDP * 100 (a %, analogous to the classic
"total market cap / GDP" framing using the best free FRED proxy for total
market cap since Wilshire 5000 was discontinued on FRED in 2024).

Output: outputs/markets/cache/buffett_indicator.csv
Columns: date (quarter-start), equity_value, gdp, buffett_ratio

Usage:
  venv/bin/python3 python/fetchBuffettIndicator.py
"""
import os
import requests
import pandas as pd

EQUITY_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=NCBEILQ027S"
GDP_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDP"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/buffett_indicator.csv")


def fetch_fred(url, tmp_path, col_name):
    r = requests.get(url, timeout=30, headers={'User-Agent': 'Mozilla/5.0'})
    r.raise_for_status()
    with open(tmp_path, "w") as f:
        f.write(r.text)
    df = pd.read_csv(tmp_path)
    df.columns = ["date", col_name]
    df["date"] = pd.to_datetime(df["date"])
    df[col_name] = pd.to_numeric(df[col_name], errors="coerce")
    df = df.dropna(subset=[col_name]).reset_index(drop=True)
    return df


def main():
    eq = fetch_fred(EQUITY_URL, "/tmp/ncbeilq027s_raw.csv", "equity_value")
    gdp = fetch_fred(GDP_URL, "/tmp/gdp_raw.csv", "gdp")

    merged = pd.merge(eq, gdp, on="date", how="inner")
    # NCBEILQ027S is in MILLIONS of dollars; GDP is in BILLIONS of dollars
    # (both per FRED's own series metadata) - convert equity_value to
    # billions before taking the ratio, else the ratio is off by 1000x.
    merged["buffett_ratio"] = (merged["equity_value"] / 1000.0) / merged["gdp"] * 100.0
    merged = merged.sort_values("date").reset_index(drop=True)
    merged.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(merged)} rows, {merged.date.min()} - {merged.date.max()}")
    print(merged.tail(8).to_string(index=False))


if __name__ == "__main__":
    main()
