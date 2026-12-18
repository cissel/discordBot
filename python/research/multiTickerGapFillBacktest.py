#!/usr/bin/env python3
"""
multiTickerGapFillBacktest.py (research spike, Oct'26)
=========================================================
Pooled cross-sectional gap-fill backtest on the multi-ticker block-print
events (multiTickerBlockSignals.py), using the EXACT same strategy mechanics
as the existing SPY-only baseline (blockFilteredStrategies.py /
blockGapStrategy.py) so the result is directly comparable:
  - Direction: above_market ("bull") blocks only, same as the SPY baseline.
  - Entry: T+1 open. Exit: price reaches back to the block print level (gap
    fill) within 1 month, else forced exit at the 1mo close.
  - TC: 0.01% per side (same as SPY version).
  - Portfolio: equal-weight across whichever names have an open trade on a
    given day (generalizes the SPY single-underlying "100% invested when any
    trade open" rule to N tickers).

Strictness fix: raw detection produced ~3.4 events/ticker-day (vs SPY's own
historical ~0.61/day) because large-cap order flow clears a %-of-ADV volume
threshold far more easily than SPY's. Filtering post-hoc to the TOP 20% of
dollar_value PER TICKER (no re-fetch needed) brings the rate back in line
with SPY's own calibration (~0.70/ticker-day) while keeping the 10-ticker,
6-month pooled sample far larger than SPY's 897-event/4-year history.

THROWAWAY: delete once the finding is reported, per the house methodology.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import pandas as pd

from multiTickerBlockSignals import TICKERS, fetch_daily_bars, START_DATE, END_DATE
from datetime import timedelta

OUT_DIR = os.path.expanduser("~/discordBot/outputs/research/multiticker")
EVENTS_CSV = os.path.join(OUT_DIR, "block_events_multi.csv")
OUTCOMES_CSV = os.path.join(OUT_DIR, "block_outcomes_multi.csv")
TC = 0.0001
DOLLAR_PCT_KEEP = 0.20   # keep top 20% of dollar_value PER TICKER


def main():
    events = pd.read_csv(EVENTS_CSV, parse_dates=["trade_date"])
    outcomes = pd.read_csv(OUTCOMES_CSV, parse_dates=["trade_date"])
    merged = events.merge(
        outcomes, on=["ticker", "trade_date", "size", "deviation", "dollar_value", "exchange"],
        how="inner", suffixes=("", "_out"))
    print(f"Raw pooled events (all directions): {len(merged)}")

    bull = merged[merged["direction"] == "above_market"].copy()
    print(f"Bull (above_market) blocks, unfiltered: {len(bull)}")

    # Apply the per-ticker top-20%-by-dollar_value strictness filter
    bull["_keep_thresh"] = bull.groupby("ticker")["dollar_value"].transform(
        lambda s: s.quantile(1 - DOLLAR_PCT_KEEP))
    bull_f = bull[bull["dollar_value"] >= bull["_keep_thresh"]].copy()
    print(f"Bull blocks after top-{DOLLAR_PCT_KEEP*100:.0f}%-per-ticker filter: {len(bull_f)}  "
          f"(rate: {len(bull_f)/(len(TICKERS)*((END_DATE-START_DATE).days*5/7)):.3f}/ticker-day, "
          f"SPY historical ~0.61/ticker-day)")
    print(bull_f["ticker"].value_counts())

    # Fetch daily bars per ticker (cheap: 10 requests)
    bars = {}
    for t in TICKERS:
        b = fetch_daily_bars(t, START_DATE - timedelta(days=10), END_DATE + timedelta(days=35))
        b["date"] = pd.to_datetime(b["date"])
        bars[t] = b.set_index("date").sort_index()
        print(f"  {t}: {len(b)} daily bars")

    all_dates = sorted(set().union(*[set(b.index) for b in bars.values()]))
    all_dates = pd.DatetimeIndex(all_dates)
    n_days = len(all_dates)

    def build_trades(ev_subset):
        rows = []
        for _, row in ev_subset.iterrows():
            t = row["ticker"]
            b = bars[t]
            dates_arr = b.index
            block_px = float(row["block_price"]) if "block_price" in row and not pd.isna(row["block_price"]) else float(row["price"])
            signal_date = pd.Timestamp(row["trade_date"]).normalize()
            future_idx = dates_arr.searchsorted(signal_date, side="right")
            if future_idx >= len(dates_arr):
                continue
            entry_date = dates_arr[future_idx]
            entry_px = float(b["open"].iloc[future_idx])
            filled, exit_date, exit_px = False, None, None
            end_idx = min(future_idx + 22, len(dates_arr))
            for i in range(future_idx, end_idx):
                if float(b["high"].iloc[i]) >= block_px:
                    exit_date, exit_px, filled = dates_arr[i], block_px, True
                    break
            if not filled:
                i = end_idx - 1
                exit_date, exit_px = dates_arr[i], float(b["close"].iloc[i])
            ret = (exit_px / entry_px - 1) - 2 * TC
            rows.append(dict(ticker=t, entry_date=entry_date, exit_date=exit_date,
                              entry_px=entry_px, exit_px=exit_px, filled=filled, ret=ret))
        return pd.DataFrame(rows)

    def equity_curve(trades_df):
        """Equal-weight across names with an open trade that day; cash otherwise."""
        port_ret = np.zeros(n_days)
        n_open = np.zeros(n_days)
        for t in TICKERS:
            b = bars[t]
            close_arr = b["close"].reindex(all_dates).ffill().values
            ret_arr = np.zeros(n_days)
            ret_arr[1:] = close_arr[1:] / np.where(close_arr[:-1] == 0, np.nan, close_arr[:-1]) - 1
            ret_arr = np.nan_to_num(ret_arr, nan=0.0)
            t_trades = trades_df[trades_df["ticker"] == t]
            if t_trades.empty:
                continue
            entry_idxs = all_dates.searchsorted(t_trades["entry_date"].values)
            exit_idxs = all_dates.searchsorted(t_trades["exit_date"].values, side="right")
            active = np.zeros(n_days, dtype=bool)
            for ei, ex in zip(entry_idxs, exit_idxs):
                active[ei:ex] = True
            port_ret += active * ret_arr
            n_open += active.astype(int)
        with np.errstate(divide="ignore", invalid="ignore"):
            avg_ret = np.where(n_open > 0, port_ret / np.maximum(n_open, 1), 0.0)
        eq = np.cumprod(1 + avg_ret)
        return pd.Series(eq, index=all_dates), n_open

    def metrics(eq, trades_df, label):
        dr = pd.Series(eq).pct_change().dropna()
        sharpe = dr.mean() / dr.std() * np.sqrt(252) if dr.std() > 0 else 0
        mdd = ((pd.Series(eq) - pd.Series(eq).cummax()) / pd.Series(eq).cummax()).min()
        total = eq[-1] / eq[0] - 1
        wr = (trades_df["ret"] > 0).mean() * 100 if len(trades_df) else 0
        fr = trades_df["filled"].mean() * 100 if len(trades_df) else 0
        print(f"  {label:<40} Sharpe {sharpe:+.3f}  MaxDD {mdd*100:+.2f}%  "
              f"TotalRet {total*100:+.2f}%  n={len(trades_df)}  WinRate {wr:.1f}%  FillRate {fr:.1f}%")
        return dict(sharpe=sharpe, max_dd=mdd, total_return=total, n=len(trades_df), win_rate=wr)

    print(f"\n{'='*70}\nBASELINE (no filter, all bull blocks)\n{'='*70}")
    trd_base = build_trades(bull)
    eq_base, _ = equity_curve(trd_base)
    metrics(eq_base.values, trd_base, "Unfiltered pooled (10 tickers)")

    print(f"\n{'='*70}\nTOP-{DOLLAR_PCT_KEEP*100:.0f}%-PER-TICKER DOLLAR FILTER\n{'='*70}")
    trd_f = build_trades(bull_f)
    eq_f, n_open_f = equity_curve(trd_f)
    metrics(eq_f.values, trd_f, f"Filtered pooled (10 tickers, top {DOLLAR_PCT_KEEP*100:.0f}%)")
    print(f"  Max concurrent open positions: {n_open_f.max():.0f}  "
          f"Mean when invested: {n_open_f[n_open_f>0].mean():.2f}")

    # Per-ticker breakdown (is the edge broad-based or one name driving it?)
    print(f"\n{'='*70}\nPER-TICKER BREAKDOWN (filtered set)\n{'='*70}")
    for t in TICKERS:
        sub = trd_f[trd_f["ticker"] == t]
        if sub.empty:
            print(f"  {t}: 0 trades")
            continue
        wr = (sub["ret"] > 0).mean() * 100
        mean_ret = sub["ret"].mean() * 100
        print(f"  {t}: n={len(sub)}  win_rate={wr:.1f}%  mean_ret/trade={mean_ret:+.3f}%")

    trd_f.to_csv(os.path.join(OUT_DIR, "filtered_trades.csv"), index=False)
    eq_f.to_csv(os.path.join(OUT_DIR, "filtered_equity.csv"))
    print(f"\nSaved trades/equity to {OUT_DIR}")


if __name__ == "__main__":
    main()
