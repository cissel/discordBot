#!/usr/bin/env python3
"""
vix_futures_speculator_positioning_WFCV.py  (pre-registered, Oct 31 2026)
===========================================================================
Strategy-backtest stage for the vix_futures_speculator_positioning candidate
(queue id, status=backtest_strategy). The pre-registered hypothesis test
(vix_futures_speculator_positioning_study.py) found that the PRIMARY thesis
cell (extreme net-SHORT speculator positioning in VIX futures -> forward
VIX spike) FAILS outright (sign flips between chronological halves). A
DIFFERENT pre-registered cell in the same family -- the opposite tail,
extreme net-LONG Non-Commercial positioning in VIX futures (CBOE Futures
Exchange, 1170E1, Legacy Futures-Only report) -- PASSES: top decile of
noncomm_net_ratio predicts a LOWER forward-4-week VIX level (NW t=-3.59,
bonf_p=0.0059, both halves agree, n=112), and survives disclosed post-hoc
robustness checks (excluding the thin 2004-2006 market-formation period
the effect gets STRONGER not weaker, t=-4.53; pre-2016 vs post-2016 splits
both individually significant with the same sign). Economic read: when
speculators are extremely net-long VIX futures (crowded bet ON volatility,
typically built up into/just after a vol spike), VIX subsequently falls --
a classic "fading the crowded vol-long" contrarian pattern, mechanically
consistent with VIX/SPX's well-known strong negative correlation (an
expected VIX decline implies an expected SPX tailwind over the same
window). This is the hypothesis actually translated into a strategy here,
NOT the original net-short/vol-spike framing the queue entry proposed
(which failed cleanly).

No lookahead: the extreme-long-decile flag is computed WALK-FORWARD -- a
trailing 520-weekly-report (~10y) rolling percentile rank of
noncomm_net_ratio, min_periods=260 (~5y), so by the time the SPX backtest
window starts (2011-05, bounded by spy_gex_daily.csv) there are already
~7 years of COT history (2004-2011) behind the percentile calc. The signal
becomes usable only from release_date + 1 trading day (as-of Tuesday + 3
calendar days to the Friday release, then the next trading day after
that) -- same convention as the hypothesis-test stage and cot_positioning_study.py.
The weekly flag is forward-filled onto the SPX daily calendar via
merge_asof (step function, held constant until the next weekly release).

BASELINE: SPY always long at 1.0x notional (buy-and-hold).
PROPOSED: SPY long at 1.0x notional, tilted UP to 1.5x on any day where the
walk-forward extreme-net-long-decile flag (>=90th trailing percentile) is
active -- a realistic, non-aggressive leverage tilt (same fixed constant
used in halloween_sell_in_may_seasonality_WFCV.py, not fit to this data).
2bp transaction cost charged on every exposure change (ramp up/down).

PASS RULE (strategy-backtest stage, all must hold vs BASELINE):
  (a) PROPOSED Sharpe (daily, annualized) > BASELINE Sharpe
  (b) PROPOSED worst calendar-month return not worse than BASELINE's worst month
  (c) PROPOSED mean daily return > 0 in BOTH chronological halves
  (d) PROPOSED NW t-stat (5 lags) on daily returns >= 2.0
  (e) PROPOSED mean daily return > 0 in a held-out final-20%-of-sample window
If ALL hold: candidate -> READY_FOR_JAMES_REVIEW (hard stop, James decides).
Otherwise: done_fail at the backtest stage.

Outputs:
  outputs/research/structural/vix_futures_speculator_positioning_WFCV_results.csv
  outputs/research/structural/vix_futures_speculator_positioning_WFCV_daily.csv
  outputs/research/structural/vix_futures_speculator_positioning_WFCV_summary.md
  outputs/research/structural/vix_futures_speculator_positioning_WFCV.png (R, navy theme)

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/vix_futures_speculator_positioning_WFCV.py
"""
import os
import sys
import subprocess

import numpy as np
import pandas as pd

BASE = os.path.expanduser("~/discordBot")
CACHE = os.path.join(BASE, "outputs/markets/cache")
OUT = os.path.join(BASE, "outputs/research/structural")
NW_LAGS = 5
TRAIL_WIN = 520       # weekly reports, ~10y
MIN_PERIODS = 260     # ~5y
Q_THRESH = 0.90        # top decile, fixed constant from the hypothesis-test stage
TILT = 1.5             # realistic, non-aggressive leverage tilt, fixed before looking at magnitudes
COST_PER_FLIP = 0.0002  # 2bp, plain equity leverage ramp


def nw_t(x, lags=NW_LAGS):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 10:
        return np.nan
    m = x.mean()
    u = x - m
    s = (u @ u) / n
    for L in range(1, lags + 1):
        w = 1.0 - L / (lags + 1.0)
        s += 2.0 * w * np.sum(u[L:] * u[:-L]) / n
    se = np.sqrt(max(s, 0) / n)
    return float(m / se) if se > 0 else np.nan


def load():
    spx = pd.read_csv(f"{CACHE}/spy_gex_daily.csv", parse_dates=["date"])
    spx = spx[["date", "price"]].dropna().sort_values("date").drop_duplicates("date").reset_index(drop=True)
    spx["ret"] = spx["price"].pct_change()
    trading_days = spx["date"].values

    cot = pd.read_csv(f"{CACHE}/vix_futures_cot.csv", parse_dates=["as_of_date", "release_date"])
    fo = cot[cot["report_type"] == "futures_only"].sort_values("release_date").reset_index(drop=True)

    # walk-forward trailing percentile rank of noncomm_net_ratio (no lookahead:
    # at report i, only uses reports [i-TRAIL_WIN+1 .. i], rank of the CURRENT
    # value within that trailing window) -- same construction as
    # cboe_putcall_ratio_extremes_WFCV.py's trailing-756d percentile.
    nr = fo["noncomm_net_ratio"].values
    n = len(nr)
    pct = np.full(n, np.nan)
    for i in range(n):
        lo = max(0, i - TRAIL_WIN + 1)
        if i - lo + 1 < MIN_PERIODS:
            continue
        window = nr[lo:i + 1]
        pct[i] = (window < nr[i]).mean()
    fo["ratio_pctile"] = pct
    fo["extreme_long_flag"] = (fo["ratio_pctile"] >= Q_THRESH).astype(float)
    fo = fo.dropna(subset=["ratio_pctile"]).reset_index(drop=True)

    # map each release_date to the next SPX trading day (no lookahead: the
    # report isn't public until release_date, and even then only usable
    # once markets reopen) -- same convention as the hypothesis-test stage.
    def next_trading_day(d):
        idx = np.searchsorted(trading_days, np.datetime64(d), side="left")
        return trading_days[idx] if idx < len(trading_days) else pd.NaT

    fo["avail_date"] = fo["release_date"].apply(next_trading_day)
    fo = fo.dropna(subset=["avail_date"]).sort_values("avail_date").reset_index(drop=True)

    # forward-fill the weekly flag onto the SPX daily calendar (step function,
    # held constant until the next weekly release becomes available).
    d = pd.merge_asof(spx, fo[["avail_date", "extreme_long_flag", "ratio_pctile"]].rename(columns={"avail_date": "date"}),
                       on="date", direction="backward")
    d = d.dropna(subset=["ret", "extreme_long_flag"]).reset_index(drop=True)

    d["exposure_base"] = 1.0
    d["exposure_prop"] = np.where(d["extreme_long_flag"] == 1.0, TILT, 1.0)
    d["half"] = np.where(d["date"] < d["date"].iloc[len(d) // 2], "H1", "H2")
    holdout_start = d["date"].iloc[int(len(d) * 0.80)]
    d["holdout"] = d["date"] >= holdout_start
    return d, holdout_start


def run(d, expcol):
    exposure = d[expcol]
    ret = d["ret"] * exposure
    flips = exposure.diff().abs().fillna(0.0)
    ret = ret - flips * COST_PER_FLIP
    return ret, exposure


def stats_for(label, ret, exposure, d, holdout_start):
    ann_sharpe = ret.mean() / ret.std() * np.sqrt(252) if ret.std() > 0 else np.nan
    cal = ret.groupby(d["date"].dt.to_period("M")).sum()
    worst_month = cal.min()
    h1 = ret[d["half"] == "H1"].mean()
    h2 = ret[d["half"] == "H2"].mean()
    hold = ret[d["holdout"]].mean()
    n_hold = int(d["holdout"].sum())
    return {
        "label": label, "mean_exposure": round(float(exposure.mean()), 3),
        "mean_daily_ret": round(float(ret.mean()), 6), "ann_sharpe": round(float(ann_sharpe), 3),
        "worst_month_ret": round(float(worst_month), 4), "nw_t": round(nw_t(ret.values), 2),
        "mean_H1": round(float(h1), 6), "mean_H2": round(float(h2), 6),
        "mean_holdout": round(float(hold), 6), "n_holdout": n_hold,
        "total_ret": round(float((1 + ret).prod() - 1), 4),
    }


def main():
    d, holdout_start = load()
    print(f"[vix_futures_cot_WFCV] {len(d)} days, {d['date'].min().date()} -> {d['date'].max().date()}")
    print(f"  holdout window starts {holdout_start.date()} (final 20% of sample, n={int(d['holdout'].sum())})")
    print(f"  extreme-net-long flag (walk-forward trailing {TRAIL_WIN}w percentile >= {Q_THRESH}) active on "
          f"{int(d['extreme_long_flag'].sum())}/{len(d)} days ({d['extreme_long_flag'].mean():.1%})")

    ret_base, exp_base = run(d, "exposure_base")
    ret_prop, exp_prop = run(d, "exposure_prop")

    r_base = stats_for("BASELINE (SPY always long, 1.0x)", ret_base, exp_base, d, holdout_start)
    r_prop = stats_for(f"PROPOSED ({TILT}x tilt on walk-forward extreme-net-long decile)", ret_prop, exp_prop, d, holdout_start)

    res = pd.DataFrame([r_base, r_prop])
    res.to_csv(os.path.join(OUT, "vix_futures_speculator_positioning_WFCV_results.csv"), index=False)

    daily = d[["date", "ratio_pctile", "extreme_long_flag", "half", "holdout"]].copy()
    daily["ret_baseline"] = ret_base.values
    daily["ret_proposed"] = ret_prop.values
    daily.to_csv(os.path.join(OUT, "vix_futures_speculator_positioning_WFCV_daily.csv"), index=False)

    checks = {
        "a_sharpe_improves": r_prop["ann_sharpe"] > r_base["ann_sharpe"],
        "b_worst_month_not_worse": abs(r_prop["worst_month_ret"]) <= abs(r_base["worst_month_ret"]),
        "c_both_halves_positive": (r_prop["mean_H1"] > 0) and (r_prop["mean_H2"] > 0),
        "d_nw_t_ge_2": r_prop["nw_t"] >= 2.0,
        "e_holdout_positive": r_prop["mean_holdout"] > 0,
    }
    all_pass = all(checks.values())
    verdict = "READY_FOR_JAMES_REVIEW" if all_pass else "done_fail (backtest stage)"

    print("\n" + "=" * 100)
    print(res.to_string(index=False))
    print("=" * 100)
    print(f"\nPASS checks (PROPOSED vs BASELINE): {checks}")
    print(f"VERDICT: {verdict}")

    with open(os.path.join(OUT, "vix_futures_speculator_positioning_WFCV_summary.md"), "w") as f:
        f.write("# vix_futures_speculator_positioning: strategy-backtest stage (WFCV)\n\n")
        f.write(f"n={len(d)} days, {d['date'].min().date()} to {d['date'].max().date()} "
                "(bounded by spy_gex_daily.csv's 2011-05 start; the walk-forward percentile calc itself uses "
                "COT history back to 2004-07, so there are already ~7 years of lookback behind the percentile "
                f"by the time this backtest window opens). Holdout = final 20% of sample, starting "
                f"{holdout_start.date()} (n={int(d['holdout'].sum())} days), never used to fit anything "
                f"(trailing window {TRAIL_WIN} weekly reports, decile threshold {Q_THRESH}, and the {TILT}x tilt "
                "are all fixed constants carried over unchanged from the hypothesis-test stage / repo "
                "convention, not tuned on this data).\n\n")
        f.write("**IMPORTANT: this tests the OPPOSITE-tail finding from the original queue thesis.** The "
                "primary pre-registered cell (extreme net-SHORT speculator positioning -> forward VIX spike) "
                "failed cleanly at the hypothesis-test stage (sign flips between halves). The cell that "
                "survived and is tested here is the mirror-image: extreme net-LONG speculator positioning in "
                "VIX futures -> forward VIX DECLINE, translated into a SPY risk-on exposure tilt (an "
                "expected VIX decline implies an expected SPX tailwind via their strong negative correlation, "
                "not a direct test of the vol-spike thesis as originally framed).\n\n")
        f.write("BASELINE = SPY always long at 1.0x (buy-and-hold). PROPOSED = BASELINE but tilted up to "
                f"{TILT}x notional whenever the walk-forward trailing-{TRAIL_WIN}w percentile rank of VIX "
                "futures Non-Commercial net_ratio is in its top decile (the state found at the hypothesis "
                f"stage to predict a forward VIX decline). {COST_PER_FLIP*1e4:.0f}bp transaction cost charged "
                "per exposure change (plain equity/futures notional change, not options).\n\n")
        f.write(res.to_markdown(index=False) + "\n\n")
        f.write("## Pass checks (PROPOSED vs BASELINE)\n\n")
        for k, v in checks.items():
            f.write(f"- {k}: {'PASS' if v else 'FAIL'}\n")
        f.write(f"\n**VERDICT: {verdict}**\n\n")
        if all_pass:
            f.write("All criteria hold. This is a hard stop per protocol: do NOT wire into any live strategy. "
                    "Flag loudly to James in #test-env and await his decision.\n")
        else:
            f.write("At least one criterion fails: tilting SPY exposure up during the walk-forward "
                    "extreme-net-long VIX-futures-positioning decile does not reliably improve on simple "
                    "buy-and-hold once realistic walk-forward construction, transaction costs, and a held-out "
                    "window are applied. Close this candidate as done_fail at the backtest stage -- the "
                    "hypothesis-stage PASS (on the opposite tail from the original thesis) does not translate "
                    "into a usable timing strategy.\n")

    rp = os.path.join(BASE, "r/vixFuturesCotWFCVPlot.R")
    if os.path.exists(rp):
        r = subprocess.run(["Rscript", rp], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr[-800:], file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
