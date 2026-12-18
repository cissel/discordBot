#!/usr/bin/env python3
"""
amihud_illiquidity_premium_WFCV.py  (pre-registered, 2026-12-16)
===================================================================
Strategy-backtest stage for the amihud_illiquidity_premium candidate (queue
id, status=backtest_strategy). The pre-registered hypothesis test
(amihud_illiquidity_premium_study.py) found ONE credible surviving cell out
of 24: highest-quintile Amihud ILLIQ (|SPX return| / SPY dollar volume, 21d
smoothed, trailing-756d z-score) -> HIGHER forward-63d SPX return excess
(NW t=+2.97, bonf_p=0.072, both halves agree: t_H1=+2.55, t_H2=+1.42). Unlike
every other mechanically-PASSing cell downgraded so far in this program, the
robustness check (confound vs SPX's own trailing realized vol, corr=+0.72)
did NOT collapse the finding under exclusion/era-split checks (t stayed
+1.67 to +2.36 across every cut) -- the most robust mechanical PASS
encountered in the program. This is a RETURN-PREMIUM thesis (Amihud's
classic "illiquidity is priced, investors demand compensation" claim), so
the natural strategy test is a SPY exposure-TILT-UP overlay (more exposure
during the high-illiquidity/expected-higher-return state), not a vol-selling
gate like the GEX/VIX-term precedents, and not an exposure-timing-OFF
overlay like cboe_putcall_ratio_extremes (that was a complacency-exit
thesis, opposite direction).

No lookahead: unlike the hypothesis-test stage (which used a full-sample
quintile cut via pd.qcut, correct for hypothesis testing but NOT valid for a
backtest), this script computes the illiq_z756 quintile WALK-FORWARD: a
trailing 756-trading-day (~3y) rolling percentile rank of illiq_z756 itself
(min_periods=500), lagged 1 extra day before use -- same convention as
cboe_putcall_ratio_extremes_WFCV.py / implied_correlation_dispersion_WFCV.py.
Note illiq_z756 is itself already trailing-only + shift(1) in the hypothesis
script (no lookahead in the z-score construction), but the QUINTILE CUTOFF
used there was a full-sample pd.qcut -- that part is what gets replaced with
a genuine walk-forward percentile rank here.

BASELINE: SPY always long 1.0x notional (buy-and-hold).
PROPOSED: BASELINE but tilted to 1.5x notional on any day where the
trailing walk-forward illiq_z756 percentile (lag1) is in its top quintile
(>=80th percentile) -- the state found to predict higher forward 63d
return. 1.5x is the same fixed, non-optimized round-number tilt constant
used in halloween_sell_in_may_seasonality_WFCV.py (not fit to this data).
2bp (0.0002) transaction cost charged on every exposure change, matching
every other plain-equity-position WFCV backtest in this program (vol-book
options-roll studies use a different, higher cost basis not applicable
here).

PASS RULE (strategy-backtest stage, all must hold vs BASELINE):
  (a) PROPOSED Sharpe (daily, annualized) > BASELINE Sharpe
  (b) PROPOSED worst calendar-month return not worse than BASELINE's worst month
  (c) PROPOSED mean daily return > 0 in BOTH chronological halves
  (d) PROPOSED NW t-stat (5 lags) on daily returns >= 2.0
  (e) PROPOSED mean daily return > 0 in a held-out final-20%-of-sample window
If ALL hold: candidate -> READY_FOR_JAMES_REVIEW (hard stop, James decides).
Otherwise: done_fail at the backtest stage.

Outputs:
  outputs/research/structural/amihud_illiquidity_premium_WFCV_results.csv
  outputs/research/structural/amihud_illiquidity_premium_WFCV_daily.csv
  outputs/research/structural/amihud_illiquidity_premium_WFCV_summary.md
  outputs/research/structural/amihud_illiquidity_premium_WFCV.png (R, navy theme)

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/amihud_illiquidity_premium_WFCV.py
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
TRAIL_WIN = 756
MIN_PERIODS = 500
Q_THRESH = 0.80          # top quintile, fixed constant from the hypothesis-test stage
TILT = 1.5               # same fixed, non-optimized constant as halloween_sell_in_may_seasonality_WFCV.py
COST_PER_FLIP = 0.0002   # 2bp, plain equity position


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

    vol = pd.read_csv(f"{CACHE}/spy_volume_bars.csv", parse_dates=["date"])
    vol = vol.sort_values("date").drop_duplicates("date").reset_index(drop=True)

    d = spx.merge(vol[["date", "SPY_dollar_volume"]], on="date", how="inner")
    d = d.dropna(subset=["ret", "SPY_dollar_volume"])
    d = d[d["SPY_dollar_volume"] > 0].reset_index(drop=True)

    # Exact same construction as the hypothesis-test stage (amihud_illiquidity_premium_study.py)
    d["illiq_raw"] = d["ret"].abs() / d["SPY_dollar_volume"] * 1e9
    d["illiq_21d"] = d["illiq_raw"].rolling(21, min_periods=15).mean()
    roll_mean = d["illiq_21d"].rolling(756, min_periods=250).mean()
    roll_std = d["illiq_21d"].rolling(756, min_periods=250).std()
    d["illiq_z756"] = ((d["illiq_21d"] - roll_mean) / roll_std).shift(1)
    d = d.dropna(subset=["illiq_z756", "ret"]).reset_index(drop=True)

    # WALK-FORWARD trailing percentile rank of illiq_z756 (no lookahead: at
    # row i, only uses illiq_z756[i-TRAIL_WIN+1 .. i], rank of the CURRENT
    # value within that trailing window), then lag 1 extra day before use --
    # this is the part the hypothesis-test stage's full-sample pd.qcut
    # cannot do validly for a backtest.
    iz = d["illiq_z756"].values
    n = len(iz)
    pct = np.full(n, np.nan)
    for i in range(n):
        lo = max(0, i - TRAIL_WIN + 1)
        if i - lo + 1 < MIN_PERIODS:
            continue
        window = iz[lo:i + 1]
        pct[i] = (window < iz[i]).mean()
    d["illiq_pctile"] = pct
    d["high_illiq"] = (d["illiq_pctile"] >= Q_THRESH).astype(float)
    d["high_illiq_lag1"] = d["high_illiq"].shift(1).values

    d = d.dropna(subset=["illiq_pctile", "high_illiq_lag1"]).reset_index(drop=True)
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
        "label": label, "mean_exposure": round(float(exposure.mean()), 3),
        "mean_daily_ret": round(float(ret.mean()), 6), "ann_sharpe": round(float(ann_sharpe), 3),
        "worst_month_ret": round(float(worst_month), 4), "nw_t": round(nw_t(ret.values), 2),
        "mean_H1": round(float(h1), 6), "mean_H2": round(float(h2), 6),
        "mean_holdout": round(float(hold), 6), "n_holdout": n_hold,
        "total_ret": round(float((1 + ret).prod() - 1), 4),
    }


def main():
    d, holdout_start = load()
    print(f"[amihud_WFCV] {len(d)} days, {d['date'].min().date()} -> {d['date'].max().date()}")
    print(f"  holdout window starts {holdout_start.date()} (final 20% of sample, n={int(d['holdout'].sum())})")
    print(f"  high-illiq (top quintile) flagged on {int(d['high_illiq_lag1'].sum())}/{len(d)} days "
          f"({d['high_illiq_lag1'].mean():.1%}) [walk-forward trailing {TRAIL_WIN}d percentile of illiq_z756]")

    d["_always_long"] = 1.0
    d["_proposed"] = np.where(d["high_illiq_lag1"] == 1.0, TILT, 1.0)

    ret_base, exp_base = run(d, "_always_long")
    ret_prop, exp_prop = run(d, "_proposed")

    r_base = stats_for("BASELINE (SPY always long, 1.0x)", ret_base, exp_base, d, holdout_start)
    r_prop = stats_for(f"PROPOSED ({TILT}x exposure on walk-forward top-quintile ILLIQ days, 1.0x otherwise)",
                        ret_prop, exp_prop, d, holdout_start)

    res = pd.DataFrame([r_base, r_prop])
    res.to_csv(os.path.join(OUT, "amihud_illiquidity_premium_WFCV_results.csv"), index=False)

    daily = d[["date", "illiq_pctile", "high_illiq_lag1", "half", "holdout"]].copy()
    daily["ret_baseline"] = ret_base.values
    daily["ret_proposed"] = ret_prop.values
    daily.to_csv(os.path.join(OUT, "amihud_illiquidity_premium_WFCV_daily.csv"), index=False)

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

    with open(os.path.join(OUT, "amihud_illiquidity_premium_WFCV_summary.md"), "w") as f:
        f.write("# amihud_illiquidity_premium: strategy-backtest stage (WFCV)\n\n")
        f.write(f"n={len(d)} days, {d['date'].min().date()} to {d['date'].max().date()} "
                "(bounded by SPY Alpaca sip volume history start 2016-01-04, same as the hypothesis-test stage). "
                f"Holdout = final 20% of sample, starting {holdout_start.date()} "
                f"(n={int(d['holdout'].sum())} days). Illiquidity quintile computed WALK-FORWARD "
                f"(trailing {TRAIL_WIN}d percentile rank of illiq_z756, min_periods={MIN_PERIODS}, lagged 1 day) "
                "-- no lookahead, unlike the hypothesis-test stage's full-sample pd.qcut.\n\n")
        f.write("Hypothesis-test stage found one credible surviving cell (highest-quintile Amihud ILLIQ -> higher "
                "forward-63d SPX return, NW t=+2.97, bonf_p=0.072, both halves agree, and -- unusually for this "
                "program -- the robustness check did NOT collapse it: corr with trailing realized vol=+0.72 is a "
                "real confound concern but exclusion/era-split checks all stayed t=+1.67 to +2.36, never near "
                "zero). This is a RETURN-premium thesis, so the strategy test here is an exposure-TILT-UP overlay "
                "(unlike the vol-selling gates or exposure-timing-OFF overlays tested for other candidates). "
                f"BASELINE = SPY always long 1.0x. PROPOSED = {TILT}x exposure on walk-forward top-quintile "
                f"illiquidity days, 1.0x the rest of the time. {COST_PER_FLIP*1e4:.0f}bp transaction cost charged "
                "per exposure flip (plain equity position).\n\n")
        f.write(res.to_markdown(index=False) + "\n\n")
        f.write("## Pass checks (PROPOSED vs BASELINE)\n\n")
        for k, v in checks.items():
            f.write(f"- {k}: {'PASS' if v else 'FAIL'}\n")
        f.write(f"\n**VERDICT: {verdict}**\n\n")
        if all_pass:
            f.write("All criteria hold. This is a hard stop per protocol: do NOT wire into any live strategy or "
                    "autopilot. Flag loudly to James in #test-env and await his decision. NOTE: the mechanism is "
                    "still only weakly understood for a single-name time-series ILLIQ on the world's most liquid "
                    "ETF (the hypothesis-stage robustness check flagged a real +0.72 correlation with SPX's own "
                    "trailing realized vol that the data could not fully rule out as the true driver, even though "
                    "it survived every exclusion/era-split cut tried) -- treat as an empirical pattern with an "
                    "unconfirmed/ambiguous mechanism, not a mechanism-first-then-confirmed finding like GEX/VIX-"
                    "term.\n")
        else:
            failed = [k for k, v in checks.items() if not v]
            f.write(f"At least one criterion fails ({', '.join(failed)}): tilting extra SPY exposure into "
                    "walk-forward top-quintile Amihud illiquidity days does not reliably improve on simple "
                    "buy-and-hold once realistic walk-forward construction and transaction costs are applied, "
                    "despite the hypothesis-test stage PASS surviving every robustness check. Close this "
                    "candidate as done_fail at the backtest stage.\n")

    rp = os.path.join(BASE, "r/amihudIlliquidityWFCVPlot.R")
    if os.path.exists(rp):
        r = subprocess.run(["Rscript", rp], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr[-800:], file=sys.stderr)
        else:
            print(f"  navy-theme plot -> {OUT}/amihud_illiquidity_premium_WFCV.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
