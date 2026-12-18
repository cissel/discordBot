#!/usr/bin/env python3
"""
google_trends_fear_composite_WFCV.py  (pre-registered, Nov 17 2026)
====================================================================
Strategy-backtest stage for the google_trends_fear_composite_WFCV candidate
(queue id, status=backtest_strategy, priority=0). This is the required WFCV
follow-up on liquidity_sentiment_study.py's H3 hypothesis-test PASS, which
predates the queue system: a composite 21-day z-score of Google Trends
fear/crash/bankruptcy/recession search terms, top-vs-bottom quintile, vs
SPX forward 21d return. Direction (re-verified 2026-11-16 after a data-wipe
incident and full independent rebuild): top-quintile ("heavy fear search")
predicts LOWER forward-21d returns than bottom-quintile -- a CONTINUATION
signal (elevated fear search attention precedes further softness, Preis/
Moat/Stanley 2013 style), NOT the textbook "buy the panic" contrarian
story. NW t=-4.68, n=1180, bonf-survives (m=8), both halves agree, not
concentrated in any single crisis cluster, stronger (not weaker) after
residualizing out trailing-21d momentum. Strongest finding in the whole
structural-edge research program to date.

An informal, non-WFCV strategy-translation check already existed
(liquidity_sentiment_strategy.py, Strategy A: flat when a FULL-SAMPLE-
consistent *expanding-window* trailing-ranked fear_z21 quantile is in the
top quintile, else long, 1bp/side cost) and looked good (Sharpe 1.23 vs
B&H 0.74) but used only 1 cost scenario, no explicit half-split/holdout
pass-rule gate, and no navy equity curve. This script repeats that same
walk-forward construction (expanding-window percentile rank -- already
zero-lookahead, since rank(pct=True) over data up to and including day t-1
only uses information available before day t) under this repo's full WFCV
discipline: explicit half-split, final-20% holdout, worst-month-must-not-
worsen rule, and a realistic 0.25bp/side (not 1bp) transaction cost.

BASELINE: SPY always long 1.0x notional (buy-and-hold).
PROPOSED:  SPY long 1.0x notional UNLESS the trailing (expanding-window,
           min 250 obs) percentile rank of trends_fear_z21 as of the PRIOR
           close is >= 0.80 (top quintile), in which case flat (0.0x).
           Signal is computed once per day from data already lagged to the
           prior close (no same-day peeking), matching the informal
           check's convention and every other gate script in this repo.
Cost: 0.25bp (0.000025) charged on the notional exposure CHANGE each time
the gate flips (long->flat or flat->long) -- i.e. 1 "side" per flip, the
realistic cost James specified for this backtest stage (cheaper than the
halloween script's 2bp and the informal check's 1bp, reflecting a single
SPY ETF trade rather than a derivatives roll).

PASS RULE (strategy-backtest stage, all must hold vs BASELINE):
  (a) PROPOSED Sharpe (daily, annualized) > BASELINE Sharpe
  (b) PROPOSED worst calendar-month return not worse (in magnitude) than
      BASELINE's worst month
  (c) PROPOSED mean daily return > 0 in BOTH chronological halves
  (d) PROPOSED NW t-stat (5 lags) on daily returns >= 2.0
  (e) PROPOSED mean daily return > 0 in a held-out final-20%-of-sample
      window (never touched by any threshold calibration -- the 0.80
      percentile cutoff and the walk-forward expanding-rank construction
      are both fixed, unfit-to-backtest-data choices carried over
      unchanged from the hypothesis-test / informal-check stage)
If ALL hold: candidate -> READY_FOR_JAMES_REVIEW (hard stop, James decides,
do NOT wire into live autopilot/vol book regardless of outcome).
Otherwise: done_fail at the backtest stage.

Outputs:
  outputs/research/structural/google_trends_fear_composite_WFCV_results.csv
  outputs/research/structural/google_trends_fear_composite_WFCV_daily.csv
  outputs/research/structural/google_trends_fear_composite_WFCV_summary.md
  outputs/research/structural/google_trends_fear_composite_WFCV.png (R, navy theme)

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/google_trends_fear_composite_WFCV.py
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
FEAR_QUANTILE_THRESH = 0.80   # fixed constant, carried from hypothesis-test top-quintile cut
MIN_PERIODS = 250             # expanding-window warmup before any signal is used, same as informal check
COST_PER_FLIP = 0.000025      # 0.25bp, one side, per James's backtest-stage cost spec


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

    gt = pd.read_csv(f"{CACHE}/google_trends_daily.csv", parse_dates=["date"])
    gt = gt[["date", "trends_fear_z21"]].dropna().sort_values("date").drop_duplicates("date").reset_index(drop=True)
    # Walk-forward, zero-lookahead: expanding-window percentile rank of fear_z21
    # using only data available through each row's own date, then LAGGED one
    # trading day before being used to size tomorrow's exposure (matches the
    # repo's standing convention of lagging every gate input by 1 day).
    gt["q_trail"] = gt["trends_fear_z21"].expanding(min_periods=MIN_PERIODS).apply(
        lambda s: pd.Series(s).rank(pct=True).iloc[-1], raw=False
    )
    gt["q_trail_lag1"] = gt["q_trail"].shift(1)

    d = spx.merge(gt[["date", "trends_fear_z21", "q_trail_lag1"]], on="date", how="left")
    d = d.dropna(subset=["ret"]).reset_index(drop=True)

    d["high_fear_lag1"] = d["q_trail_lag1"] >= FEAR_QUANTILE_THRESH
    # Before the signal warms up (no google_trends row yet, or still inside the
    # expanding min_periods window), default to BASELINE exposure (1.0x, no
    # flattening) rather than guessing -- same convention as the informal check.
    d["high_fear_lag1"] = d["high_fear_lag1"].fillna(False)

    d["exposure_base"] = 1.0
    d["exposure_prop"] = np.where(d["high_fear_lag1"], 0.0, 1.0)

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
    n_flagged = int(d["high_fear_lag1"].sum())
    print(f"[google_trends_fear_composite_WFCV] {len(d)} days, {d['date'].min().date()} -> {d['date'].max().date()}")
    print(f"  holdout window starts {holdout_start.date()} (final 20%, n={int(d['holdout'].sum())})")
    print(f"  high-fear (trailing pct-rank >= {FEAR_QUANTILE_THRESH}) flagged on "
          f"{n_flagged}/{len(d)} days ({d['high_fear_lag1'].mean():.1%})")

    ret_base, exp_base = run(d, "exposure_base")
    ret_prop, exp_prop = run(d, "exposure_prop")

    r_base = stats_for("BASELINE (SPY always long, 1.0x)", ret_base, exp_base, d, holdout_start)
    r_prop = stats_for("PROPOSED (flat on walk-forward top-quintile fear_z21, else 1.0x)", ret_prop, exp_prop, d, holdout_start)

    res = pd.DataFrame([r_base, r_prop])
    res.to_csv(os.path.join(OUT, "google_trends_fear_composite_WFCV_results.csv"), index=False)

    daily = d[["date", "trends_fear_z21", "q_trail_lag1", "high_fear_lag1", "half", "holdout"]].copy()
    daily["ret_baseline"] = ret_base.values
    daily["ret_proposed"] = ret_prop.values
    daily.to_csv(os.path.join(OUT, "google_trends_fear_composite_WFCV_daily.csv"), index=False)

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

    with open(os.path.join(OUT, "google_trends_fear_composite_WFCV_summary.md"), "w") as f:
        f.write("# google_trends_fear_composite: strategy-backtest stage (WFCV)\n\n")
        f.write(f"n={len(d)} days, {d['date'].min().date()} to {d['date'].max().date()} (bounded by "
                f"google_trends_daily.csv's 2015-01-01 start plus a {MIN_PERIODS}-day expanding-window warmup "
                f"before any signal is used -- pre-warmup days default to BASELINE exposure). "
                f"Holdout = final 20% of sample, starting {holdout_start.date()} (n={int(d['holdout'].sum())} days), "
                "never used to fit anything: the 0.80 top-quintile threshold and the expanding-window rank "
                "construction are both fixed choices carried over unchanged from the hypothesis-test / informal-"
                "check stage, not tuned on this backtest's data.\n\n")
        f.write("Hypothesis-test stage (liquidity_sentiment_study.py H3, re-verified 2026-11-16 after fixing a "
                "data-wipe incident in fetchGoogleTrends.py): top-quintile Google-Trends fear-composite z-score "
                "(21d z-score of crash/recession/bankruptcy/distress search terms) predicts LOWER, not higher, "
                "forward-21d SPX returns -- a continuation/momentum-of-bad-news signal, not the textbook "
                "contrarian-panic-buying story. NW t=-4.68, n=1180, survives Bonferroni m=8, both halves agree, "
                "not concentrated in any single crisis year, stronger after residualizing out trailing-21d "
                "momentum. BASELINE = SPY always long 1.0x. PROPOSED = flat (0.0x) whenever the WALK-FORWARD "
                f"(expanding-window, zero-lookahead, lagged 1 day) percentile rank of trends_fear_z21 is >= "
                f"{FEAR_QUANTILE_THRESH} (top quintile), 1.0x otherwise. {COST_PER_FLIP*1e4:.2f}bp transaction "
                "cost per exposure flip.\n\n")
        f.write(res.to_markdown(index=False) + "\n\n")
        f.write(f"High-fear flag active on {n_flagged}/{len(d)} days ({d['high_fear_lag1'].mean():.1%} of sample, "
                "after warmup).\n\n")
        f.write("## Pass checks (PROPOSED vs BASELINE)\n\n")
        for k, v in checks.items():
            f.write(f"- {k}: {'PASS' if v else 'FAIL'}\n")
        f.write(f"\n**VERDICT: {verdict}**\n\n")
        if all_pass:
            f.write("All criteria hold. This is a hard stop per protocol: do NOT wire into the live autopilot or "
                    "vol book. Flag loudly to James in #test-env and await his decision. This would be the first "
                    "candidate in the whole structural-edge program to clear both the hypothesis-test stage AND "
                    "the strategy-backtest stage end to end.\n")
        else:
            f.write("At least one criterion fails: flattening SPY exposure on walk-forward top-quintile Google "
                    "Trends fear-search readings does not reliably improve on simple buy-and-hold once realistic "
                    "transaction costs, an explicit half-split, and a held-out window are applied, despite the "
                    "strong hypothesis-test-stage PASS. Close this candidate as done_fail at the backtest stage -- "
                    "same outcome pattern as every other hypothesis-stage PASS in this program so far "
                    "(implied_correlation_dispersion, dollar_regime_fx, cboe_putcall_ratio_extremes, "
                    "vix_futures_speculator_positioning, cot_asset_manager_positioning, halloween_sell_in_may, "
                    "factor_style_rotation): a real mean-difference effect in the data does not automatically "
                    "translate into a tradeable timing rule once realistic frictions and out-of-sample "
                    "discipline are applied.\n")

    rp = os.path.join(BASE, "r/googleTrendsFearWFCVPlot.R")
    if os.path.exists(rp):
        r = subprocess.run(["Rscript", rp], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr[-800:], file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
