#!/usr/bin/env python3
"""
spyBreadthFeatures.py
========================
Builds daily cross-sectional breadth/dispersion features from the S&P 500
panel (fetchSP500Panel.py, 502 tickers, Alpaca free IEX feed -- confirmed by
direct probe to start ~2020-07-27 for individual equities, NOT 2016 like the
SPY/QQQ/GLD/USO ETF series already in SPY.csv; ~6.25yr of panel history).

KNOWN LIMITATION (flag in any result, don't bury it): this uses the CURRENT
S&P 500 membership list applied retroactively across the whole date range --
survivorship bias. A name removed from the index before today is absent even
on dates it was actually a constituent; a name added recently contributes
its full pre-addition trading history as if it were in the index then. The
index turns over slowly (~20-30 names/year) so this is a reasonable
first-pass approximation, not a correctness guarantee.

Features (per trading day, over whatever tickers have data that day):
  breadth_above_50dma   : fraction of tickers with close > their own 50dma
  breadth_above_200dma  : fraction of tickers with close > their own 200dma
  adv_decl_ratio         : (#advancers - #decliners) / (#advancers + #decliners)
  cs_dispersion_1d       : cross-sectional std of daily returns (dispersion)
  mom_spread_21d         : avg trailing-21d return of top decile minus bottom
                           decile (ranked daily) -- "narrow vs broad" leadership
  new_high_frac          : fraction of tickers at a new 252d high
  new_low_frac           : fraction of tickers at a new 252d low
  hilo_spread            : new_high_frac - new_low_frac

Output: outputs/features/markets/spy_breadth_features.csv (date-indexed)

Usage:
  venv/bin/python3 python/spyBreadthFeatures.py
"""
import os
import numpy as np
import pandas as pd

CACHE_DIR = os.path.expanduser("~/discordBot/outputs/markets/cache")
PANEL_PATH = os.path.join(CACHE_DIR, "sp500_panel_bars.csv")
OUT_PATH = os.path.expanduser("~/discordBot/outputs/features/markets/spy_breadth_features.csv")
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)

MIN_TICKERS_PER_DAY = 300  # don't trust breadth stats on days with too few reporting tickers


def main():
    print(f"[breadth_features] loading {PANEL_PATH} ...")
    df = pd.read_csv(PANEL_PATH, parse_dates=["date"]).dropna(subset=["date", "close"])
    df = df.sort_values(["symbol", "date"])
    print(f"  {len(df)} rows, {df['symbol'].nunique()} symbols, "
          f"{df['date'].min().date()} - {df['date'].max().date()}")

    # pivot to wide (date x symbol) close matrix -- manageable at this size (~1570 x 502)
    wide = df.pivot(index="date", columns="symbol", values="close").sort_index()
    print(f"  wide matrix: {wide.shape}")

    ret = wide.pct_change()
    ma50 = wide.rolling(50, min_periods=40).mean()
    ma200 = wide.rolling(200, min_periods=150).mean()
    roll_max_252 = wide.rolling(252, min_periods=200).max()
    roll_min_252 = wide.rolling(252, min_periods=200).min()
    ret_21d = wide.pct_change(21)

    above_50 = (wide > ma50)
    above_200 = (wide > ma200)
    valid = wide.notna()
    n_valid = valid.sum(axis=1)

    feats = pd.DataFrame(index=wide.index)
    feats["n_tickers"] = n_valid
    feats["breadth_above_50dma"] = (above_50 & valid).sum(axis=1) / n_valid.replace(0, np.nan)
    feats["breadth_above_200dma"] = (above_200 & valid).sum(axis=1) / n_valid.replace(0, np.nan)

    adv = (ret > 0).sum(axis=1)
    dec = (ret < 0).sum(axis=1)
    feats["adv_decl_ratio"] = (adv - dec) / (adv + dec).replace(0, np.nan)
    feats["cs_dispersion_1d"] = ret.std(axis=1)

    # momentum spread: rank tickers by trailing 21d return each day, top decile avg - bottom decile avg
    def decile_spread(row):
        r = row.dropna()
        if len(r) < 50:
            return np.nan
        q90 = r.quantile(0.9)
        q10 = r.quantile(0.1)
        top = r[r >= q90].mean()
        bot = r[r <= q10].mean()
        return top - bot

    feats["mom_spread_21d"] = ret_21d.apply(decile_spread, axis=1)

    new_high = (wide >= roll_max_252)
    new_low = (wide <= roll_min_252)
    feats["new_high_frac"] = (new_high & valid).sum(axis=1) / n_valid.replace(0, np.nan)
    feats["new_low_frac"] = (new_low & valid).sum(axis=1) / n_valid.replace(0, np.nan)
    feats["hilo_spread"] = feats["new_high_frac"] - feats["new_low_frac"]

    feats = feats[feats["n_tickers"] >= MIN_TICKERS_PER_DAY].drop(columns=["n_tickers"])
    feats.index.name = "date"
    feats.to_csv(OUT_PATH)

    print(f"\n[breadth_features] {len(feats)} dates -> {OUT_PATH} "
          f"({feats.index.min().date()} - {feats.index.max().date()})")
    print("\ncoverage (non-null %):")
    print((feats.notna().mean() * 100).round(1).to_string())
    print("\nsample stats:")
    print(feats.describe().round(4).to_string())


if __name__ == "__main__":
    main()
