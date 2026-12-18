#!/usr/bin/env python3
"""
fetchSP500Panel.py
====================
Backfills daily OHLCV bars for the full S&P 500 (503 current constituents,
list from https://github.com/datasets/s-and-p-500-companies, free/no-key) via
Alpaca (same free IEX feed already used by fetchCrossAssetData.py /
fetchSectorBars.py). This is the data layer for the cross-sectional
breadth/dispersion project (Oct'26): the SPY direction model's own series is
~2,500-4,000 ROWS no matter how much compute you throw at it (confirmed by
spySampleSizeLearningCurve.py -- AUC flat ~0.55-0.57 regardless of training
window). A 503-ticker panel is ~1.3M (ticker, day) rows -- the one axis where
more data is actually available, because N scales with tickers, not with
calendar time passing.

NOTE: this is the CURRENT S&P 500 membership applied retroactively across
the whole date range (survivorship bias -- a company delisted/removed before
today won't appear even on dates when it was actually a member, and a
current member's pre-addition history is still real trading history, just
not "S&P 500 membership" that whole time). Acceptable for a first-pass
breadth/dispersion signal (the index composition changes slowly, ~20-30
names/year); flag this explicitly in any result, don't quietly treat it as
survivorship-bias-free.

Resumable (checkpoints to CSV per batch, skips symbols already fetched).

Output: outputs/markets/cache/sp500_panel_bars.csv
Columns: symbol, date, close, volume

Usage:
  venv/bin/python3 python/fetchSP500Panel.py
"""
import os
import sys
import time
import datetime as dt

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv(os.path.expanduser("~/discordBot/.env"))

API_KEY = os.getenv("APCA_API_KEY_ID", "").strip()
API_SECRET = os.getenv("APCA_API_SECRET_KEY", "").strip()
HEADERS = {"APCA-API-KEY-ID": API_KEY, "APCA-API-SECRET-KEY": API_SECRET}
DATA_BASE = "https://data.alpaca.markets"

CACHE_DIR = os.path.expanduser("~/discordBot/outputs/markets/cache")
os.makedirs(CACHE_DIR, exist_ok=True)
CONSTITUENTS_URL = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
CONSTITUENTS_PATH = os.path.join(CACHE_DIR, "sp500_constituents.csv")
OUT_PATH = os.path.join(CACHE_DIR, "sp500_panel_bars.csv")

START_DATE = "2016-01-01"
BATCH_SIZE = 40  # symbols per /v2/stocks/bars call


def get_constituents():
    if not os.path.exists(CONSTITUENTS_PATH):
        r = requests.get(CONSTITUENTS_URL, timeout=30)
        r.raise_for_status()
        with open(CONSTITUENTS_PATH, "w") as f:
            f.write(r.text)
    df = pd.read_csv(CONSTITUENTS_PATH)
    sym_col = next((c for c in df.columns if c.lower() == "symbol"), None)
    if sym_col is None:
        raise RuntimeError(f"no symbol column found in {CONSTITUENTS_PATH}: {list(df.columns)}")
    # Alpaca uses '.' for class shares (e.g. BRK.B), some lists use '-' (BRK-B) -- normalize to Alpaca's convention
    syms = df[sym_col].astype(str).str.replace("-", ".", regex=False).tolist()
    return sorted(set(syms))


def fetch_batch(symbols, end_date):
    all_bars = {}
    params = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": START_DATE,
              "end": end_date, "limit": 10000, "feed": "sip", "adjustment": "all"}
    token = None
    while True:
        if token:
            params["page_token"] = token
        r = requests.get(f"{DATA_BASE}/v2/stocks/bars", headers=HEADERS, params=params, timeout=30)
        if r.status_code != 200:
            print(f"    FAILED {r.status_code}: {r.text[:150]}")
            return all_bars
        d = r.json()
        for sym, bars in (d.get("bars") or {}).items():
            all_bars.setdefault(sym, []).extend(bars)
        token = d.get("next_page_token")
        if not token:
            break
    return all_bars


def main():
    symbols = get_constituents()
    print(f"[sp500_panel] {len(symbols)} constituents")

    done_symbols = set()
    if os.path.exists(OUT_PATH):
        done_symbols = set(pd.read_csv(OUT_PATH, usecols=["symbol"])["symbol"].unique())
    todo = [s for s in symbols if s not in done_symbols]
    print(f"  {len(done_symbols)} already fetched, {len(todo)} to go")

    end_date = (dt.date.today() - dt.timedelta(days=0)).isoformat()
    rows = []
    for i in range(0, len(todo), BATCH_SIZE):
        batch = todo[i:i + BATCH_SIZE]
        bars = fetch_batch(batch, end_date)
        n_rows = 0
        got_syms = set()
        for sym, bs in bars.items():
            got_syms.add(sym)
            for b in bs:
                rows.append({"symbol": sym, "date": b["t"][:10], "close": b["c"], "volume": b["v"]})
                n_rows += 1
        missing = set(batch) - got_syms
        for sym in missing:
            rows.append({"symbol": sym, "date": None, "close": None, "volume": None})
        print(f"  batch {i // BATCH_SIZE + 1}/{(len(todo) - 1) // BATCH_SIZE + 1}: "
              f"{len(batch)} symbols -> {n_rows} bar-rows ({len(missing)} returned nothing)")
        if len(rows) >= 50000 or i + BATCH_SIZE >= len(todo):
            new_df = pd.DataFrame(rows)
            new_df.to_csv(OUT_PATH, mode="a", header=not os.path.exists(OUT_PATH), index=False)
            rows = []
        time.sleep(0.1)
    print(f"\n[sp500_panel] done -> {OUT_PATH}")


if __name__ == "__main__":
    main()
