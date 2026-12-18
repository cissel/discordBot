#!/usr/bin/env python3
"""
multiTickerBlockSignals.py (research spike, Oct'26)
=====================================================
Extends the existing SPY-only block-print detection (fetchBlockSignals.py) to
a universe of single-name stocks, pooled cross-sectionally.

Why single names, not more ETFs: the existing spy_orderflow_features.csv
findings note raw CVD is NEGATIVELY correlated with SPY same-day return
(-0.57 Pearson) because of ETF creation/redemption flow, not informed
trading -- a confound specific to SPY-as-a-product. Block prints in
individual stocks don't have that mechanical confound; a large deviant
print in a single name is more plausibly real institutional
accumulation/distribution. Pooling across names also directly answers the
recall problem flagged in feature-signal-testing-methodology.md (SPY-only
below-market blocks had 3.4-5.7% recall -- too rare on one ticker to be a
usable signal on its own).

Reuses the EXACT detection/outcome logic from fetchBlockSignals.py (same
column schema, same dedup window, same forward-horizon outcome calc) so the
existing blockFilteredStrategies.py backtest harness can run on this pooled
dataset with minimal changes. Threshold is scaled PER TICKER to its own
20-day avg daily volume/dollar volume (unlike the production script's fixed
$300M floor, which is SPY-scale-specific and would exclude every single
name tested here).

Resumable: appends one ticker-day's worth of detected blocks at a time to
EVENTS_CSV, skips (ticker, trade_date) pairs already present on restart.

Usage:
  venv/bin/python3 multiTickerBlockSignals.py
"""
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import pandas_market_calendars as mcal
import pytz
import requests
from dotenv import load_dotenv

load_dotenv(os.path.expanduser("~/discordBot/.env"))
API_KEY = os.getenv("APCA_API_KEY_ID", "").strip()
API_SECRET = os.getenv("APCA_API_SECRET_KEY", "").strip()
if not API_KEY or not API_SECRET:
    print("ERROR: Alpaca credentials not found in ~/discordBot/.env", file=sys.stderr)
    sys.exit(1)

HEADERS = {"APCA-API-KEY-ID": API_KEY, "APCA-API-SECRET-KEY": API_SECRET}
BASE_URL = "https://data.alpaca.markets/v2"

OUT_DIR = os.path.expanduser("~/discordBot/outputs/research/multiticker")
os.makedirs(OUT_DIR, exist_ok=True)
EVENTS_CSV = os.path.join(OUT_DIR, "block_events_multi.csv")
OUTCOMES_CSV = os.path.join(OUT_DIR, "block_outcomes_multi.csv")
PROGRESS_LOG = os.path.join(OUT_DIR, "progress.log")

# Pilot universe: liquid single names across sectors, deliberately avoiding
# the handful of extreme-tick-count mega-caps (NVDA/TSLA/AAPL) to keep the
# pilot pull tractable. Expand once this shows signal.
TICKERS = ["JPM", "BAC", "GS", "MS", "XOM", "CVX", "UNH", "HD", "DIS", "CAT"]

START_DATE = date(2026, 5, 1)
END_DATE = date(2026, 10, 24)

SESSION_START_H, SESSION_END_H = 9, 17
SIZE_THRESHOLD_PCT = 0.0015      # 0.15% of 20d avg share volume (same as prod)
SIZE_FLOOR_SHARES = 5_000        # lower floor than SPY's 100k -- smaller names
DOLLAR_THRESHOLD_PCT = 0.0015    # 0.15% of 20d avg DOLLAR volume (scaled, not fixed $300M)
DOLLAR_FLOOR = 1_000_000         # $1M floor, not SPY's $300M
# Deviation threshold is scaled PER TICKER to its own volatility, not a fixed
# 0.5%. Calibration: SPY's production 0.5% deviation == ~0.625x SPY's own 20d
# avg intraday (high-low)/close range (measured Oct'26: SPY range 0.80%, so
# 0.5/0.80 = 0.625). Single names run 1.5-2.5x SPY's range (e.g. JPM 1.74%),
# so a flat 0.5% is trivially crossed by ordinary intraday noise (confirmed:
# 27 "events" in 6 days for JPM alone before this fix) -- scale by the same
# ratio to each ticker's own range so the bar stays equally RARE everywhere.
DEVIATION_RATIO = 0.625           # of the ticker's own 20d avg intraday range %
MIN_DEVIATION_FLOOR = 0.004       # never below 0.4% even for very quiet names
DEDUP_WINDOW_MINS = 5
VOL_LOOKBACK_DAYS = 20
N_WORKERS = 10                    # concurrent ticker-day fetches (I/O-bound, not CPU) --
                                    # 25 caused requests to hang/throttle, 10 is proven stable
HORIZONS = {"1d": 1, "3d": 3, "1w": 5, "2w": 10, "1mo": 21}

et = pytz.timezone("America/New_York")
nyse = mcal.get_calendar("NYSE")

EVENTS_COLS = ["ticker", "trade_date", "time", "price", "size",
               "deviation", "dollar_value", "exchange", "forward_bars_pulled"]
OUTCOMES_COLS = ["block_price", "block_time", "market_price", "direction",
                  "reached_1d", "pct_toward_1d", "close_1d",
                  "reached_3d", "pct_toward_3d", "close_3d",
                  "reached_1w", "pct_toward_1w", "close_1w",
                  "reached_2w", "pct_toward_2w", "close_2w",
                  "reached_1mo", "pct_toward_1mo", "close_1mo",
                  "event_idx", "ticker", "trade_date", "size",
                  "deviation", "dollar_value", "exchange"]


def log(msg):
    line = f"[{datetime.now().isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    with open(PROGRESS_LOG, "a") as f:
        f.write(line + "\n")


def get_trading_days(start_date, end_date):
    sched = nyse.schedule(start_date=str(start_date), end_date=str(end_date))
    return [d.date() for d in sched.index]


def fetch_daily_bars(ticker, start_date, end_date):
    url = f"{BASE_URL}/stocks/{ticker}/bars"
    params = dict(timeframe="1Day", start=str(start_date), end=str(end_date),
                  adjustment="all", feed="sip", limit=10000)
    all_bars, page_token = [], None
    while True:
        if page_token:
            params["page_token"] = page_token
        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=30)
            resp.raise_for_status()
        except requests.RequestException as exc:
            log(f"  [WARN] fetch_daily_bars({ticker}) error: {exc}")
            break
        data = resp.json()
        all_bars.extend(data.get("bars", []))
        page_token = data.get("next_page_token")
        if not page_token:
            break
        time.sleep(0.1)
    if not all_bars:
        return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])
    df = pd.DataFrame(all_bars).rename(columns={"t": "date", "o": "open", "h": "high",
                                                  "l": "low", "c": "close", "v": "volume"})
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df.sort_values("date").reset_index(drop=True)


def fetch_trades_for_day(ticker, day):
    start_et = et.localize(datetime(day.year, day.month, day.day, SESSION_START_H, 0, 0))
    end_et = et.localize(datetime(day.year, day.month, day.day, SESSION_END_H, 0, 0))
    start_utc = start_et.astimezone(pytz.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    end_utc = end_et.astimezone(pytz.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    url = f"{BASE_URL}/stocks/{ticker}/trades"
    all_trades, page_token = [], None
    while True:
        params = dict(start=start_utc, end=end_utc, limit=10000, feed="sip")
        if page_token:
            params["page_token"] = page_token
        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=60)
            resp.raise_for_status()
        except requests.RequestException as exc:
            log(f"  [WARN] fetch_trades_for_day({ticker},{day}) error: {exc}")
            break
        data = resp.json()
        all_trades.extend(data.get("trades", []))
        page_token = data.get("next_page_token")
        if not page_token:
            break
        time.sleep(0.1)
    if not all_trades:
        return pd.DataFrame()
    df = pd.DataFrame(all_trades).rename(columns={"t": "time", "p": "price", "s": "size",
                                                     "x": "exchange", "c": "conditions", "z": "tape"})
    df["time"] = pd.to_datetime(df["time"], utc=True, format="ISO8601").dt.tz_convert("America/New_York")
    df["price"] = df["price"].astype(float)
    df["size"] = df["size"].astype(int)
    return df.sort_values("time").reset_index(drop=True)


def compute_thresholds(ticker, ref_date, bars_cache):
    end_date = ref_date - timedelta(days=1)
    key = (ticker, "bars")
    if key not in bars_cache:
        bars_cache[key] = fetch_daily_bars(ticker, START_DATE - timedelta(days=60), END_DATE)
    bars = bars_cache[key]
    recent = bars[bars["date"] <= end_date].tail(VOL_LOOKBACK_DAYS)
    if recent.empty:
        return SIZE_FLOOR_SHARES, DOLLAR_FLOOR, None, MIN_DEVIATION_FLOOR
    avg_vol = recent["volume"].mean()
    avg_dollar_vol = (recent["volume"] * recent["close"]).mean()
    avg_range_pct = ((recent["high"] - recent["low"]) / recent["close"]).mean()
    size_th = max(int(avg_vol * SIZE_THRESHOLD_PCT), SIZE_FLOOR_SHARES)
    dollar_th = max(avg_dollar_vol * DOLLAR_THRESHOLD_PCT, DOLLAR_FLOOR)
    deviation_th = max(avg_range_pct * DEVIATION_RATIO, MIN_DEVIATION_FLOOR)
    last_close_row = bars[bars["date"] <= end_date]
    last_close = float(last_close_row["close"].iloc[-1]) if not last_close_row.empty else None
    return size_th, dollar_th, last_close, deviation_th


def detect_blocks(trades, last_close, size_threshold, dollar_threshold, deviation_threshold):
    if trades.empty or not last_close or last_close <= 0:
        return pd.DataFrame()
    df = trades.copy()
    df["deviation"] = (df["price"] - last_close).abs() / last_close
    df["dollar_value"] = df["price"] * df["size"]
    cand = df[(df["size"] >= size_threshold) &
              (df["deviation"] >= deviation_threshold) &
              (df["dollar_value"] >= dollar_threshold)].copy()
    if cand.empty:
        return pd.DataFrame()
    cand = cand.sort_values("time")
    window_secs = DEDUP_WINDOW_MINS * 60
    cand["_bucket"] = cand["time"].astype(np.int64) // (window_secs * 1_000_000_000)
    best_idx = cand.groupby("_bucket")["dollar_value"].idxmax()
    blocks = cand.loc[best_idx].drop(columns="_bucket").reset_index(drop=True)
    return blocks[["time", "price", "size", "deviation", "dollar_value", "exchange"]]


def already_done_days():
    if not os.path.exists(EVENTS_CSV):
        return set(), 0
    try:
        df = pd.read_csv(EVENTS_CSV, usecols=["ticker", "trade_date"])
        return set(zip(df["ticker"], df["trade_date"].astype(str))), len(df)
    except Exception:
        return set(), 0


def main():
    trading_days = get_trading_days(START_DATE, END_DATE)
    log(f"Universe: {len(TICKERS)} tickers x {len(trading_days)} trading days "
        f"= {len(TICKERS)*len(trading_days)} ticker-days")

    bars_cache = {}
    bars_lock = threading.Lock()
    done_pairs, n_events_so_far = already_done_days()
    done_ticker_days = set()
    scanned_log = os.path.join(OUT_DIR, "scanned_ticker_days.csv")
    if os.path.exists(scanned_log):
        sdf = pd.read_csv(scanned_log, dtype=str)
        done_ticker_days = set(zip(sdf["ticker"], sdf["trade_date"].astype(str)))
    log(f"Resuming: {len(done_ticker_days)} ticker-days already scanned, "
        f"{n_events_so_far} events already recorded")

    # Pre-warm the daily-bars cache for every ticker ONCE (serial, cheap --
    # one request per ticker, not per ticker-day) before parallel fetching.
    for ticker in TICKERS:
        key = (ticker, "bars")
        if key not in bars_cache:
            bars_cache[key] = fetch_daily_bars(ticker, START_DATE - timedelta(days=60), END_DATE)
            log(f"  pre-warmed daily bars for {ticker} ({len(bars_cache[key])} rows)")

    tasks = [(t, d) for t in TICKERS for d in trading_days if (t, str(d)) not in done_ticker_days]
    log(f"{len(tasks)} ticker-days to scan this run (parallel, {N_WORKERS} workers)")

    events_lock = threading.Lock()
    scanned_lock = threading.Lock()
    progress = dict(n_scanned=0, n_new_events=0)
    t0 = time.time()
    scanned_buffer = []

    def process_one(ticker, day):
        size_th, dollar_th, last_close, deviation_th = compute_thresholds(ticker, day, bars_cache)
        trades = fetch_trades_for_day(ticker, day)
        blocks = detect_blocks(trades, last_close, size_th, dollar_th, deviation_th)
        return ticker, day, blocks

    with ThreadPoolExecutor(max_workers=N_WORKERS) as ex:
        futures = [ex.submit(process_one, t, d) for t, d in tasks]
        for fut in as_completed(futures):
            try:
                ticker, day, blocks = fut.result()
            except Exception as exc:
                log(f"  [ERROR] worker failed: {exc}")
                continue
            if not blocks.empty:
                out = blocks.copy()
                out.insert(0, "ticker", ticker)
                out.insert(1, "trade_date", str(day))
                out["forward_bars_pulled"] = False
                out = out[EVENTS_COLS]
                with events_lock:
                    header = not os.path.exists(EVENTS_CSV)
                    out.to_csv(EVENTS_CSV, mode="a", header=header, index=False)
                progress["n_new_events"] += len(out)

            with scanned_lock:
                scanned_buffer.append(dict(ticker=ticker, trade_date=str(day)))
                progress["n_scanned"] += 1
                if len(scanned_buffer) >= 50:
                    pd.DataFrame(scanned_buffer).to_csv(
                        scanned_log, mode="a", header=not os.path.exists(scanned_log), index=False)
                    scanned_buffer.clear()
                    elapsed = time.time() - t0
                    rate = progress["n_scanned"] / elapsed
                    remaining = len(tasks) - progress["n_scanned"]
                    eta_min = (remaining / rate) / 60 if rate > 0 else -1
                    log(f"  progress: {progress['n_scanned']}/{len(tasks)} scanned, "
                        f"{progress['n_new_events']} new events, {rate:.2f} ticker-days/s, "
                        f"ETA {eta_min:.1f} min")

    if scanned_buffer:
        pd.DataFrame(scanned_buffer).to_csv(
            scanned_log, mode="a", header=not os.path.exists(scanned_log), index=False)

    log(f"DETECTION DONE. {progress['n_new_events']} new events this run.")

    # ── outcome computation for any events missing it ──
    if not os.path.exists(EVENTS_CSV):
        log("No events found at all -- nothing to compute outcomes for.")
        return
    events = pd.read_csv(EVENTS_CSV, dtype={"trade_date": str})
    pending_mask = events["forward_bars_pulled"].astype(str).str.lower() != "true"
    pending = events[pending_mask]
    log(f"Computing outcomes for {len(pending)} pending events...")

    outcome_rows = []
    for idx, row in pending.iterrows():
        ticker = row["ticker"]
        trade_date = datetime.strptime(row["trade_date"], "%Y-%m-%d").date()
        key = (ticker, "bars")
        if key not in bars_cache:
            bars_cache[key] = fetch_daily_bars(ticker, START_DATE - timedelta(days=60), END_DATE)
        bars = bars_cache[key]
        forward = bars[bars["date"] > trade_date].reset_index(drop=True)
        prior = bars[bars["date"] <= trade_date]
        if prior.empty or len(forward) < 1:
            continue
        market_price = float(prior["close"].iloc[-1])
        block_price = float(row["price"])
        direction = "above_market" if block_price > market_price else "below_market"
        out = dict(block_price=block_price, block_time=row["time"],
                   market_price=market_price, direction=direction)
        all_filled = True
        for label, n_days in HORIZONS.items():
            window = forward.iloc[:n_days]
            if len(window) < n_days:
                out[f"reached_{label}"] = False
                out[f"pct_toward_{label}"] = 0.0
                out[f"close_{label}"] = float("nan")
                all_filled = False
                continue
            close_n = float(window["close"].iloc[-1])
            if direction == "above_market":
                reached = float(window["high"].max()) >= block_price
                gap = block_price - market_price
                pct = 0.0 if gap == 0 else min((float(window["high"].max()) - market_price) / gap, 1.0) * 100.0
            else:
                reached = float(window["low"].min()) <= block_price
                gap = market_price - block_price
                pct = 0.0 if gap == 0 else min((market_price - float(window["low"].min())) / gap, 1.0) * 100.0
            out[f"reached_{label}"] = reached
            out[f"pct_toward_{label}"] = pct
            out[f"close_{label}"] = close_n
        out.update(event_idx=idx, ticker=ticker, trade_date=row["trade_date"],
                    size=int(row["size"]), deviation=float(row["deviation"]),
                    dollar_value=float(row["dollar_value"]), exchange=row["exchange"])
        outcome_rows.append(out)
        if all_filled:
            events.loc[idx, "forward_bars_pulled"] = True

    if outcome_rows:
        out_df = pd.DataFrame(outcome_rows)[OUTCOMES_COLS]
        header = not os.path.exists(OUTCOMES_CSV)
        out_df.to_csv(OUTCOMES_CSV, mode="a", header=header, index=False)
        events.to_csv(EVENTS_CSV, index=False)
        log(f"Wrote {len(out_df)} outcome rows.")

    log("ALL DONE.")


if __name__ == "__main__":
    main()
