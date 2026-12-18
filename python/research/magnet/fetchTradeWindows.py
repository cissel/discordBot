#!/usr/bin/env python3
"""
fetchTradeWindows.py (block-magnet research, Oct'26)
=====================================================
Pulls SIP trade-level data in a window around every RTH block print
(PRE_MIN before .. POST_MIN after). Overlapping windows on the same
ticker-day are merged so no trade is fetched twice. One parquet per
(ticker, date): outputs/research/magnet/trades/<TICKER>_<date>.parquet
Resumable: existing files are skipped. Parallel across ticker-days.

Trade-level, not 1-min bars, because the minute-bar gate showed the effect
is concentrated in the first 5 minutes after the print and the bar close
before the print is a stale reference for where price actually was at print
time (the deviation confound). Trade data gives the exact pre-print price,
exposes late-reported prints (price already traded at the level BEFORE the
print timestamp) and lets us measure sub-minute touch dynamics.
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv(os.path.expanduser("~/discordBot/.env"))
HEADERS = {"APCA-API-KEY-ID": os.getenv("APCA_API_KEY_ID", "").strip(),
           "APCA-API-SECRET-KEY": os.getenv("APCA_API_SECRET_KEY", "").strip()}
BASE_URL = "https://data.alpaca.markets/v2"
ROOT = os.path.expanduser("~/discordBot")
OUT_DIR = os.path.join(ROOT, "outputs/research/magnet/trades")
os.makedirs(OUT_DIR, exist_ok=True)
EVENT_FILES = [os.path.join(ROOT, "outputs/research/block_events.csv"),
               os.path.join(ROOT, "outputs/research/multiticker/block_events_multi.csv")]
PRE_MIN, POST_MIN = 30, 60
N_WORKERS = 8
MIN_MINUTE, MAX_MINUTE = 1, 385        # 09:31 .. 15:55 ET


def log(msg):
    print(f"[{datetime.now().isoformat(timespec='seconds')}] {msg}", flush=True)


def fetch_trades(ticker, start_utc, end_utc):
    url = f"{BASE_URL}/stocks/{ticker}/trades"
    rows, tok = [], None
    while True:
        params = dict(start=start_utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                      end=end_utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ"), limit=10000, feed="sip")
        if tok:
            params["page_token"] = tok
        for attempt in range(6):
            try:
                r = requests.get(url, headers=HEADERS, params=params, timeout=60)
                if r.status_code == 429:
                    time.sleep(3 + 3 * attempt)
                    continue
                r.raise_for_status()
                break
            except requests.RequestException as exc:
                log(f"  [WARN] {ticker} {start_utc:%Y-%m-%d}: {exc} (attempt {attempt+1})")
                time.sleep(3 + 3 * attempt)
        else:
            raise RuntimeError(f"{ticker} {start_utc}: fetch failed")
        d = r.json()
        rows.extend(d.get("trades", []))
        tok = d.get("next_page_token")
        if not tok:
            break
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).rename(columns={"t": "ts", "p": "price", "s": "size", "x": "exchange",
                                             "c": "conditions", "z": "tape", "i": "trade_id"})
    df["ts"] = pd.to_datetime(df["ts"], utc=True, format="ISO8601")
    df["conditions"] = df["conditions"].apply(lambda c: "".join(c) if isinstance(c, list) else str(c))
    return df[["ts", "price", "size", "exchange", "conditions", "tape", "trade_id"]]


def merge_windows(times):
    ivs = sorted((t - timedelta(minutes=PRE_MIN), t + timedelta(minutes=POST_MIN)) for t in times)
    out = [list(ivs[0])]
    for s, e in ivs[1:]:
        if s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def process(ticker, day, times):
    out = os.path.join(OUT_DIR, f"{ticker}_{day}.parquet")
    if os.path.exists(out):
        return ticker, day, -1
    parts = [fetch_trades(ticker, s, e) for s, e in merge_windows(times)]
    df = pd.concat([p for p in parts if not p.empty], ignore_index=True) if any(not p.empty for p in parts) else pd.DataFrame()
    if df.empty:
        log(f"  [WARN] {ticker} {day}: no trades")
        return ticker, day, 0
    df = df.drop_duplicates("trade_id").sort_values("ts").reset_index(drop=True)
    df.to_parquet(out + ".tmp", index=False)
    os.replace(out + ".tmp", out)
    return ticker, day, len(df)


def main():
    ev = pd.concat([pd.read_csv(f) for f in EVENT_FILES], ignore_index=True)
    ev["t"] = pd.to_datetime(ev["time"].str[:26].str.strip(), format="mixed").dt.tz_localize("America/New_York")
    minute = (ev["t"].dt.hour - 9) * 60 + ev["t"].dt.minute - 30
    ev = ev[(minute >= MIN_MINUTE) & (minute <= MAX_MINUTE)]
    ev["day"] = ev["t"].dt.strftime("%Y-%m-%d")
    groups = ev.groupby(["ticker", "day"])["t"].apply(lambda s: [x.tz_convert("UTC").to_pydatetime() for x in s])
    log(f"{len(ev)} prints on {len(groups)} ticker-days, {N_WORKERS} workers")
    t0, done, total_trades = time.time(), 0, 0
    with ThreadPoolExecutor(max_workers=N_WORKERS) as ex:
        futs = [ex.submit(process, tk, dy, ts) for (tk, dy), ts in groups.items()]
        for f in as_completed(futs):
            try:
                tk, dy, n = f.result()
            except Exception as exc:
                log(f"  [ERROR] {exc}")
                continue
            done += 1
            total_trades += max(n, 0)
            if done % 50 == 0:
                el = time.time() - t0
                log(f"  {done}/{len(futs)} ticker-days, {total_trades:,} trades, "
                    f"{done/el:.2f}/s, ETA {(len(futs)-done)/(done/el)/60:.1f} min")
    log(f"DONE: {done} ticker-days, {total_trades:,} trades in {(time.time()-t0)/60:.1f} min")


if __name__ == "__main__":
    main()
