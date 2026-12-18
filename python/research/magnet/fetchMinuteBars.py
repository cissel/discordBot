#!/usr/bin/env python3
"""
fetchMinuteBars.py (block-magnet research, Oct'26)
===================================================
Pulls RAW (unadjusted) 1-minute SIP bars from Alpaca for every ticker that
has block-print events, over the full event date range (+2 calendar days so
next-session horizons are covered). One parquet per ticker, resumable: a
ticker whose parquet already exists is skipped.

Raw adjustment on purpose: block prints are raw prices, and the earlier
daily-bar study showed dividend adjustment poisons the above/below label.

Output: ~/discordBot/outputs/research/magnet/bars_1min/<TICKER>.parquet
        columns: ts (UTC), open, high, low, close, volume, vwap, n
"""
import os
import sys
import time
from datetime import date, datetime, timedelta

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv(os.path.expanduser("~/discordBot/.env"))
API_KEY = os.getenv("APCA_API_KEY_ID", "").strip()
API_SECRET = os.getenv("APCA_API_SECRET_KEY", "").strip()
if not API_KEY or not API_SECRET:
    print("ERROR: Alpaca credentials not found", file=sys.stderr)
    sys.exit(1)
HEADERS = {"APCA-API-KEY-ID": API_KEY, "APCA-API-SECRET-KEY": API_SECRET}
BASE_URL = "https://data.alpaca.markets/v2"

ROOT = os.path.expanduser("~/discordBot")
OUT_DIR = os.path.join(ROOT, "outputs/research/magnet/bars_1min")
os.makedirs(OUT_DIR, exist_ok=True)
EVENT_FILES = [
    os.path.join(ROOT, "outputs/research/block_events.csv"),
    os.path.join(ROOT, "outputs/research/multiticker/block_events_multi.csv"),
]


def log(msg):
    print(f"[{datetime.now().isoformat(timespec='seconds')}] {msg}", flush=True)


def fetch_minute_bars(ticker, start, end):
    url = f"{BASE_URL}/stocks/{ticker}/bars"
    params = dict(timeframe="1Min", start=str(start), end=str(end),
                  adjustment="raw", feed="sip", limit=10000)
    rows, page_token, n_pages = [], None, 0
    while True:
        if page_token:
            params["page_token"] = page_token
        for attempt in range(5):
            try:
                resp = requests.get(url, headers=HEADERS, params=params, timeout=60)
                if resp.status_code == 429:
                    time.sleep(2 + attempt * 2)
                    continue
                resp.raise_for_status()
                break
            except requests.RequestException as exc:
                log(f"  [WARN] {ticker} page {n_pages}: {exc} (attempt {attempt+1})")
                time.sleep(2 + attempt * 2)
        else:
            log(f"  [ERROR] {ticker}: giving up on page {n_pages}")
            break
        data = resp.json()
        rows.extend(data.get("bars", []))
        n_pages += 1
        page_token = data.get("next_page_token")
        if n_pages % 20 == 0:
            log(f"  {ticker}: {n_pages} pages, {len(rows)} bars so far")
        if not page_token:
            break
        time.sleep(0.05)
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).rename(columns={"t": "ts", "o": "open", "h": "high", "l": "low",
                                             "c": "close", "v": "volume", "vw": "vwap", "n": "n"})
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    return df.sort_values("ts").reset_index(drop=True)


def main():
    ev = pd.concat([pd.read_csv(f, usecols=["ticker", "trade_date"]) for f in EVENT_FILES])
    ev["trade_date"] = pd.to_datetime(ev["trade_date"]).dt.date
    ranges = ev.groupby("ticker")["trade_date"].agg(["min", "max"])
    log(f"{len(ranges)} tickers to pull")
    for ticker, r in ranges.iterrows():
        out = os.path.join(OUT_DIR, f"{ticker}.parquet")
        if os.path.exists(out):
            log(f"{ticker}: exists, skip")
            continue
        start = r["min"] - timedelta(days=1)
        end = r["max"] + timedelta(days=3)
        log(f"{ticker}: pulling {start} .. {end}")
        t0 = time.time()
        df = fetch_minute_bars(ticker, start, end)
        if df.empty:
            log(f"  [ERROR] {ticker}: no bars returned")
            continue
        df.to_parquet(out, index=False)
        log(f"  {ticker}: {len(df)} bars in {time.time()-t0:.0f}s -> {out}")
    log("DONE")


if __name__ == "__main__":
    main()
