#!/usr/bin/env python3
"""
factor_style_rotation_WFCV.py  (pre-registered, Oct 30 2026)
================================================================
Strategy-backtest stage for the factor_style_rotation candidate. The
pre-registered hypothesis test (factor_style_rotation_study.py) found 31/32
cells FAIL once a methodology bug was caught and fixed mid-study (NW(5)
badly under-corrects forward-63d targets sampled daily -- Hodrick 1992
overlap correction requires lags matched to the horizon; a cell that showed
NW(5) t=+7.75 collapsed to t=+4.59 at the correct lag=62). The ONE surviving
cell after correction: VUG/VTV (growth-vs-value) ratio's 4th quintile (NOT
the most extreme 5th quintile -- an economically odd, non-monotonic pattern
worth flagging explicitly) -> elevated forward 63d SPX return excess,
NW t=+4.59, bonf_p=0.0001 (m=32), both halves agree, robust to excluding the
largest single year (2024, 35% of event-days: t=3.95) and a late-period
holdout (t=2.97). Real by the pre-registered bar, but weaker evidentially
than GEX/VIX-term (those have a clean dealer-hedging mechanism and
monotonic quintile structure; this does not).

No lookahead: the quintile cutoffs here MUST be computed walk-forward
(unlike the hypothesis-test stage's full-sample quantile cut) -- trailing
504-trading-day (~2y) percentile rank of the VUG/VTV ratio, min_periods=300,
lagged 1 extra day, "q4" defined as the fixed (60th, 80th] percentile band
carried over unchanged from the hypothesis-test stage (not re-fit here).

BASELINE: SPY always long 1.0x (buy-and-hold).
PROPOSED: SPY long at 1.3x notional when in the walk-forward q4 growth/
value-ratio regime, 1.0x otherwise (a realistic, non-aggressive tilt fixed
before looking at backtest magnitudes). 2bp transaction cost per exposure
change.

PASS RULE (strategy-backtest stage, all must hold vs BASELINE):
  (a) PROPOSED Sharpe (daily, annualized) > BASELINE Sharpe
  (b) PROPOSED worst calendar-month return not worse than BASELINE's worst month
  (c) PROPOSED mean daily return > 0 in BOTH chronological halves
  (d) PROPOSED NW t-stat (5 lags, daily returns -- NOT overlapping, so the
      flat default is correct here) >= 2.0
  (e) PROPOSED mean daily return > 0 in a held-out final-20%-of-sample window
If ALL hold: candidate -> READY_FOR_JAMES_REVIEW. Otherwise: done_fail.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/factor_style_rotation_WFCV.py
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
TRAIL_WIN = 504
MIN_PERIODS = 300
Q_LO, Q_HI = 0.60, 0.80   # the "q4" band, fixed constants from the hypothesis-test stage
TILT = 1.3
COST_PER_FLIP = 0.0002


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

    fac = pd.read_csv(f"{CACHE}/factor_rotation_etfs.csv", parse_dates=["date"])
    fac = fac.sort_values("date").drop_duplicates("date").reset_index(drop=True)

    d = spx.merge(fac, on="date", how="inner").dropna(subset=["VTV_close", "VUG_close", "ret"]).reset_index(drop=True)
    d["style_ratio"] = d["VUG_close"] / d["VTV_close"]

    sr = d["style_ratio"].values
    n = len(sr)
    pct = np.full(n, np.nan)
    for i in range(n):
        lo = max(0, i - TRAIL_WIN + 1)
        if i - lo + 1 < MIN_PERIODS:
            continue
        window = sr[lo:i + 1]
        pct[i] = (window < sr[i]).mean()
    d["style_pctile"] = pct
    d["in_q4"] = ((d["style_pctile"] > Q_LO) & (d["style_pctile"] <= Q_HI)).astype(float)
    d["in_q4_lag1"] = d["in_q4"].shift(1).values

    d = d.dropna(subset=["style_pctile", "in_q4_lag1"]).reset_index(drop=True)
    d["exposure_base"] = 1.0
    d["exposure_prop"] = np.where(d["in_q4_lag1"] == 1, TILT, 1.0)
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
    print(f"[factor_style_WFCV] {len(d)} days, {d['date'].min().date()} -> {d['date'].max().date()}")
    print(f"  holdout starts {holdout_start.date()} (n={int(d['holdout'].sum())})")
    print(f"  q4 regime flagged on {int(d['in_q4_lag1'].sum())}/{len(d)} days "
          f"({d['in_q4_lag1'].mean():.1%}) [walk-forward trailing {TRAIL_WIN}d percentile]")

    ret_base, exp_base = run(d, "exposure_base")
    ret_prop, exp_prop = run(d, "exposure_prop")

    r_base = stats_for("BASELINE (SPY always long 1.0x)", ret_base, exp_base, d, holdout_start)
    r_prop = stats_for(f"PROPOSED ({TILT}x in walk-forward q4 style regime)", ret_prop, exp_prop, d, holdout_start)

    res = pd.DataFrame([r_base, r_prop])
    res.to_csv(os.path.join(OUT, "factor_style_rotation_WFCV_results.csv"), index=False)

    daily = d[["date", "style_pctile", "in_q4_lag1", "half", "holdout"]].copy()
    daily["ret_baseline"] = ret_base.values
    daily["ret_proposed"] = ret_prop.values
    daily.to_csv(os.path.join(OUT, "factor_style_rotation_WFCV_daily.csv"), index=False)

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
    print(f"\nPASS checks: {checks}")
    print(f"VERDICT: {verdict}")

    with open(os.path.join(OUT, "factor_style_rotation_WFCV_summary.md"), "w") as f:
        f.write("# factor_style_rotation: strategy-backtest stage (WFCV)\n\n")
        f.write(f"n={len(d)} days, {d['date'].min().date()} to {d['date'].max().date()}. Holdout = final 20%, "
                f"starting {holdout_start.date()} (n={int(d['holdout'].sum())}). Walk-forward trailing "
                f"{TRAIL_WIN}d percentile of VUG/VTV ratio (min_periods={MIN_PERIODS}, lagged 1 day); q4 band "
                f"({Q_LO}, {Q_HI}] carried over unchanged from the hypothesis-test stage, not re-fit here.\n\n")
        f.write(f"BASELINE = SPY always long 1.0x. PROPOSED = {TILT}x exposure when in the walk-forward q4 "
                f"growth/value regime, 1.0x otherwise. {COST_PER_FLIP*1e4:.0f}bp cost per exposure flip.\n\n")
        f.write(res.to_markdown(index=False) + "\n\n")
        f.write("## Pass checks\n\n")
        for k, v in checks.items():
            f.write(f"- {k}: {'PASS' if v else 'FAIL'}\n")
        f.write(f"\n**VERDICT: {verdict}**\n\n")
        if all_pass:
            f.write("All criteria hold. Hard stop per protocol: do NOT wire into any live strategy. Flag to "
                    "James in #test-env. NOTE the underlying hypothesis-stage finding was itself non-monotonic "
                    "(an interior quintile, not the extreme one) with no pre-registered mechanism -- treat with "
                    "extra skepticism even if this backtest technically clears every bar.\n")
        else:
            f.write("At least one criterion fails. Close as done_fail at the backtest stage -- the "
                    "hypothesis-stage PASS (itself economically unusual: an interior, non-monotonic quintile) "
                    "does not translate into a usable overlay once walk-forward construction and costs apply.\n")

    rp = os.path.join(BASE, "r/factorStyleWFCVPlot.R")
    if os.path.exists(rp):
        r = subprocess.run(["Rscript", rp], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr[-800:], file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
