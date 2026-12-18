#!/usr/bin/env python3
"""
fetchSoxlTqqq5min.py
========================
One-off research fetch (not a production cron script): 5-min SOXL + TQQQ
bars via Alpaca sip feed, as far back as available, for James's requested
intraday mean-reversion premise test (2026-10-30): does accumulating on
downswings / distributing on upswings have real empirical legs for these
specific leveraged-ETF MM-bot symbols, independent of the synthetic RL
training environment (which has zero real autocorrelation by construction)?

Output: outputs/markets/cache/{SOXL,TQQQ}_5min.csv
Columns: date (ET), open, high, low, close, volume, session

Run: /home/jhcv/discordBot/venv/bin/python3 python/fetchSoxlTqqq5min.py
"""
import os
import time
import datetime
import requests
import pandas as pd
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

load_dotenv(os.path.expanduser("~/discordBot/.env"))
API_KEY = os.getenv("APCA_API_KEY_ID", "").strip()
API_SECRET = os.getenv("APCA_API_SECRET_KEY", "").strip()
HEADERS = {"APCA-API-KEY-ID": API_KEY, "APCA-API-SECRET-KEY": API_SECRET}
ET = ZoneInfo("America/New_York")
OUT_DIR = os.path.expanduser("~/discordBot/outputs/markets/cache")


def fetch_symbol(symbol, start_date, end_date):
    url = f"https://data.alpaca.markets/v2/stocks/{symbol}/bars"
    params = {
        "timeframe": "5Min",
        "start": f"{start_date}T00:00:00Z",
        "end": f"{end_date}T00:00:00Z",
        "feed": "sip",
        "limit": 10000,
        "adjustment": "all",
    }
    all_bars = []
    while True:
        r = requests.get(url, headers=HEADERS, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        bars = data.get("bars") or []
        all_bars.extend(bars)
        token = data.get("next_page_token")
        if not token:
            break
        params["page_token"] = token
        time.sleep(0.2)
    if not all_bars:
        return pd.DataFrame()
    df = pd.DataFrame(all_bars)
    df = df.rename(columns={"t": "date", "o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
    df["date"] = pd.to_datetime(df["date"], utc=True).dt.tz_convert(ET)
    t = df["date"].dt.time
    df["session"] = "regular"
    df.loc[t < datetime.time(9, 30), "session"] = "pre"
    df.loc[t >= datetime.time(16, 0), "session"] = "post"
    df = df[["date", "open", "high", "low", "close", "volume", "session"]]
    return df


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    end = datetime.date.today().isoformat()
    start = "2020-01-01"  # sip individual-equity history is limited; script reports actual coverage
    for symbol in ["SOXL", "TQQQ"]:
        print(f"Fetching {symbol} 5-min bars {start} -> {end} (sip)...")
        df = fetch_symbol(symbol, start, end)
        if df.empty:
            print(f"  WARNING: no data for {symbol}")
            continue
        out_path = os.path.join(OUT_DIR, f"{symbol}_5min.csv")
        df.to_csv(out_path, index=False)
        print(f"  wrote {out_path}: {len(df)} bars, {df['date'].min()} -> {df['date'].max()}")


if __name__ == "__main__":
    main()
