#!/usr/bin/env python3
"""
fetchCopperGoldRatio.py
========================
Backfills daily closes for CPER (United States Copper Index Fund) and GLD
(SPDR Gold Shares) via Alpaca feed=sip (confirmed paid/full-history access,
see Oct 30 2026 feed audit) for the copper_gold_ratio_growth_signal candidate.
Same fetch pattern as fetchGlobalOvernightLeadlag.py / fetchStockBondCorr.py.

Output: outputs/markets/cache/copper_gold_etfs.csv
Columns: date, CPER_close, GLD_close, cu_gold_ratio

Usage:
  venv/bin/python3 python/fetchCopperGoldRatio.py
"""
import os
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv(os.path.expanduser("~/discordBot/.env"))
API_KEY = os.getenv("APCA_API_KEY_ID", "").strip()
API_SECRET = os.getenv("APCA_API_SECRET_KEY", "").strip()
HEADERS = {"APCA-API-KEY-ID": API_KEY, "APCA-API-SECRET-KEY": API_SECRET}
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/copper_gold_etfs.csv")

TICKERS = ["CPER", "GLD"]
START = "2002-01-01"


def fetch(symbol, start, end):
    rows = []
    params = {"symbols": symbol, "timeframe": "1Day", "start": start, "end": end,
              "limit": 10000, "feed": "sip", "adjustment": "all"}
    token = None
    while True:
        if token:
            params["page_token"] = token
        r = requests.get("https://data.alpaca.markets/v2/stocks/bars", headers=HEADERS, params=params, timeout=30)
        d = r.json()
        rows.extend(d.get("bars", {}).get(symbol, []))
        token = d.get("next_page_token")
        if not token:
            break
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["t"]).dt.strftime("%Y-%m-%d")
    return df[["date", "c"]].rename(columns={"c": f"{symbol}_close"})


def main():
    import datetime as dt
    end = dt.date.today().isoformat()
    dfs = []
    for t in TICKERS:
        df = fetch(t, START, end)
        print(f"{t}: {len(df)} rows, {df.date.min()} - {df.date.max()}" if len(df) else f"{t}: NO DATA")
        dfs.append(df)
    merged = dfs[0]
    for df in dfs[1:]:
        merged = merged.merge(df, on="date", how="outer")
    merged = merged.sort_values("date").reset_index(drop=True)
    merged["cu_gold_ratio"] = merged["CPER_close"] / merged["GLD_close"]
    merged.to_csv(OUT_PATH, index=False)
    print(f"\nWrote {OUT_PATH}: {len(merged)} rows")


if __name__ == "__main__":
    main()
