#!/usr/bin/env python3
"""
crypto_grid_trend_filter_study.py
==================================
Follow-up to crypto_grid_study.py (ALL FAIL, Oct 2026): the diagnosed failure
mode was "sells the upside early, buys the downside until the kill switch
realizes the loss" -- the grid is a long-only mean-reversion overlay that
fights sustained downtrends. This tests the evidence-backed fix flagged in
that study's own write-up: a trend filter that pauses/exits the grid when
price is below its own trailing SMA, same mechanism as the already-validated
SPY autopilot 200dma rule (horizon_baseline_summary.md: PASS for 200dma).

This does NOT test literal "fade the grid" (sell dips / buy rips), which is
a momentum bet -- the closest analog in this research program (SPY intraday
momentum, first 30m -> last 30m) FAILED outright, so that idea is not
re-tested here without new evidence.

Mechanism (identical grid engine to crypto_grid_study.py, only addition is
the trend gate):
  - Daily close/SMA_N computed from COMPLETED daily bars only (no lookahead,
    same pattern as the live ATR calc: trend_ok(day D) uses the close and
    SMA as of day D-1).
  - trend_ok(D) = close[D-1] > SMA_N(close)[D-1]
  - While trend_ok is True: identical grid behavior to the baseline study.
  - While trend_ok is False: grid stays/goes flat (no new inits; if already
    live when trend flips down, force-flatten at that bar's close with the
    taker fee, same accounting as a breakout flatten) until trend_ok is True
    again.

Tested on SMA_50 and SMA_100 (sensitivity check), BTC/ETH/SOL, same 12-month
1-minute primary window and live halt policy as the original study, same
PASS/PARTIAL/FAIL rule and half-split requirement.

Outputs: outputs/research/structural/crypto_grid_trend_filter_results.csv,
         crypto_grid_trend_filter_summary.md
"""
import os
import sys
import math
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from crypto_grid_study import (  # noqa: E402
    BUDGETS, MAKER_FEE, TAKER_FEE, ATR_WINDOW, PESSIMISTIC_DAYS, PRIMARY_WINDOW_DAYS,
    BREAKOUT_ATR_MULT, build_grid, daily_atr_series, atr_for, sharpe, max_drawdown,
    newey_west_t, benchmark_series, evaluate, verdict, load,
)

ROOT = os.path.expanduser("~/discordBot")
OUT = os.path.join(ROOT, "outputs/research/structural")
SMA_WINDOWS = [50, 100]

LOG_LINES = []


def log(s=""):
    print(s)
    LOG_LINES.append(str(s))


def daily_sma_series(daily, window):
    """trend_ok table: for UTC date D, close[D-1] and SMA_window(close)[D-1],
    using only COMPLETED days strictly before D (shift +1 day, same pattern
    as crypto_grid_study.daily_atr_series)."""
    d = daily.copy()
    d["date"] = pd.to_datetime(d["t"], utc=True).dt.floor("D")
    d = d.sort_values("date").reset_index(drop=True)
    sma = d["c"].rolling(window).mean()
    out = pd.DataFrame({"date": d["date"] + pd.Timedelta(days=1),
                         "close": d["c"].values, "sma": sma.values})
    return out.dropna().set_index("date")


def trend_ok_for(trend_tab, ts):
    day = ts.floor("D")
    sub = trend_tab.loc[:day]
    if sub.empty:
        return None  # unknown -> treated as "do not trade" by caller
    r = sub.iloc[-1]
    return bool(r["close"] > r["sma"])


# ── simulator: crypto_grid_study.simulate() + a trend gate ────────────────
def simulate_trend_gated(bars, atr_tab, trend_tab, budget, policy, breakout_on_wicks, label=""):
    t_idx = pd.DatetimeIndex(pd.to_datetime(bars["t"], utc=True))
    o = bars["o"].values.astype(float)
    h = bars["h"].values.astype(float)
    l = bars["l"].values.astype(float)
    c = bars["c"].values.astype(float)
    n = len(t_idx)
    day_of = t_idx.floor("D")

    cash = 0.0
    lots = []
    pos = 0.0
    orders = []
    levels = []
    lower = upper = atr_abs = qty_per = 0.0
    halted = True
    resume_at = None
    stats = dict(rt_income=0.0, maker_fees=0.0, taker_fees=0.0, halt_loss=0.0, round_trips=0,
                 halts=0, inits=0, trend_halts=0, max_inv_usd=0.0, buy_fills=0, sell_fills=0,
                 overwrite=0, untracked_fills=0, bars_trend_blocked=0)
    inv_usd_sum = 0.0
    in_market_bars = 0
    daily_rows = []
    last_px = c[0]

    def do_init(i):
        nonlocal levels, lower, upper, atr_abs, qty_per, orders, halted
        mid = o[i]
        a = atr_for(atr_tab, t_idx[i])
        if a is None:
            return False
        a_abs, a_pct = a
        levels, lower, upper, spacing, qty_per = build_grid(mid, a_pct, budget)
        atr_abs = a_abs
        orders = [{"j": j, "side": "buy", "qty": qty_per, "active_from": i, "tracked": True}
                  for j, lv in enumerate(levels) if lv < mid]
        halted = False
        stats["inits"] += 1
        return True

    def place(j, side, q, active_from):
        for od in orders:
            if od["j"] == j and od["tracked"]:
                od["tracked"] = False
                stats["overwrite"] += 1
        orders.append({"j": j, "side": side, "qty": q, "active_from": active_from, "tracked": True})

    def force_flatten(i, px, reason):
        nonlocal cash, lots, pos, orders, halted
        if pos > 1e-12:
            cash += px * pos * (1 - TAKER_FEE)
            stats["taker_fees"] += px * pos * TAKER_FEE
            stats["halt_loss"] += sum((lot[0] - px) * lot[1] for lot in lots)
        lots, pos = [], 0.0
        orders = []
        halted = True
        stats["halts"] += 1
        if reason == "trend":
            stats["trend_halts"] += 1

    for i in range(n):
        ts = t_idx[i]
        ok = trend_ok_for(trend_tab, ts)
        ok = True if ok is None else ok  # before trend history exists: behave like baseline (don't block)

        if halted:
            if not ok:
                stats["bars_trend_blocked"] += 1
            elif resume_at is None or ts >= resume_at:
                do_init(i)
        elif not ok:
            # trend just turned bad (or still bad) while live -> flatten now at this bar's close
            force_flatten(i, c[i], "trend")
            resume_at = None  # re-init as soon as trend_ok flips back True
        if not halted:
            in_market_bars += 1
            buf = BREAKOUT_ATR_MULT * atr_abs
            if breakout_on_wicks:
                broke_dn, broke_up = l[i] < lower - buf, h[i] > upper + buf
                broke = broke_dn or broke_up
                px_halt = (lower - buf) if broke_dn else (upper + buf)
            else:
                broke = c[i] < lower - buf or c[i] > upper + buf
                px_halt = c[i]
            fills = []
            if not (broke and breakout_on_wicks):
                for od in orders:
                    if od["active_from"] > i:
                        continue
                    lv = levels[od["j"]]
                    if od["side"] == "buy" and l[i] <= lv:
                        fills.append(od)
                    elif od["side"] == "sell" and h[i] >= lv:
                        fills.append(od)
            for od in fills:
                j, side, q = od["j"], od["side"], od["qty"]
                lv = levels[j]
                orders.remove(od)
                if side == "buy":
                    cash -= lv * q * (1 + MAKER_FEE)
                    stats["maker_fees"] += lv * q * MAKER_FEE
                    lots.append([lv, q])
                    pos += q
                    stats["buy_fills"] += 1
                    if not od["tracked"]:
                        stats["untracked_fills"] += 1
                    elif j + 1 < len(levels):
                        place(j + 1, "sell", q, i + 1)
                else:
                    cash += lv * q * (1 - MAKER_FEE)
                    stats["maker_fees"] += lv * q * MAKER_FEE
                    buy_cost = levels[j - 1] if j > 0 else lv
                    stats["rt_income"] += (lv - buy_cost) * q
                    stats["round_trips"] += 1
                    stats["sell_fills"] += 1
                    k = next((m for m, lot in enumerate(lots) if abs(lot[0] - buy_cost) < 1e-6 * buy_cost), None)
                    if k is None:
                        k = 0
                    lots[k][1] -= q
                    if lots[k][1] <= 1e-12:
                        lots.pop(k)
                    pos -= q
                    if not od["tracked"]:
                        stats["untracked_fills"] += 1
                    elif j - 1 >= 0:
                        place(j - 1, "buy", q, i + 1)
            if broke:
                force_flatten(i, px_halt, "breakout")
                if policy == "live":
                    resume_at = day_of[i] + pd.Timedelta(days=1)
                else:
                    resume_at = ts + pd.Timedelta(days=PESSIMISTIC_DAYS)
        inv = pos * c[i]
        inv_usd_sum += inv
        if inv > stats["max_inv_usd"]:
            stats["max_inv_usd"] = inv
        last_px = c[i]
        d = day_of[i]
        if i == n - 1 or day_of[i + 1] != d:
            daily_rows.append((d, cash + pos * c[i], c[i], inv, 0 if halted else 1))

    unreal = sum((last_px - lot[0]) * lot[1] for lot in lots)
    total = cash + pos * last_px
    fees = stats["maker_fees"] + stats["taker_fees"]
    inv_loss = -unreal
    ident = stats["rt_income"] - fees - stats["halt_loss"] - inv_loss
    assert abs(ident - total) < 1e-6 * max(1.0, abs(total)), (ident, total)
    daily = pd.DataFrame(daily_rows, columns=["date", "pnl", "close", "inv_usd", "in_market"])
    res = dict(stats)
    res.update(total_pnl=total, unrealized=unreal, inventory_loss=inv_loss, fees=fees,
               avg_inv_usd=inv_usd_sum / n, max_inv_pct=stats["max_inv_usd"] / budget * 100.0,
               days_in_market=float(daily["in_market"].sum()), days_total=len(daily),
               final_pos=pos, bars=n)
    return res, daily


def main():
    results = []
    verdicts = {}
    book_daily_by_w = {}

    for sma_w in SMA_WINDOWS:
        book_daily = {}
        for sym in BUDGETS:
            daily_bars = load(sym, "1Day")
            atr_tab = daily_atr_series(daily_bars)
            trend_tab = daily_sma_series(daily_bars, sma_w)
            budget = BUDGETS[sym]
            bars = load(sym, "1Min")
            end_ts = bars["t"].iloc[-1]
            bars = bars[bars["t"] >= end_ts - pd.Timedelta(days=PRIMARY_WINDOW_DAYS)].reset_index(drop=True)

            res, daily = simulate_trend_gated(bars, atr_tab, trend_tab, budget, "live", breakout_on_wicks=False)
            m, bh_vm, bh_full = evaluate(daily, budget)
            mid_date = daily["date"].iloc[len(daily) // 2]
            h1 = daily[daily["date"] < mid_date].reset_index(drop=True)
            h2 = daily[daily["date"] >= mid_date].reset_index(drop=True)
            h1b = h1.copy()
            h2b = h2.copy(); h2b["pnl"] = h2b["pnl"] - h1["pnl"].iloc[-1]
            m1, _, _ = evaluate(h1b, budget)
            m2, _, _ = evaluate(h2b, budget)
            v = verdict(m, m1, m2)

            row = dict(sma_window=sma_w, symbol=sym, budget=budget, days=len(daily),
                       days_in_market=res["days_in_market"], pct_time_in_market=res["days_in_market"] / max(1, len(daily)) * 100,
                       round_trips=res["round_trips"], halts=res["halts"], trend_halts=res["trend_halts"],
                       breakout_halts=res["halts"] - res["trend_halts"],
                       rt_income_gross=res["rt_income"], fees=res["fees"], halt_loss_gross=res["halt_loss"],
                       unrealized_end=res["unrealized"], total_pnl_net=res["total_pnl"],
                       total_pnl_pct=res["total_pnl"] / budget * 100,
                       sharpe=m["sharpe"], mdd_usd=m["mdd"], nw_t=m["nw_t"],
                       bh_vm_pnl=m["bh_vm_pnl"], bh_vm_sharpe=m["bh_vm_sharpe"], bh_vm_mdd=m["bh_vm_mdd"],
                       h1_pnl=m1["total_pnl"], h1_sharpe=m1["sharpe"], h1_bh_vm_sharpe=m1["bh_vm_sharpe"],
                       h2_pnl=m2["total_pnl"], h2_sharpe=m2["sharpe"], h2_bh_vm_sharpe=m2["bh_vm_sharpe"],
                       verdict=v)
            results.append(row)
            verdicts[(sma_w, sym)] = (v, m, m1, m2)
            dd = daily.copy()
            dd["symbol"] = sym
            book_daily[sym] = dd
            log(f"SMA{sma_w} {sym}: total {res['total_pnl']:+.2f} (baseline-equivalent window) rt {res['round_trips']} "
                f"halts {res['halts']} (trend {res['trend_halts']} / breakout {res['halts']-res['trend_halts']}) "
                f"time_in_mkt {row['pct_time_in_market']:.0f}% sharpe {m['sharpe']:.2f} vs bh_vm {m['bh_vm_sharpe']:.2f} "
                f"mdd {m['mdd']:.0f} vs {m['bh_vm_mdd']:.0f} -> {v}")

        # book level for this SMA window
        syms = list(book_daily)
        bd = book_daily[syms[0]][["date"]].copy()
        bd["pnl"] = sum(book_daily[s]["pnl"].values for s in syms)
        pnl0 = np.concatenate([[0.0], bd["pnl"].values])
        # vol-matched bh book: recompute per-symbol bh_vm and sum (re-derive from daily frames)
        bh_vm_parts = []
        for s in syms:
            dsym = book_daily[s]
            avg_inv = float(dsym["inv_usd"].mean())
            start_px = float(dsym["close"].iloc[0])
            bh_vm_parts.append(benchmark_series(dsym, avg_inv, start_px) if avg_inv > 0 else np.zeros(len(dsym)))
        bh_vm_book = sum(bh_vm_parts)
        bm0 = np.concatenate([[0.0], bh_vm_book])
        mid_i = len(bd) // 2

        def book_metrics(a, b):
            return dict(total_pnl=float(a[-1] - a[0]), sharpe=sharpe(np.diff(a)), mdd=max_drawdown(a - a[0]),
                        bh_vm_sharpe=sharpe(np.diff(b)), bh_vm_mdd=max_drawdown(b - b[0]), bh_vm_pnl=float(b[-1] - b[0]))
        mb = book_metrics(pnl0, bm0)
        mb1 = book_metrics(pnl0[:mid_i + 1], bm0[:mid_i + 1])
        mb2 = book_metrics(pnl0[mid_i:], bm0[mid_i:])
        vb = verdict(mb, mb1, mb2)
        results.append(dict(sma_window=sma_w, symbol="BOOK", budget=sum(BUDGETS.values()), days=len(bd),
                             total_pnl_net=mb["total_pnl"], total_pnl_pct=mb["total_pnl"] / sum(BUDGETS.values()) * 100,
                             sharpe=mb["sharpe"], mdd_usd=mb["mdd"], bh_vm_pnl=mb["bh_vm_pnl"],
                             bh_vm_sharpe=mb["bh_vm_sharpe"], bh_vm_mdd=mb["bh_vm_mdd"],
                             h1_pnl=mb1["total_pnl"], h1_sharpe=mb1["sharpe"], h1_bh_vm_sharpe=mb1["bh_vm_sharpe"],
                             h2_pnl=mb2["total_pnl"], h2_sharpe=mb2["sharpe"], h2_bh_vm_sharpe=mb2["bh_vm_sharpe"],
                             verdict=vb))
        verdicts[(sma_w, "BOOK")] = (vb, mb, mb1, mb2)
        log(f"SMA{sma_w} BOOK: total {mb['total_pnl']:+.2f} sharpe {mb['sharpe']:.2f} vs bh_vm {mb['bh_vm_sharpe']:.2f} "
            f"mdd {mb['mdd']:.0f} vs {mb['bh_vm_mdd']:.0f} -> {vb}")
        book_daily_by_w[sma_w] = book_daily

    os.makedirs(OUT, exist_ok=True)
    R = pd.DataFrame(results)
    for c in R.columns:
        if R[c].dtype.kind == "f":
            R[c] = R[c].round(3)
    R.to_csv(os.path.join(OUT, "crypto_grid_trend_filter_results.csv"), index=False)
    write_summary(R, verdicts)
    with open(os.path.join(OUT, "crypto_grid_trend_filter_run.log"), "w") as f:
        f.write("\n".join(LOG_LINES) + "\n")


def write_summary(R, verdicts):
    lines = ["# Crypto grid + trend filter (SMA gate): does pausing the grid below its own trailing SMA fix the Oct 2026 FAIL verdict?", ""]
    lines.append("Follow-up to crypto_grid_study.py (baseline: ALL FAIL -- BTC -$182, ETH -$565, SOL -$14, BOOK -$762, "
                  "12mo 1-min window, live halt policy). Diagnosed mechanism: the grid sells the upside early and buys the "
                  "downside until the kill switch realizes the loss -- a long-only mean-reversion overlay fighting a down year.")
    lines.append("")
    lines.append("Fix tested: gate the SAME grid engine (identical build_grid/fill/re-arm/breakout logic) with a trend filter -- "
                  "init/stay live only while close[D-1] > SMA_N(close)[D-1] (completed daily bars, no lookahead, same pattern as "
                  "the live ATR calc). If trend flips down while the grid is live, force-flatten immediately (taker fee) and stay "
                  "flat until price recovers above the SMA. Tested N=50 and N=100 for sensitivity. This is NOT a literal 'fade "
                  "the grid' (sell dips/buy rips momentum bet) -- that idea has no supporting evidence in this research program "
                  "(SPY intraday momentum FAILED outright) and is not tested here.")
    lines.append("")
    lines.append("Same pre-registered pass rule as the baseline study: PASS if net P&L>0, Sharpe>vol-matched B&H Sharpe, "
                  "MDD<vol-matched B&H MDD, all three in both halves. PARTIAL if P&L>0 but a benchmark condition fails. FAIL otherwise.")
    lines.append("")
    lines.append("## Verdicts")
    for (sma_w, sym), (v, m, m1, m2) in verdicts.items():
        lines.append(f"  SMA{sma_w} {sym}: {v}  (net P&L {m['total_pnl']:+.2f}, Sharpe {m['sharpe']:.2f} vs B&H vol-matched {m['bh_vm_sharpe']:.2f}, "
                     f"MDD {m['mdd']:.0f} vs {m['bh_vm_mdd']:.0f}; H1 P&L {m1['total_pnl']:+.2f} Sharpe {m1['sharpe']:.2f} vs {m1['bh_vm_sharpe']:.2f}; "
                     f"H2 P&L {m2['total_pnl']:+.2f} Sharpe {m2['sharpe']:.2f} vs {m2['bh_vm_sharpe']:.2f})")
    lines.append("")
    lines.append("## Full results table")
    cols = ["sma_window", "symbol", "budget", "days", "days_in_market", "pct_time_in_market", "round_trips",
            "halts", "trend_halts", "breakout_halts", "rt_income_gross", "fees", "halt_loss_gross",
            "unrealized_end", "total_pnl_net", "total_pnl_pct", "sharpe", "mdd_usd", "nw_t",
            "bh_vm_pnl", "bh_vm_sharpe", "bh_vm_mdd", "h1_pnl", "h1_sharpe", "h2_pnl", "h2_sharpe", "verdict"]
    lines.append(R[[c for c in cols if c in R.columns]].to_string(index=False))
    lines.append("")
    # baseline comparison line (hardcoded from crypto_grid_summary.md, same window/policy)
    lines.append("## Baseline (no trend filter, same window/policy, from crypto_grid_summary.md)")
    lines.append("  BTC/USD: -182.37 (Sharpe -0.97 vs bh_vm -0.82)   ETH/USD: -565.06 (Sharpe -2.12 vs bh_vm -1.01)   "
                 "SOL/USD: -14.50 (Sharpe -0.06 vs bh_vm -1.17)   BOOK: -761.93 (Sharpe -1.20 vs bh_vm -1.07)")
    with open(os.path.join(OUT, "crypto_grid_trend_filter_summary.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
