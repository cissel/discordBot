#!/usr/bin/env python3
"""
semiconductor_leadership_WFCV.py  (pre-registered, Dec 3 2026)
======================================================================
Strategy-backtest stage for the semiconductor_leadership candidate (queue
id, status=backtest_strategy). The pre-registered hypothesis test
(semiconductor_leadership_study.py, 2026-12-02) found ONE surviving cell out
of 34: SOXX/SPY making a fresh walk-forward 252-trading-day relative-strength
LOW (semis lagging the broad market) predicts elevated forward-21d realized
SPX vol (NW t=+3.56, bonf_p=0.0128, both halves agree, n=36 events, survives
both the largest-single-year-cluster exclusion AND the vol-persistence
residualization check that killed oil_price_shock_regime/vvix_vol_of_vol_regime/
chicago_fed_nfci). That is a vol-REGIME signal, same character as the
already-live GEX-quintile and VIX9D/VIX3M-term gates used in the vol book's
short-variance strategy (vrp_regime_study.py, Track A PASS).

Per the prior run's explicit instruction (not a standalone SPY-tilt
strategy, given only n=36 events): this script tests the ONLY economically
coherent use of a "forward vol about to rise" signal for a SHORT-VARIANCE
book -- turn the gate OFF (stop selling vol) when a new-252d-low event just
fired, since elevated realized vol directly hurts short-variance P&L. This
mirrors the implied_correlation_dispersion_WFCV.py / dollar_regime_fx_WFCV.py
pattern exactly: an INCREMENTAL exclusion filter stacked on top of the
existing live GEX/term gate, not a new standalone strategy.

CRITICAL METHODOLOGY NOTE: new_252d_low in the hypothesis-test stage was
already a walk-forward construction (rolling 252d min computed only from
data up to and including day t, no lookahead on the EVENT definition
itself). This script additionally lags the event flag by 1 trading day
(same convention gex_q/inverted use in vrp_regime_study.py) so that the
gate decision made before day t's open only uses information known by the
close of day t-1.

BASELINE  (current live vol book gate, reproduced exactly from
          vrp_regime_study.py's gate_both): not-GEX-quintile-1 AND
          VIX9D<=VIX3M (not inverted). Both lagged 1 day exactly as in that
          script.
PROPOSED  BASELINE gate AND NOT new_252d_low_lag1 (exclude days immediately
          following a fresh SOXX/SPY 252d relative-strength low from the
          short-variance book, since that event predicts elevated forward
          realized vol which directly hurts a short-vol position).

Instrument: same synthetic 30-day variance swap as vrp_regime_study Track A
/ implied_correlation_dispersion_WFCV (frictionless mechanism-level P&L is
that script's established convention; this script charges the same
conservative 0.05 vol-point regime-switch cost per gate flip used in
implied_correlation_dispersion_WFCV.py, a stand-in for the real bid/ask on
rolling the SPY iron-condor position).

PASS RULE (strategy-backtest stage, all must hold vs BASELINE):
  (a) PROPOSED monthly Sharpe (non-overlapping, 3-offset avg) > BASELINE
  (b) PROPOSED worst calendar-month P&L (vol pts) not worse in magnitude
      than BASELINE's worst month
  (c) PROPOSED mean P&L > 0 in BOTH chronological halves
  (d) PROPOSED NW t-stat (21 lags) >= 2.0
  (e) PROPOSED mean P&L > 0 in a held-out final-20%-of-sample window (never
      touched by any threshold calibration -- there is none here, the 252d
      window and 1-day lag are fixed constants reused from the hypothesis
      study / vrp_regime_study's existing conventions, not fit to this data)
If ALL hold: candidate -> READY_FOR_JAMES_REVIEW (hard stop, James decides).
Otherwise: done_fail at the backtest stage -- the hypothesis-test PASS does
not translate into an improvement over what is already live.

Outputs:
  outputs/research/structural/semiconductor_leadership_WFCV_results.csv
  outputs/research/structural/semiconductor_leadership_WFCV_daily.csv
  outputs/research/structural/semiconductor_leadership_WFCV_summary.md
  outputs/research/structural/semiconductor_leadership_WFCV.png (R, navy theme)

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/semiconductor_leadership_WFCV.py
"""
import os
import sys
import subprocess

import numpy as np
import pandas as pd

BASE = os.path.expanduser("~/discordBot")
CACHE = os.path.join(BASE, "outputs/markets/cache")
OUT = os.path.join(BASE, "outputs/research/structural")
H = 21
COST_PER_FLIP = 0.05   # vol points, charged whenever the gate state changes


def nw_t(x, lags=H):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 10:
        return np.nan
    m = x.mean()
    u = x - m
    s = (u @ u) / n
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        s += 2 * w * (u[L:] @ u[:-L]) / n
    se = np.sqrt(max(s, 0) / n)
    return float(m / se) if se > 0 else np.nan


def load():
    spy = pd.read_csv(os.path.join(CACHE, "spy_gex_daily.csv"), parse_dates=["date"])
    spy = spy[["date", "price", "gex"]].dropna(subset=["price"]).sort_values("date").drop_duplicates("date")
    spy["ret"] = spy["price"].pct_change()

    vix = pd.read_csv(os.path.join(CACHE, "VIX.csv"), parse_dates=["date"]).rename(columns={"VIXCLS_val": "vix"})
    vt = pd.read_csv(os.path.join(CACHE, "vix_term_history.csv"), parse_dates=["date"])[["date", "vix9d", "vix3m"]]
    soxx = pd.read_csv(os.path.join(CACHE, "soxx_spy_leadership.csv"), parse_dates=["date"])[["date", "soxx_spy_ratio"]]

    d = spy.merge(vix, on="date", how="inner").merge(vt, on="date", how="inner").merge(soxx, on="date", how="inner")
    d = d.sort_values("date").reset_index(drop=True)

    # forward realized variance over t+1..t+21 (vol pts^2, annualised), no lookahead
    n = len(d)
    lr = np.log1p(d["ret"])
    rv_fwd_var = np.full(n, np.nan)
    for i in range(n):
        if i + 22 <= n - 1:
            w = lr.values[i + 1:i + 22]
            rv_fwd_var[i] = np.nanmean(w ** 2) * 252 * 1e4
    d["rv_fwd_var"] = rv_fwd_var

    # existing LIVE gate, reproduced exactly from vrp_regime_study.py
    gex = d.set_index("date")["gex"]
    gq = gex.rolling(252, min_periods=120).apply(lambda w: (w[:-1] < w[-1]).mean(), raw=True)
    d["gex_q"] = (np.floor((gq.values * 5).clip(0, 4.999)) + 1)
    d["gex_q"] = pd.Series(d["gex_q"]).shift(1).values
    inv = (d["vix9d"] > d["vix3m"]).astype(float)
    d["inverted"] = inv.shift(1).values
    d["gate_live"] = (d["gex_q"] != 1) & (d["inverted"] == 0)

    # NEW: walk-forward new-252d-low event in soxx_spy_ratio (semis making a
    # fresh relative-strength low vs SPY), same construction as the
    # hypothesis-test stage (rolling 252d min uses only data through day t,
    # no lookahead on the event definition itself) -- then additionally
    # lagged 1 day so the gate decision made before day t's open only uses
    # information known by the close of day t-1.
    roll_min252 = d["soxx_spy_ratio"].rolling(252, min_periods=252).min()
    new_low = (d["soxx_spy_ratio"] <= roll_min252)
    d["new_252d_low_lag1"] = new_low.shift(1).fillna(False).astype(bool)
    d["gate_proposed"] = d["gate_live"] & (~d["new_252d_low_lag1"])

    d = d.dropna(subset=["gex_q", "inverted", "soxx_spy_ratio", "rv_fwd_var", "vix"]).reset_index(drop=True)
    d["half"] = np.where(d["date"] < d["date"].iloc[len(d) // 2], "H1", "H2")
    holdout_start = d["date"].iloc[int(len(d) * 0.80)]
    d["holdout"] = d["date"] >= holdout_start
    return d, holdout_start


def pnl_for_gate(d, gatecol):
    K = d["vix"] ** 2
    pnl_var = K - d["rv_fwd_var"]
    pnl_vol = pnl_var / (2 * d["vix"])
    gate = d[gatecol].astype(bool)
    s = pnl_vol.where(gate, 0.0).copy()
    flips = gate.astype(int).diff().abs().fillna(0.0)
    s = s - flips * COST_PER_FLIP
    return s, gate


def stats_for(label, s, gate, d, holdout_start):
    act = s[gate]
    mo = [s.iloc[k::H] for k in range(3)]
    mo_sharpe = np.mean([m.mean() / m.std() * np.sqrt(12) for m in mo if m.std() > 0])
    cal = s.groupby(d["date"].dt.to_period("M")).mean()
    mo_worst = cal.min()
    h1 = act[d.loc[act.index, "half"] == "H1"].mean()
    h2 = act[d.loc[act.index, "half"] == "H2"].mean()
    hold = act[d.loc[act.index, "holdout"]].mean()
    n_hold = int(d.loc[act.index, "holdout"].sum())
    return {
        "label": label, "eligible_frac": round(float(gate.mean()), 3), "n_days": int(gate.sum()),
        "mean_volpts": round(float(act.mean()), 4), "hit_rate": round(float((act > 0).mean()), 3),
        "monthly_sharpe": round(float(mo_sharpe), 3), "worst_month_volpts": round(float(mo_worst), 2),
        "nw_t": round(nw_t(s.values), 2), "mean_H1": round(float(h1), 3), "mean_H2": round(float(h2), 3),
        "mean_holdout": round(float(hold), 3), "n_holdout": n_hold,
    }


def main():
    d, holdout_start = load()
    n_events = int(d["new_252d_low_lag1"].sum())
    print(f"[semiconductor_leadership_WFCV] {len(d)} days, {d['date'].min().date()} -> {d['date'].max().date()}")
    print(f"  holdout window starts {holdout_start.date()} (final 20% of sample, n={int(d['holdout'].sum())})")
    print(f"  new_252d_low_lag1 events: {n_events} / {len(d)} days ({n_events / len(d):.1%})")

    s_base, g_base = pnl_for_gate(d, "gate_live")
    s_prop, g_prop = pnl_for_gate(d, "gate_proposed")

    # unconditional reference (gate always on, for context only)
    d["_always"] = True
    s_unc, g_unc = pnl_for_gate(d, "_always")

    r_unc = stats_for("UNCONDITIONAL (every day, reference only)", s_unc, g_unc, d, holdout_start)
    r_base = stats_for("BASELINE (live gate: not-GEXq1 AND term-not-inverted)", s_base, g_base, d, holdout_start)
    r_prop = stats_for("PROPOSED (live gate AND NOT new-252d-SOXX/SPY-low, lag1)", s_prop, g_prop, d, holdout_start)

    res = pd.DataFrame([r_unc, r_base, r_prop])
    res.to_csv(os.path.join(OUT, "semiconductor_leadership_WFCV_results.csv"), index=False)

    daily = d[["date", "vix", "gate_live", "gate_proposed", "new_252d_low_lag1", "half", "holdout"]].copy()
    daily["pnl_baseline"] = s_base.values
    daily["pnl_proposed"] = s_prop.values
    daily["pnl_unconditional"] = s_unc.values
    daily.to_csv(os.path.join(OUT, "semiconductor_leadership_WFCV_daily.csv"), index=False)

    checks = {
        "a_sharpe_improves": r_prop["monthly_sharpe"] > r_base["monthly_sharpe"],
        "b_worst_month_not_worse": abs(r_prop["worst_month_volpts"]) <= abs(r_base["worst_month_volpts"]),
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

    with open(os.path.join(OUT, "semiconductor_leadership_WFCV_summary.md"), "w") as f:
        f.write("# semiconductor_leadership: strategy-backtest stage (WFCV)\n\n")
        f.write(f"n={len(d)} days, {d['date'].min().date()} to {d['date'].max().date()} "
                f"(limited by SOXX Alpaca sip history start 2016-01-04). Holdout = final 20% of sample, "
                f"starting {holdout_start.date()} (n={int(d['holdout'].sum())} days), never used to fit anything "
                f"(the 252d window and 1-day lag are fixed constants reused from the hypothesis-test stage and "
                f"vrp_regime_study.py's existing conventions, not tuned on this data).\n\n")
        f.write(f"The hypothesis-test stage (semiconductor_leadership_study.py, 2026-12-02) found SOXX/SPY hitting "
                f"a fresh walk-forward 252d relative-strength low predicts elevated forward-21d realized SPX vol "
                f"(NW t=+3.56, bonf_p=0.0128, n=36 events, survived the vol-persistence residualization check that "
                f"killed 3 prior similar findings). This script tests the only economically coherent use of that "
                f"signal for the live SHORT-VARIANCE book: turn the gate OFF for 1 day following a new-252d-low "
                f"event ({n_events} event-days / {n_events/len(d):.1%} of the sample), since elevated forward vol "
                f"directly hurts a short-vol position. BASELINE reproduces vrp_regime_study.py's gate_both (already "
                f"live in the vol book's GEX/term gate) exactly. PROPOSED adds this exclusion filter on top of it. "
                f"Both charge a conservative 0.05 vol-point cost per gate flip, as a stand-in for the real "
                f"iron-condor roll cost.\n\n")
        f.write(res.to_markdown(index=False) + "\n\n")
        f.write("## Pass checks (PROPOSED vs BASELINE)\n\n")
        for k, v in checks.items():
            f.write(f"- {k}: {'PASS' if v else 'FAIL'}\n")
        f.write(f"\n**VERDICT: {verdict}**\n\n")
        if all_pass:
            f.write("All criteria hold. This is a hard stop per protocol: do NOT wire into the vol book. "
                    "Flag loudly to James in #test-env and await his decision.\n")
        else:
            f.write("At least one criterion fails: excluding new-252d-SOXX/SPY-low event days does not reliably "
                    "improve on the vol book's existing GEX/term gate once realistic out-of-sample construction "
                    "and a held-out window are applied. This matches the established pattern in this program "
                    "(implied_correlation_dispersion, dollar_regime_fx): a real hypothesis-stage vol-regime "
                    "finding that does not translate into incremental value because the live GEX/term gate "
                    "already captures most of the same stress days, and/or the event is too rare (n={n_events}) "
                    "to move the aggregate statistics. Close this candidate as done_fail at the backtest stage.\n"
                    .format(n_events=n_events))

    rp = os.path.join(BASE, "r/semiconductorLeadershipWfcvPlot.R")
    if os.path.exists(rp):
        r = subprocess.run(["Rscript", rp], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr[-800:], file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
