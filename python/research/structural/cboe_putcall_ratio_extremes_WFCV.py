#!/usr/bin/env python3
"""
cboe_putcall_ratio_extremes_WFCV.py  (pre-registered, Oct 30 2026)
====================================================================
Strategy-backtest stage for the cboe_putcall_ratio_extremes candidate
(queue id, status=backtest_strategy). The pre-registered hypothesis test
(cboe_putcall_ratio_extremes_study.py) found ONE credible surviving cell out
of 24: lowest Equity-only put/call-ratio quintile (most call-heavy/
complacent single-stock option flow) -> LOWER forward-5d SPX excess return
(NW t=-2.88, bonf_p=0.096 -- just under the 0.10 cutoff, both halves agree,
mean excess -0.26%/5d, robust to excl-biggest-year and late-period holdout).
This is a DIRECTION signal (unlike the dollar_regime_fx / implied_correlation
precedents, which were both vol-REGIME signals used to gate the vol book's
short-variance sale) -- so the natural strategy test here is a SPY
directional EXPOSURE-TIMING overlay, not a vol-selling gate.

DATA LIMITATION (carried over from the hypothesis-test stage, repeated here
because it matters MORE at the backtest stage): Cboe's free CDN archive
stops 2019-10-04. There is no free continuation. This backtest therefore
necessarily covers 2011-05 to 2019-10 ONLY -- it CANNOT include 2020-2026
(COVID crash/recovery, 2022 bear market, 2025-26). Even a full PASS here
would describe a pre-2020 regime only; using it live would require a paid
Cboe DataShop subscription or alternate vendor for 2020+ data (flagged
already in the hypothesis-stage summary, repeated here since this is the
stage where that gap would actually block live use).

No lookahead: unlike the hypothesis-test stage (which used a full-sample
quintile cut, correct for a hypothesis test but NOT valid for a backtest),
this script computes the equity put/call ratio quintile WALK-FORWARD: a
trailing 756-trading-day (~3y) rolling percentile rank, min_periods=500,
lagged 1 extra day before use -- same convention as
implied_correlation_dispersion_WFCV.py's trailing-756d COR3M percentile.

BASELINE: SPY always long (buy-and-hold daily return) -- the relevant
reference here since this is a directional-exposure question, not a
vol-selling gate question; 2011-2019 was a strong secular bull market so
this is a demanding baseline to beat.
PROPOSED: BASELINE but flat (0% exposure, no return no risk) on any day
where the trailing walk-forward equity put/call-ratio percentile (lag1) is
in its bottom quintile (<=20th percentile) -- exits exposure for the
complacency state found to predict lower forward returns. A conservative
2bp (0.0002) transaction-cost charge is applied on every exposure flip
(entering or exiting the SPY position), far cheaper than the vol book's
options-roll cost since this is a plain equity position.

PASS RULE (strategy-backtest stage, all must hold vs BASELINE):
  (a) PROPOSED Sharpe (daily, annualized) > BASELINE Sharpe
  (b) PROPOSED worst calendar-month return not worse than BASELINE's worst month
  (c) PROPOSED mean daily return > 0 in BOTH chronological halves
  (d) PROPOSED NW t-stat (5 lags) on daily returns >= 2.0
  (e) PROPOSED mean daily return > 0 in a held-out final-20%-of-sample window
If ALL hold: candidate -> READY_FOR_JAMES_REVIEW (hard stop, James decides).
Otherwise: done_fail at the backtest stage.

Outputs:
  outputs/research/structural/cboe_putcall_ratio_extremes_WFCV_results.csv
  outputs/research/structural/cboe_putcall_ratio_extremes_WFCV_daily.csv
  outputs/research/structural/cboe_putcall_ratio_extremes_WFCV_summary.md

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/cboe_putcall_ratio_extremes_WFCV.py
"""
import os
import numpy as np
import pandas as pd

BASE = os.path.expanduser("~/discordBot")
CACHE = os.path.join(BASE, "outputs/markets/cache")
OUT = os.path.join(BASE, "outputs/research/structural")
NW_LAGS = 5
TRAIL_WIN = 756
MIN_PERIODS = 500
Q_THRESH = 0.20        # bottom quintile, fixed constant from the hypothesis-test stage
COST_PER_FLIP = 0.0002  # 2bp, plain equity position (not options)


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

    pcr = pd.read_csv(f"{CACHE}/cboe_putcall_ratio.csv", parse_dates=["date"])
    pcr = pcr[["date", "equity_pc"]].sort_values("date").drop_duplicates("date").reset_index(drop=True)

    d = spx.merge(pcr, on="date", how="inner").dropna(subset=["equity_pc", "ret"]).reset_index(drop=True)

    # walk-forward trailing percentile rank of equity_pc (no lookahead: at
    # row i, only uses equity_pc[i-TRAIL_WIN+1 .. i], rank of the CURRENT
    # value within that trailing window), then lag 1 extra day before use.
    ep = d["equity_pc"].values
    n = len(ep)
    pct = np.full(n, np.nan)
    for i in range(n):
        lo = max(0, i - TRAIL_WIN + 1)
        if i - lo + 1 < MIN_PERIODS:
            continue
        window = ep[lo:i + 1]
        pct[i] = (window < ep[i]).mean()
    d["equity_pc_pctile"] = pct
    d["complacent_lowq"] = (d["equity_pc_pctile"] <= Q_THRESH).astype(float)
    d["complacent_lowq_lag1"] = d["complacent_lowq"].shift(1).values

    d = d.dropna(subset=["equity_pc_pctile", "complacent_lowq_lag1"]).reset_index(drop=True)
    d["half"] = np.where(d["date"] < d["date"].iloc[len(d) // 2], "H1", "H2")
    holdout_start = d["date"].iloc[int(len(d) * 0.80)]
    d["holdout"] = d["date"] >= holdout_start
    return d, holdout_start


def run(d, exposure_col):
    exposure = d[exposure_col].astype(float)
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
        "label": label, "exposure_frac": round(float(exposure.mean()), 3),
        "mean_daily_ret": round(float(ret.mean()), 6), "ann_sharpe": round(float(ann_sharpe), 3),
        "worst_month_ret": round(float(worst_month), 4), "nw_t": round(nw_t(ret.values), 2),
        "mean_H1": round(float(h1), 6), "mean_H2": round(float(h2), 6),
        "mean_holdout": round(float(hold), 6), "n_holdout": n_hold,
        "total_ret": round(float((1 + ret).prod() - 1), 4),
    }


def main():
    d, holdout_start = load()
    print(f"[cboe_putcall_WFCV] {len(d)} days, {d['date'].min().date()} -> {d['date'].max().date()}")
    print("NOTE: data ends 2019-10-04 (free Cboe CDN coverage limit) -- 2020-2026 NOT included.")
    print(f"  holdout window starts {holdout_start.date()} (final 20% of sample, n={int(d['holdout'].sum())})")
    print(f"  complacent-lowq flagged on {int(d['complacent_lowq_lag1'].sum())}/{len(d)} days "
          f"({d['complacent_lowq_lag1'].mean():.1%}) [walk-forward trailing {TRAIL_WIN}d percentile]")

    d["_always_long"] = 1.0
    d["_proposed"] = 1.0 - d["complacent_lowq_lag1"]  # flat on flagged days, long otherwise

    ret_base, exp_base = run(d, "_always_long")
    ret_prop, exp_prop = run(d, "_proposed")

    r_base = stats_for("BASELINE (SPY always long)", ret_base, exp_base, d, holdout_start)
    r_prop = stats_for("PROPOSED (flat on walk-forward lowest equity-PC quintile)", ret_prop, exp_prop, d, holdout_start)

    res = pd.DataFrame([r_base, r_prop])
    res.to_csv(os.path.join(OUT, "cboe_putcall_ratio_extremes_WFCV_results.csv"), index=False)

    daily = d[["date", "equity_pc_pctile", "complacent_lowq_lag1", "half", "holdout"]].copy()
    daily["ret_baseline"] = ret_base.values
    daily["ret_proposed"] = ret_prop.values
    daily.to_csv(os.path.join(OUT, "cboe_putcall_ratio_extremes_WFCV_daily.csv"), index=False)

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

    with open(os.path.join(OUT, "cboe_putcall_ratio_extremes_WFCV_summary.md"), "w") as f:
        f.write("# cboe_putcall_ratio_extremes: strategy-backtest stage (WFCV)\n\n")
        f.write(f"n={len(d)} days, {d['date'].min().date()} to {d['date'].max().date()}. "
                "**DATA LIMITATION: free Cboe coverage ends 2019-10-04 -- this backtest cannot include "
                "2020-2026 (COVID, 2022 bear market, 2025-26); a paid Cboe DataShop subscription or "
                "alternate vendor would be required before any live use.** "
                f"Holdout = final 20% of sample, starting {holdout_start.date()} "
                f"(n={int(d['holdout'].sum())} days). Equity put/call-ratio quintile computed WALK-FORWARD "
                f"(trailing {TRAIL_WIN}d percentile, min_periods={MIN_PERIODS}, lagged 1 day) -- no lookahead, "
                "unlike the hypothesis-test stage's full-sample quantile cut.\n\n")
        f.write("BASELINE = SPY always long (buy-and-hold). PROPOSED = BASELINE but flat (0% exposure) whenever "
                "the trailing walk-forward equity put/call-ratio percentile is in its bottom quintile (most "
                "call-heavy/complacent single-stock option flow, the state found at the hypothesis stage to "
                f"predict lower forward 5d SPX returns). {COST_PER_FLIP*1e4:.0f}bp transaction cost charged per "
                "exposure flip (plain equity position, not options).\n\n")
        f.write(res.to_markdown(index=False) + "\n\n")
        f.write("## Pass checks (PROPOSED vs BASELINE)\n\n")
        for k, v in checks.items():
            f.write(f"- {k}: {'PASS' if v else 'FAIL'}\n")
        f.write(f"\n**VERDICT: {verdict}**\n\n")
        if all_pass:
            f.write("All criteria hold. This is a hard stop per protocol: do NOT wire into any live strategy. "
                    "Flag loudly to James in #test-env and await his decision. NOTE even here the data gap "
                    "means this describes a 2011-2019 regime only.\n")
        else:
            f.write("At least one criterion fails: timing SPY exposure off during the walk-forward lowest "
                    "equity put/call-ratio quintile does not reliably improve on simple buy-and-hold once "
                    "realistic walk-forward construction, transaction costs, and a held-out window are applied. "
                    "Close this candidate as done_fail at the backtest stage -- the hypothesis-stage PASS "
                    "(itself only marginal, bonf_p=0.096) does not translate into a usable timing strategy, "
                    "and the 2019 data cutoff means it couldn't be used live even if it had.\n")


if __name__ == "__main__":
    main()
