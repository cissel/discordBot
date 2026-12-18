#!/usr/bin/env python3
"""
fetchCreditRatioETFs.py
=========================
Backfills daily closes for HYG (iShares high-yield corporate bond ETF,
inception 2007-04) and LQD (iShares investment-grade corporate bond ETF,
inception 2002-07) via Alpaca feed=sip (confirmed paid/full-history access,
see Oct 30 2026 feed audit) for the credit_equity_leadership candidate.
SPY itself is already cached in spy_gex_daily.csv.

Output: outputs/markets/cache/credit_ratio_etfs.csv
Columns: date, HYG_close, LQD_close

Usage:
  venv/bin/python3 python/fetchCreditRatioETFs.py
"""
import os
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv(os.path.expanduser("~/discordBot/.env"))
API_KEY = os.getenv("APCA_API_KEY_ID", "").strip()
API_SECRET = os.getenv("APCA_API_SECRET_KEY", "").strip()
HEADERS = {"APCA-API-KEY-ID": API_KEY, "APCA-API-SECRET-KEY": API_SECRET}
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/credit_ratio_etfs.csv")

TICKERS = ["HYG", "LQD"]
START = "2006-01-01"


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
    merged.to_csv(OUT_PATH, index=False)
    print(f"\nWrote {OUT_PATH}: {len(merged)} rows")


if __name__ == "__main__":
    main()
