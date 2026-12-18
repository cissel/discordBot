#!/usr/bin/env python3
"""
fetchSpyVolumeBars.py
=========================
Backfills daily close + volume for SPY via Alpaca feed=sip (confirmed
paid/full-history access, see Oct 30 2026 feed audit; same fetch pattern as
fetchFactorRotation.py / fetchStockBondCorr.py) for the
amihud_illiquidity_premium candidate. spy_gex_daily.csv has SPX price only
(no volume); spy_short_volume_daily.csv has total_volume but only since
2018-08-01 (FINRA CNMS start). SPY sip history starts 2016-01-04, matching
this program's other lower-start ETF studies (CPER/RSP/HYG/LQD etc).

Output: outputs/markets/cache/spy_volume_bars.csv
Columns: date, SPY_close, SPY_volume, SPY_dollar_volume

Usage:
  venv/bin/python3 python/fetchSpyVolumeBars.py
"""
import os
import datetime as dt
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv(os.path.expanduser("~/discordBot/.env"))
API_KEY = os.getenv("APCA_API_KEY_ID", "").strip()
API_SECRET = os.getenv("APCA_API_SECRET_KEY", "").strip()
HEADERS = {"APCA-API-KEY-ID": API_KEY, "APCA-API-SECRET-KEY": API_SECRET}
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/spy_volume_bars.csv")

SYMBOL = "SPY"
START = "2011-01-01"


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
    df = df.rename(columns={"c": f"{symbol}_close", "v": f"{symbol}_volume"})
    return df[["date", f"{symbol}_close", f"{symbol}_volume"]]


def main():
    end = dt.date.today().isoformat()
    df = fetch(SYMBOL, START, end)
    print(f"{SYMBOL}: {len(df)} rows, {df.date.min()} - {df.date.max()}" if len(df) else f"{SYMBOL}: NO DATA")
    df[f"{SYMBOL}_dollar_volume"] = df[f"{SYMBOL}_close"] * df[f"{SYMBOL}_volume"]
    df = df.sort_values("date").reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"\nWrote {OUT_PATH}: {len(df)} rows")


if __name__ == "__main__":
    main()
