#!/usr/bin/env python3
"""
cot_asset_manager_positioning_WFCV.py  (pre-registered, 2026-10-31)
=====================================================================
Strategy-backtest stage for cot_asset_manager_positioning. The
pre-registered hypothesis test (cot_asset_manager_positioning_study.py)
found 2/13 cells PASS, the stronger and more robust one being H3:
CFTC TFF Asset Manager/Institutional net_ratio in the bottom DECILE
(least net-long, within a sample that is net long every single week,
2013-2026) -> elevated forward 21-trading-day SPX excess return
(NW t=+3.64, bonf_p=0.0036, both halves agree: t_H1=2.54/t_H2=4.25).
Robustness checks run at the hypothesis stage: excluding the largest
single-year cluster (2016, 42/71 event-weeks) STRENGTHENS the effect
(t=4.77, not weakens it - unlike several other repo findings that
collapsed under this check); the finding is also NOT a single-episode
artifact (10 distinct non-contiguous episodes spanning 2015-2022); and an
ad hoc late-period holdout (2019+, n=16, never touched by any threshold
choice since the decile cutoff is a fixed full-sample quantile) gives
t=+4.25, same sign, while the earlier period (pre-2019, n=55) gives
t=+2.54 - both periods agree in sign and both individually clear the
|t|>=2.0 bar. The weaker H5 cell (big-sell-week decile -> elevated fwd63
return, bonf_p=0.055, barely under 0.10) is NOT used for this backtest -
only the stronger, more robust H3 cell is tested here per the standing
instruction to pick ONE strategy to test.

Interpretation / mechanism: when Asset Managers (real-money, benchmark-
driven institutional allocators) are at their LEAST net-long (bottom
decile, though still net long in absolute terms - this subcategory never
goes net short in this sample), forward SPX returns over the next month
are higher than average. Plausible real-world reading: this is a "dry
powder" / "underweight unwind" signature - institutional real money has
more room to add exposure, consistent with the pre-registered contrarian/
crowding framing in H3 (the OPPOSITE of the simple continuation story).

No lookahead: the hypothesis-test stage used a FULL-SAMPLE quantile cutoff
(10th percentile of net_ratio across the whole 2013-2026 history) which is
look-ahead by construction for a backtest. This script instead computes a
WALK-FORWARD trailing-percentile rank of net_ratio (756 trading days ~ 3y
window, min_periods=400, consistent with this being a slow, structural
real-money flow rather than a tactical one - a longer window than
factor_style_rotation_WFCV's 504d or dollar_regime_fx_WFCV's 252d, matching
this thesis's own "slower-moving, benchmark-driven" framing), and flags the
bottom decile (<=10th percentile) of THAT trailing distribution, lagged 1
additional trading day. The weekly COT net_ratio series is forward-filled
onto the daily SPX calendar from its release_date (not as-of date), capped
at 10 stale trading days (same cap convention as dollar_regime_fx_WFCV.py).

BASELINE: SPY always long 1.0x (buy-and-hold).
PROPOSED: SPY long at 1.3x notional when in the walk-forward bottom-decile
          AM net_ratio regime, 1.0x otherwise (same tilt and same 2bp
          transaction-cost-per-flip convention as factor_style_rotation_WFCV.py,
          fixed before looking at backtest magnitudes).

PASS RULE (strategy-backtest stage, all must hold vs BASELINE):
  (a) PROPOSED Sharpe (daily, annualized) > BASELINE Sharpe
  (b) PROPOSED worst calendar-month return not worse than BASELINE's worst month
  (c) PROPOSED mean daily return > 0 in BOTH chronological halves
  (d) PROPOSED NW t-stat (5 lags, daily, non-overlapping so flat default is
      correct) >= 2.0
  (e) PROPOSED mean daily return > 0 in a held-out final-20%-of-sample window
If ALL hold: candidate -> READY_FOR_JAMES_REVIEW (hard stop, James decides).
Otherwise: done_fail at the backtest stage - the hypothesis-test PASS does
not translate into a usable overlay once walk-forward construction and
costs are applied (same outcome pattern seen repeatedly in this research
program: dollar_regime_fx, implied_correlation_dispersion,
cboe_putcall_ratio_extremes, halloween_sell_in_may, factor_style_rotation).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/cot_asset_manager_positioning_WFCV.py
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
TRAIL_WIN = 756        # ~3 trading years, slow real-money flow thesis
MIN_PERIODS = 400
DECILE_THRESH = 0.10   # fixed constant carried over from the hypothesis-test stage
TILT = 1.3
COST_PER_FLIP = 0.0002
MAX_STALE = 10         # trading days a forward-filled weekly net_ratio may be carried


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

    cot = pd.read_csv(f"{CACHE}/cot_sp500_asset_manager.csv", parse_dates=["release_date"])
    cot = cot[["release_date", "net_ratio"]].rename(columns={"release_date": "date"})
    cot = cot.sort_values("date").drop_duplicates("date")

    d = spx.merge(cot, on="date", how="left").sort_values("date").reset_index(drop=True)
    d["net_ratio_ffill"] = d["net_ratio"].ffill()
    has_real = d["net_ratio"].notna().values
    stale = np.zeros(len(d), dtype=int)
    cnt = 10 ** 6
    for i in range(len(d)):
        if has_real[i]:
            cnt = 0
        else:
            cnt += 1
        stale[i] = cnt
    d["stale_days"] = stale
    d = d[d["stale_days"] <= MAX_STALE].reset_index(drop=True)

    # walk-forward trailing percentile rank of net_ratio, NO lookahead
    nr = d["net_ratio_ffill"].values
    n = len(nr)
    pct = np.full(n, np.nan)
    for i in range(n):
        lo = max(0, i - TRAIL_WIN + 1)
        if i - lo + 1 < MIN_PERIODS:
            continue
        window = nr[lo:i + 1]
        pct[i] = (window < nr[i]).mean()
    d["nr_pctile"] = pct
    d["bottom_decile"] = (d["nr_pctile"] <= DECILE_THRESH).astype(float)
    d["bottom_decile_lag1"] = d["bottom_decile"].shift(1).values

    d = d.dropna(subset=["ret", "nr_pctile", "bottom_decile_lag1"]).reset_index(drop=True)
    d["exposure_base"] = 1.0
    d["exposure_prop"] = np.where(d["bottom_decile_lag1"] == 1, TILT, 1.0)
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
    print(f"[cot_asset_manager_WFCV] {len(d)} days, {d['date'].min().date()} -> {d['date'].max().date()}")
    print(f"  holdout starts {holdout_start.date()} (n={int(d['holdout'].sum())})")
    print(f"  bottom-decile AM net_ratio regime flagged on {int(d['bottom_decile_lag1'].sum())}/{len(d)} days "
          f"({d['bottom_decile_lag1'].mean():.1%}) [walk-forward trailing {TRAIL_WIN}d percentile]")

    ret_base, exp_base = run(d, "exposure_base")
    ret_prop, exp_prop = run(d, "exposure_prop")

    r_base = stats_for("BASELINE (SPY always long 1.0x)", ret_base, exp_base, d, holdout_start)
    r_prop = stats_for(f"PROPOSED ({TILT}x in walk-forward bottom-decile AM net_ratio regime)",
                        ret_prop, exp_prop, d, holdout_start)

    res = pd.DataFrame([r_base, r_prop])
    res.to_csv(os.path.join(OUT, "cot_asset_manager_positioning_WFCV_results.csv"), index=False)

    daily = d[["date", "nr_pctile", "bottom_decile_lag1", "half", "holdout"]].copy()
    daily["ret_baseline"] = ret_base.values
    daily["ret_proposed"] = ret_prop.values
    daily.to_csv(os.path.join(OUT, "cot_asset_manager_positioning_WFCV_daily.csv"), index=False)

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

    with open(os.path.join(OUT, "cot_asset_manager_positioning_WFCV_summary.md"), "w") as f:
        f.write("# cot_asset_manager_positioning: strategy-backtest stage (WFCV)\n\n")
        f.write(f"n={len(d)} days, {d['date'].min().date()} to {d['date'].max().date()}. Holdout = final 20%, "
                f"starting {holdout_start.date()} (n={int(d['holdout'].sum())}). Walk-forward trailing "
                f"{TRAIL_WIN}d (~3y) percentile rank of weekly CFTC TFF Asset Manager net_ratio "
                f"(forward-filled from release_date onto the daily SPX calendar, capped at {MAX_STALE} stale "
                f"trading days; min_periods={MIN_PERIODS}, lagged 1 extra day). Bottom-decile threshold "
                f"({DECILE_THRESH}) carried over unchanged from the hypothesis-test stage, not re-fit here.\n\n")
        f.write(f"BASELINE = SPY always long 1.0x (buy-and-hold). PROPOSED = {TILT}x exposure when in the "
                f"walk-forward bottom-decile AM net_ratio regime (institutional real money at its LEAST "
                f"net-long, most 'dry powder' state), 1.0x otherwise. {COST_PER_FLIP*1e4:.0f}bp cost per "
                "exposure flip.\n\n")
        f.write(res.to_markdown(index=False) + "\n\n")
        f.write("## Pass checks\n\n")
        for k, v in checks.items():
            f.write(f"- {k}: {'PASS' if v else 'FAIL'}\n")
        f.write(f"\n**VERDICT: {verdict}**\n\n")
        if all_pass:
            f.write("All criteria hold. Hard stop per protocol: do NOT wire into any live strategy. Flag to "
                    "James in #test-env and await his decision.\n")
        else:
            f.write("At least one criterion fails. Close as done_fail at the backtest stage - the "
                    "hypothesis-stage PASS does not translate into a usable overlay once walk-forward "
                    "construction and costs apply. Same outcome pattern as dollar_regime_fx, "
                    "implied_correlation_dispersion, cboe_putcall_ratio_extremes, "
                    "halloween_sell_in_may_seasonality, and factor_style_rotation. Do not wire into any live "
                    "strategy, do not re-propose this candidate.\n")

    rp = os.path.join(BASE, "r/cotAssetManagerWFCVPlot.R")
    if os.path.exists(rp):
        r = subprocess.run(["Rscript", rp], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr[-800:], file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
