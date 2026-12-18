#!/usr/bin/env python3
"""
halloween_sell_in_may_seasonality_WFCV.py  (pre-registered, Oct 30 2026)
===========================================================================
Strategy-backtest stage for the halloween_sell_in_may_seasonality candidate.
The pre-registered hypothesis test found the ORIGINAL Halloween/Sell-in-May
thesis (winter vs summer 6-month regime, H1/H2) a clean FAIL -- consistent
with the modern-era literature that the effect has weakened/vanished in US
markets specifically. BUT the controlled-for month-of-year arm (H3, included
specifically to check whether any single calendar month was driving things)
found June markedly different from every other month: forward-21d SPX
return excess NW t=+4.51, bonf_p=0.0001 (m=16), both chronological halves
agree (t=+2.68 / +3.75), and -- unlike every other mechanical PASS closed in
this repo so far -- the effect is NOT concentrated in one or two outlier
years: event-days split 19-22 per year across all 16 years 2011-2026,
excluding the single largest-share year (2011, only 7% of event-days)
barely moves the NW t (4.51 -> 4.11), and a late-period (last 20%) holdout
still clears the 2.0 bar (t=+2.32). This is the strongest-looking candidate
in the whole program by these metrics. No mechanistic story was pre-
registered for WHY June specifically (Russell index reconstitution in late
June is a plausible real-world candidate explanation, but this script does
not test that mechanism, only the exposure-timing question).

No lookahead: unlike every other backtest-stage candidate in this repo
(which all required a walk-forward trailing-percentile threshold), "is
today in June" needs ZERO fitting -- the calendar is public information with
no estimation step, so there is nothing to compute out-of-sample here. The
strategy question is purely: does tilting MORE SPY exposure into June,
keeping the rest of the year at baseline, actually improve risk-adjusted
returns once transaction costs are applied?

BASELINE: SPY always long at 1.0x notional (buy-and-hold).
PROPOSED: SPY long at 1.0x notional every month EXCEPT June, when exposure
is tilted up to 1.5x (a realistic, non-aggressive leverage tilt - not
optimized/fit to this data, a fixed round-number constant chosen before
looking at magnitudes). 2bp transaction cost charged on each exposure change
(ramp up at June 1, ramp down at July 1 -- 2 flips/year, trivially cheap).

PASS RULE (strategy-backtest stage, all must hold vs BASELINE):
  (a) PROPOSED Sharpe (daily, annualized) > BASELINE Sharpe
  (b) PROPOSED worst calendar-month return not worse than BASELINE's worst month
  (c) PROPOSED mean daily return > 0 in BOTH chronological halves
  (d) PROPOSED NW t-stat (5 lags) on daily returns >= 2.0
  (e) PROPOSED mean daily return > 0 in a held-out final-20%-of-sample window
If ALL hold: candidate -> READY_FOR_JAMES_REVIEW (hard stop, James decides).
Otherwise: done_fail at the backtest stage.

Outputs:
  outputs/research/structural/halloween_sell_in_may_seasonality_WFCV_results.csv
  outputs/research/structural/halloween_sell_in_may_seasonality_WFCV_daily.csv
  outputs/research/structural/halloween_sell_in_may_seasonality_WFCV_summary.md
  outputs/research/structural/halloween_sell_in_may_seasonality_WFCV.png (R, navy theme)

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/halloween_sell_in_may_seasonality_WFCV.py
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
JUNE_TILT = 1.5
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
    spx = spx.dropna(subset=["ret"]).reset_index(drop=True)
    spx["is_june"] = spx["date"].dt.month == 6
    spx["exposure_base"] = 1.0
    spx["exposure_prop"] = np.where(spx["is_june"], JUNE_TILT, 1.0)
    spx["half"] = np.where(spx["date"] < spx["date"].iloc[len(spx) // 2], "H1", "H2")
    holdout_start = spx["date"].iloc[int(len(spx) * 0.80)]
    spx["holdout"] = spx["date"] >= holdout_start
    return spx, holdout_start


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
    print(f"[halloween_WFCV] {len(d)} days, {d['date'].min().date()} -> {d['date'].max().date()}")
    print(f"  holdout window starts {holdout_start.date()} (final 20%, n={int(d['holdout'].sum())})")
    print(f"  June tilt: {JUNE_TILT}x exposure during June, 1.0x all other months "
          f"({int(d['is_june'].sum())}/{len(d)} days = {d['is_june'].mean():.1%} of sample)")

    ret_base, exp_base = run(d, "exposure_base")
    ret_prop, exp_prop = run(d, "exposure_prop")

    r_base = stats_for("BASELINE (SPY always long, 1.0x)", ret_base, exp_base, d, holdout_start)
    r_prop = stats_for(f"PROPOSED ({JUNE_TILT}x exposure in June, 1.0x otherwise)", ret_prop, exp_prop, d, holdout_start)

    res = pd.DataFrame([r_base, r_prop])
    res.to_csv(os.path.join(OUT, "halloween_sell_in_may_seasonality_WFCV_results.csv"), index=False)

    daily = d[["date", "is_june", "half", "holdout"]].copy()
    daily["ret_baseline"] = ret_base.values
    daily["ret_proposed"] = ret_prop.values
    daily.to_csv(os.path.join(OUT, "halloween_sell_in_may_seasonality_WFCV_daily.csv"), index=False)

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

    with open(os.path.join(OUT, "halloween_sell_in_may_seasonality_WFCV_summary.md"), "w") as f:
        f.write("# halloween_sell_in_may_seasonality: strategy-backtest stage (WFCV)\n\n")
        f.write(f"n={len(d)} days, {d['date'].min().date()} to {d['date'].max().date()}. "
                f"Holdout = final 20% of sample, starting {holdout_start.date()} "
                f"(n={int(d['holdout'].sum())} days). No walk-forward fitting needed -- "
                "calendar month is zero-lookahead public information, unlike every other "
                "backtest-stage candidate in this repo.\n\n")
        f.write("ORIGINAL Halloween/Sell-in-May thesis (winter vs summer 6-month regime) was a clean FAIL at "
                "the hypothesis-test stage. This backtest instead tests the one cell that DID pass: a specific "
                f"June calendar-month effect (NW t=+4.51, bonf_p=0.0001, m=16, both halves agree, survives "
                "exclusion/holdout robustness checks, NOT concentrated in any single year). "
                f"BASELINE = SPY always long 1.0x. PROPOSED = {JUNE_TILT}x exposure during June only, 1.0x "
                f"the rest of the year. {COST_PER_FLIP*1e4:.0f}bp transaction cost per exposure change "
                "(2 flips/year).\n\n")
        f.write(res.to_markdown(index=False) + "\n\n")
        f.write("## Pass checks (PROPOSED vs BASELINE)\n\n")
        for k, v in checks.items():
            f.write(f"- {k}: {'PASS' if v else 'FAIL'}\n")
        f.write(f"\n**VERDICT: {verdict}**\n\n")
        if all_pass:
            f.write("All criteria hold. This is a hard stop per protocol: do NOT wire into any live strategy. "
                    "Flag loudly to James in #test-env and await his decision. NOTE: no mechanistic explanation "
                    "was tested for WHY June specifically -- Russell index reconstitution (late June) is a "
                    "plausible real-world candidate but untested here; treat this as a real empirical pattern "
                    "with an unconfirmed mechanism, not a mechanism-first-then-confirmed finding like GEX/VIX-"
                    "term.\n")
        else:
            f.write("At least one criterion fails: tilting extra SPY exposure into June does not reliably "
                    "improve on simple buy-and-hold once realistic transaction costs and a held-out window are "
                    "applied, despite the hypothesis-test stage PASS. Close this candidate as done_fail at the "
                    "backtest stage.\n")

    rp = os.path.join(BASE, "r/halloweenWFCVPlot.R")
    if os.path.exists(rp):
        r = subprocess.run(["Rscript", rp], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr[-800:], file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
