#!/usr/bin/env python3
"""
fetchSpyOptionsHistory.py
==========================
Backfills a historical SPY options surface (contracts + daily bars + our own
Black-Scholes IV/Greeks) from Alpaca, since Alpaca's options history only
starts Feb 2024. This is the data layer for the vol-surface project (Oct'26,
James's request): optionsSnapshot.py/logOptionsChain.py only started
capturing the LIVE chain Oct 20 2026 -- this script reconstructs the prior
~2.5 years so the rv_forecast_model.py study has something to test on sooner
than "wait 6 months".

Why not the full universe: SPY already had near-daily expiries by Feb 2024
(0DTE), and a +-$20 strike band in a single month alone paginates past 200
contracts. Pulling every strike/every expiry since Feb 2024 is 50k+
contracts -- too much for one session and mostly noise for a SURFACE
(skew/term-structure) feature set, which only needs the standard weekly
(Friday) cycle at a sane moneyness band. Scope deliberately narrowed:
  - EXPIRIES: Fridays only (the SPY weekly-options cycle; matches what
    vol markets actually quote term structure/skew off, and the vol book's
    own 30-DTE/21-45-DTE window lands on Fridays almost always anyway).
  - STRIKES: +-MONEYNESS_BAND around that CALENDAR MONTH's actual SPY level
    (fetched from Alpaca stock bars, not guessed), re-queried every month so
    the band tracks SPY from ~$460 (Feb 2024) to ~$780+ (now).
  - DATES: ALPACA_START (2024-02-01) to today.

Three resumable phases (each checkpoints to its own CSV so a timeout or a
re-run never redoes finished work):
  1. fetch_contracts_universe() -> spy_options_contracts.csv
     (symbol, exp, type, strike; one row per contract found; skips months
     already present in the checkpoint)
  2. fetch_bars_for_universe()  -> spy_options_bars.csv
     (symbol, date, close, volume; batches of BATCH_SIZE symbols per
     /v1beta1/options/bars call; skips symbols already present)
  3. compute_iv_surface()       -> spy_options_iv_surface.csv
     (date, symbol, exp, type, strike, dte, spot, rate, close, iv, delta,
     gamma, vega, theta -- our own Black-Scholes, vectorized; Alpaca's
     historical bars have no IV/Greeks, only OHLCV)

Usage:
  venv/bin/python3 python/fetchSpyOptionsHistory.py --contracts   # phase 1
  venv/bin/python3 python/fetchSpyOptionsHistory.py --bars        # phase 2
  venv/bin/python3 python/fetchSpyOptionsHistory.py --iv          # phase 3
  venv/bin/python3 python/fetchSpyOptionsHistory.py --all         # all three
"""
import os
import re
import sys
import time
import argparse
import datetime as dt

import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv
from scipy.stats import norm
from scipy.optimize import brentq

load_dotenv(os.path.expanduser("~/discordBot/.env"))

TRADE_KEY = {"APCA-API-KEY-ID": os.getenv("APCA_PAPER_API_KEY_ID", "").strip(),
             "APCA-API-SECRET-KEY": os.getenv("APCA_PAPER_API_SECRET_KEY", "").strip()}
DATA_KEY = {"APCA-API-KEY-ID": os.getenv("APCA_API_KEY_ID", "").strip(),
            "APCA-API-SECRET-KEY": os.getenv("APCA_API_SECRET_KEY", "").strip()}
PAPER_BASE = "https://paper-api.alpaca.markets"
DATA_BASE = "https://data.alpaca.markets"

CACHE_DIR = os.path.expanduser("~/discordBot/outputs/markets/cache")
os.makedirs(CACHE_DIR, exist_ok=True)
CONTRACTS_PATH = os.path.join(CACHE_DIR, "spy_options_contracts.csv")
BARS_PATH = os.path.join(CACHE_DIR, "spy_options_bars.csv")
IV_PATH = os.path.join(CACHE_DIR, "spy_options_iv_surface.csv")
SPY_CACHE = os.path.join(CACHE_DIR, "SPY.csv")
FEDFUNDS_CACHE = os.path.join(CACHE_DIR, "FEDFUNDS.csv")

ALPACA_START = dt.date(2024, 2, 1)
MONEYNESS_BAND = 0.15   # +-15% of that month's spot
BATCH_SIZE = 50         # symbols per /options/bars call
OCC = re.compile(r"^SPY(\d{6})([CP])(\d{8})$")


def month_range(start, end):
    cur = dt.date(start.year, start.month, 1)
    out = []
    while cur <= end:
        nxt = dt.date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
        out.append((cur, min(nxt - dt.timedelta(days=1), end)))
        cur = nxt
    return out


def fridays_in_month(month_start, month_end):
    d = month_start
    out = []
    while d <= month_end:
        if d.weekday() == 4:  # Friday
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def get_spy_spot_near(target_date, max_lookback=10):
    """Spot close on/just before target_date via Alpaca stock bars (data key)."""
    start = (target_date - dt.timedelta(days=max_lookback)).isoformat()
    end = target_date.isoformat()
    r = requests.get(f"{DATA_BASE}/v2/stocks/SPY/bars", headers=DATA_KEY,
                      params={"timeframe": "1Day", "start": start, "end": end,
                              "limit": 20, "feed": "iex", "adjustment": "all"},
                      timeout=20)
    r.raise_for_status()
    bars = r.json().get("bars", [])
    if not bars:
        raise RuntimeError(f"no SPY spot near {target_date}")
    return float(bars[-1]["c"])


# ── Phase 1: contract universe ───────────────────────────────────────────────

def fetch_contracts_universe(end_date=None):
    end_date = end_date or dt.date.today()
    done_months = set()
    if os.path.exists(CONTRACTS_PATH):
        existing = pd.read_csv(CONTRACTS_PATH, parse_dates=["exp"])
        done_months = set(existing["fetch_month"].unique()) if "fetch_month" in existing.columns else set()
    else:
        existing = pd.DataFrame(columns=["symbol", "exp", "type", "strike", "fetch_month"])

    rows = []
    for mstart, mend in month_range(ALPACA_START, end_date):
        mkey = mstart.strftime("%Y-%m")
        if mkey in done_months:
            continue
        fridays = [d for d in fridays_in_month(mstart, mend)]
        if not fridays:
            continue
        try:
            spot = get_spy_spot_near(min(mend, dt.date.today() - dt.timedelta(days=1)))
        except Exception as e:
            print(f"  [{mkey}] spot fetch failed ({e}), skipping month")
            continue
        lo, hi = spot * (1 - MONEYNESS_BAND), spot * (1 + MONEYNESS_BAND)

        month_rows = []
        for fri in fridays:
            token = None
            while True:
                params = {"underlying_symbols": "SPY", "status": "inactive",
                          "expiration_date": fri.isoformat(),
                          "strike_price_gte": round(lo, 2), "strike_price_lte": round(hi, 2),
                          "limit": 1000}
                if token:
                    params["page_token"] = token
                r = requests.get(f"{PAPER_BASE}/v2/options/contracts", headers=TRADE_KEY,
                                  params=params, timeout=30)
                if r.status_code != 200:
                    print(f"    {fri} contracts fetch failed {r.status_code}: {r.text[:150]}")
                    break
                d = r.json()
                for c in d.get("option_contracts", []):
                    month_rows.append({"symbol": c["symbol"], "exp": c["expiration_date"],
                                        "type": c["type"], "strike": float(c["strike_price"]),
                                        "fetch_month": mkey})
                token = d.get("next_page_token")
                if not token:
                    break
                time.sleep(0.1)
        rows.extend(month_rows)
        print(f"  [{mkey}] spot~{spot:.1f} band=[{lo:.0f},{hi:.0f}]  "
              f"{len(fridays)} fridays -> {len(month_rows)} contracts")
        # checkpoint after every month
        new_df = pd.DataFrame(rows)
        combined = pd.concat([existing, new_df], ignore_index=True).drop_duplicates(subset=["symbol"])
        combined.to_csv(CONTRACTS_PATH, index=False)
        existing = combined
        rows = []
    print(f"\n[contracts] total universe: {len(existing)} contracts -> {CONTRACTS_PATH}")
    return existing


# ── Phase 2: daily bars for the universe ────────────────────────────────────

def fetch_bars_for_universe(end_date=None):
    end_date = end_date or dt.date.today()
    if not os.path.exists(CONTRACTS_PATH):
        raise RuntimeError("run --contracts first")
    universe = pd.read_csv(CONTRACTS_PATH)["symbol"].unique().tolist()

    done_symbols = set()
    if os.path.exists(BARS_PATH):
        done_symbols = set(pd.read_csv(BARS_PATH, usecols=["symbol"])["symbol"].unique())
    todo = [s for s in universe if s not in done_symbols]
    print(f"[bars] {len(universe)} total symbols, {len(done_symbols)} already fetched, "
          f"{len(todo)} to go")

    start_s = ALPACA_START.isoformat()
    end_s = end_date.isoformat()
    all_rows = []
    for i in range(0, len(todo), BATCH_SIZE):
        batch = todo[i:i + BATCH_SIZE]
        r = requests.get(f"{DATA_BASE}/v1beta1/options/bars", headers=DATA_KEY,
                          params={"symbols": ",".join(batch), "timeframe": "1Day",
                                   "start": start_s, "end": end_s, "limit": 10000},
                          timeout=30)
        if r.status_code != 200:
            print(f"  batch {i // BATCH_SIZE}: FAILED {r.status_code}: {r.text[:150]}")
            continue
        d = r.json().get("bars", {})
        n_bars = 0
        for sym, bars in d.items():
            for b in bars:
                all_rows.append({"symbol": sym, "date": b["t"][:10],
                                  "close": b["c"], "volume": b["v"]})
                n_bars += 1
        # symbols with zero bars still count as "done" (never traded / no fills)
        print(f"  batch {i // BATCH_SIZE + 1}/{(len(todo) - 1) // BATCH_SIZE + 1}: "
              f"{len(batch)} symbols -> {n_bars} bar-rows")
        if len(all_rows) >= 20000 or i + BATCH_SIZE >= len(todo):
            new_df = pd.DataFrame(all_rows)
            if os.path.exists(BARS_PATH) and not new_df.empty:
                new_df.to_csv(BARS_PATH, mode="a", header=False, index=False)
            elif not new_df.empty:
                new_df.to_csv(BARS_PATH, index=False)
            # mark the whole batch as attempted even if some had 0 bars, so we don't retry forever
            attempted = pd.DataFrame({"symbol": batch, "date": [None] * len(batch),
                                       "close": [None] * len(batch), "volume": [None] * len(batch)})
            attempted = attempted[~attempted["symbol"].isin(set(new_df["symbol"]) if not new_df.empty else set())]
            if not attempted.empty:
                attempted.to_csv(BARS_PATH, mode="a", header=not os.path.exists(BARS_PATH), index=False)
            all_rows = []
        time.sleep(0.15)
    print(f"\n[bars] done -> {BARS_PATH}")


# ── Phase 3: Black-Scholes IV / Greeks ──────────────────────────────────────

def bs_price_vec(S, K, T, r, sigma, is_call):
    """Vectorized Black-Scholes price. All inputs are numpy arrays, same shape."""
    sigma_safe = np.where(sigma > 1e-8, sigma, 1e-8)
    T_safe = np.where(T > 1e-8, T, 1e-8)
    d1 = (np.log(S / K) + (r + 0.5 * sigma_safe ** 2) * T_safe) / (sigma_safe * np.sqrt(T_safe))
    d2 = d1 - sigma_safe * np.sqrt(T_safe)
    call_px = S * norm.cdf(d1) - K * np.exp(-r * T_safe) * norm.cdf(d2)
    put_px = K * np.exp(-r * T_safe) * norm.cdf(-d2) - S * norm.cdf(-d1)
    return np.where(is_call, call_px, put_px)


def bs_vega_vec(S, K, T, r, sigma):
    sigma_safe = np.where(sigma > 1e-8, sigma, 1e-8)
    T_safe = np.where(T > 1e-8, T, 1e-8)
    d1 = (np.log(S / K) + (r + 0.5 * sigma_safe ** 2) * T_safe) / (sigma_safe * np.sqrt(T_safe))
    return S * norm.pdf(d1) * np.sqrt(T_safe)


def implied_vol_vec(price, S, K, T, r, is_call, n_iter=60):
    """Vectorized Newton-Raphson IV solve across the whole panel at once
    (numpy, no GPU needed -- this is the fix for the per-row brentq loop
    that was projected to take hours on the Pi's CPU for 1.1M rows; a
    vectorized Newton pass over the full array finishes in seconds)."""
    intrinsic = np.where(is_call, np.maximum(0.0, S - K), np.maximum(0.0, K - S))
    valid = (T > 0) & (price > intrinsic + 1e-6)
    sigma = np.full_like(price, 0.3, dtype=float)
    for _ in range(n_iter):
        px = bs_price_vec(S, K, T, r, sigma, is_call)
        vega = bs_vega_vec(S, K, T, r, sigma)
        vega_safe = np.where(np.abs(vega) > 1e-8, vega, 1e-8)
        step = (px - price) / vega_safe
        step = np.clip(step, -1.0, 1.0)  # damp to avoid blowing up on bad starts
        sigma = np.clip(sigma - step, 1e-4, 5.0)
    sigma = np.where(valid, sigma, np.nan)
    # final sanity check: reprice at solved sigma, drop anything that didn't converge
    repriced = bs_price_vec(S, K, T, r, np.nan_to_num(sigma, nan=0.3), is_call)
    bad = np.abs(repriced - price) > 0.02 * np.maximum(price, 0.05)
    sigma = np.where(bad, np.nan, sigma)
    return sigma


def bs_greeks_vec(S, K, T, r, sigma, is_call):
    valid = (T > 0) & (sigma > 0) & ~np.isnan(sigma)
    sigma_safe = np.where(valid, sigma, 0.3)
    T_safe = np.where(T > 1e-8, T, 1e-8)
    d1 = (np.log(S / K) + (r + 0.5 * sigma_safe ** 2) * T_safe) / (sigma_safe * np.sqrt(T_safe))
    d2 = d1 - sigma_safe * np.sqrt(T_safe)
    pdf = norm.pdf(d1)
    delta = np.where(is_call, norm.cdf(d1), norm.cdf(d1) - 1)
    gamma = pdf / (S * sigma_safe * np.sqrt(T_safe))
    vega = S * pdf * np.sqrt(T_safe) / 100
    theta_c = (-S * pdf * sigma_safe / (2 * np.sqrt(T_safe)) - r * K * np.exp(-r * T_safe) * norm.cdf(d2)) / 365
    theta_p = (-S * pdf * sigma_safe / (2 * np.sqrt(T_safe)) + r * K * np.exp(-r * T_safe) * norm.cdf(-d2)) / 365
    theta = np.where(is_call, theta_c, theta_p)
    return (np.where(valid, delta, np.nan), np.where(valid, gamma, np.nan),
            np.where(valid, vega, np.nan), np.where(valid, theta, np.nan))


def compute_iv_surface():
    contracts = pd.read_csv(CONTRACTS_PATH, parse_dates=["exp"])
    bars = pd.read_csv(BARS_PATH).dropna(subset=["date"])
    bars["date"] = pd.to_datetime(bars["date"])
    df = bars.merge(contracts[["symbol", "exp", "type", "strike"]], on="symbol", how="inner")
    df["dte"] = (df["exp"] - df["date"]).dt.days
    df = df[df["dte"] >= 0]
    print(f"[iv] {len(df)} (date, contract) rows to price")

    spy = pd.read_csv(SPY_CACHE, parse_dates=["date"]).sort_values("date")
    spy["spot"] = 100.0 * (1 + spy["SPY_ret"]).cumprod()  # arbitrary base=100 anchor, rescaled below
    # rescale anchor using one real spot check so levels are correct, not just relative
    anchor_spot = get_spy_spot_near(spy["date"].max().date())
    spy["spot"] *= anchor_spot / spy["spot"].iloc[-1]
    df = df.merge(spy[["date", "spot"]], on="date", how="left")

    ff = pd.read_csv(FEDFUNDS_CACHE, parse_dates=["date"]).sort_values("date")
    ff["rate"] = pd.to_numeric(ff["FEDFUNDS_val"], errors="coerce") / 100.0
    df = df.merge(ff[["date", "rate"]], on="date", how="left")
    df["rate"] = df["rate"].ffill().fillna(0.045)
    df = df.dropna(subset=["spot", "close"])

    print("  solving implied vol (vectorized Newton-Raphson, whole panel at once)...")
    S = df["spot"].values.astype(float)
    K = df["strike"].values.astype(float)
    T = np.maximum(df["dte"].values, 0).astype(float) / 365.0
    r = df["rate"].values.astype(float)
    price = df["close"].values.astype(float)
    # contracts API returns type as "call"/"put" (full words), not "C"/"P" --
    # a prior version of this check compared to "C" and silently priced every
    # option as a put (negative call deltas, nonsensical call IVs ~0.79 vs
    # put IVs ~0.22 on the same near-ATM strike gave this away on spot-check).
    is_call = (df["type"].values == "call")

    t0 = time.time()
    iv = implied_vol_vec(price, S, K, T, r, is_call)
    delta, gamma, vega, theta = bs_greeks_vec(S, K, T, r, iv, is_call)
    print(f"    solved {len(df)} rows in {time.time() - t0:.1f}s")

    df["iv"] = iv
    df["delta"] = delta
    df["gamma"] = gamma
    df["vega"] = vega
    df["theta"] = theta
    df["moneyness"] = df["strike"] / df["spot"]

    df.to_csv(IV_PATH, index=False)
    print(f"\n[iv] saved {len(df)} rows -> {IV_PATH}")
    print(f"  IV solved for {df['iv'].notna().sum()} / {len(df)} rows "
          f"({df['iv'].notna().mean()*100:.1f}%)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--contracts", action="store_true")
    ap.add_argument("--bars", action="store_true")
    ap.add_argument("--iv", action="store_true")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()

    if args.all or args.contracts:
        print("=" * 70, "\nPHASE 1: contract universe\n", "=" * 70)
        fetch_contracts_universe()
    if args.all or args.bars:
        print("=" * 70, "\nPHASE 2: daily bars\n", "=" * 70)
        fetch_bars_for_universe()
    if args.all or args.iv:
        print("=" * 70, "\nPHASE 3: Black-Scholes IV/Greeks\n", "=" * 70)
        compute_iv_surface()
    if not any([args.contracts, args.bars, args.iv, args.all]):
        ap.print_help()


if __name__ == "__main__":
    main()
