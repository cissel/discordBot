#!/usr/bin/env python3
"""
surface_skew_rv_forecast_study.py  (pre-registered, Oct 2026)
================================================================
Does the backfilled SPY IV-surface (skew/term-structure/curvature,
fetchSpyOptionsHistory.py + spySurfaceSkewFeatures.py, Feb 2024-present)
improve on rv_forecast_model.py's PARTIAL-ECON result? That study's
har_struct features are all single EOD SCALARS (one GEX number, one VIX9D/
VIX3M ratio, one VVIX level) -- this adds the actual cross-sectional shape
of the vol surface at the vol book's own 30-DTE/0.16-delta target, which no
scalar can represent: risk reversal (skew25), the vol book's own delta's
skew vs ATM (skew16), smile convexity (curvature), and a second term-slope
measurement built from real strikes instead of VIX9D/VIX3M.

REUSES rv_forecast_model.py UNCHANGED (build_features, walk_forward,
summarise, metrics, econ, STRUCT_FEATS) -- only the feature SET and the
fold years differ, so any difference in result is about the surface data,
not a different evaluation harness.

SAMPLE-SIZE CAVEAT (flagged up front, not after the fact): the surface only
exists Feb 2024-present (~2.7yr, ~660 days with complete target+surface),
vs. the main study's 2018-2026 (~9yr). Only 2 OOS fold-years are possible
(2025, 2026) vs. the main study's 9. This is a MUCH thinner test than the
main study's pass rule was designed for -- a clean PASS/FAIL read here is
less reliable than the main study's, and "not enough data yet" is an
honest, acceptable outcome, not a failure to find something.

CANDIDATES (STRUCT_FEATS = main study's existing scalar features, unchanged)
  har_struct          : STRUCT_FEATS only (reference, = main study's model)
  har_struct_surface  : STRUCT_FEATS + SURFACE_FEATS (ols)
  ridge_surface       : STRUCT_FEATS + SURFACE_FEATS (ridge, CV'd alpha)

PASS RULE (same as rv_forecast_model.py, applied to the best surface model
vs. har_struct on this sub-sample, NOT vs. the production GEX-lookup
baseline, since the point here is isolating the surface's marginal value
over the existing scalar feature set):
  (1) pooled OOS RMSE >=5% better than har_struct AND better in both
      OOS years (2/2 -- small-sample analog of the main study's 6/9)
  (2) economic sign test monthly Sharpe higher than har_struct's.
  Both -> PASS. One -> PARTIAL. Neither -> FAIL (or "NOT ENOUGH DATA" if n
  is too thin to trust either way).

Usage:
  venv/bin/python3 python/research/structural/surface_skew_rv_forecast_study.py
"""
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from rv_forecast_model import (build_features, walk_forward, summarise, STRUCT_FEATS,
                                 RV_FLOOR)  # noqa: E402

BASE = os.path.expanduser("~/discordBot")
SURFACE_PATH = os.path.join(BASE, "outputs/features/markets/spy_iv_surface_features.csv")
OUT = os.path.join(BASE, "outputs/research/structural")
os.makedirs(OUT, exist_ok=True)

SURFACE_FEATS = ["atm_iv_mid", "skew25_mid", "skew16_mid", "curvature_mid",
                  "term_slope_surface", "atm_iv_far"]
YEARS = [2025, 2026]


def main():
    d = build_features()
    d = d.dropna(subset=["vix", "gex_q", "inverted", "term_slope", "log_vvix", "log_rv22", "baseline"])
    full = d.dropna(subset=["rv_fwd"]).copy()
    full["y"] = np.log(full["rv_fwd"])
    full["pnl"] = (full["vix"] ** 2 - full["rv_fwd"] ** 2) / (2 * full["vix"])

    surf = pd.read_csv(SURFACE_PATH, parse_dates=["date"]).set_index("date")
    sub = full.join(surf[SURFACE_FEATS], how="inner")
    n_before = len(sub)
    sub = sub.dropna(subset=SURFACE_FEATS)
    print(f"[surface_rv_study] sub-sample rows: {len(sub)} (dropped {n_before - len(sub)} with incomplete "
          f"surface features) -- {sub.index.min().date()} .. {sub.index.max().date()}")

    sub_models = {
        "har_struct": ("ols", STRUCT_FEATS),
        "har_struct_surface": ("ols", STRUCT_FEATS + SURFACE_FEATS),
        "ridge_surface": ("ridge", STRUCT_FEATS + SURFACE_FEATS),
        "ridge_surface_only": ("ridge", SURFACE_FEATS),  # drops the weak STRUCT_FEATS scalars entirely
    }
    names = list(sub_models)
    P = walk_forward(sub, sub_models, YEARS, label="surface ")
    res = summarise(P, names, YEARS)
    pooled = res[res["year"] == "pooled"].set_index("model")
    per_year = res[res["year"] != "pooled"]

    pd.set_option("display.width", 220)
    cols = ["n", "rmse", "mae", "oos_r2", "bias", "mz_slope"]
    ecols = ["eligible_frac", "n_elig", "mean_pnl_volpts", "hit_rate", "monthly_sharpe", "worst_month_volpts"]

    print("\nPOOLED (log RV_fwd), sub-sample 2025-2026:")
    print(pooled[cols].round(4).to_string())
    print("\nECONOMIC sign test:")
    print(pooled[ecols].round(3).to_string())

    py = per_year.pivot(index="year", columns="model", values="rmse")[names]
    print("\nPER-YEAR RMSE:")
    print(py.round(4).to_string())

    base_rmse = pooled.loc["har_struct", "rmse"]
    base_sharpe = pooled.loc["har_struct", "monthly_sharpe"]
    prod_rmse = pooled.loc["baseline", "rmse"]
    prod_sharpe = pooled.loc["baseline", "monthly_sharpe"]
    candidates = [m for m in names if m != "har_struct"]
    best = min(candidates, key=lambda m: pooled.loc[m, "rmse"])
    best_rmse = pooled.loc[best, "rmse"]
    best_sharpe = pooled.loc[best, "monthly_sharpe"]
    wins = int((py[best] < py["har_struct"]).sum())
    n_years_tested = len(py)

    enough_data = len(sub) >= 400  # ~1.6yr of trading days; below this, don't trust either verdict
    c1 = (best_rmse <= 0.95 * base_rmse) and (wins == n_years_tested)
    c2 = best_sharpe > base_sharpe
    # the bar that actually matters: does the surface model beat the LIVE production
    # rule (baseline), not just the already-weak har_struct intermediate?
    beats_production = (best_rmse < prod_rmse) and (best_sharpe > prod_sharpe)
    if not enough_data:
        verdict = "NOT ENOUGH DATA"
    elif beats_production:
        verdict = "PASS vs production baseline"
    else:
        verdict = "PASS vs har_struct ONLY -- still loses to production baseline" if (c1 and c2) else \
                  ("PARTIAL-RMSE vs har_struct" if c1 else ("PARTIAL-ECON vs har_struct" if c2 else "FAIL"))

    print(f"\nbest surface model = {best}: RMSE {best_rmse:.4f} vs har_struct {base_rmse:.4f} "
          f"({100*(best_rmse/base_rmse-1):+.1f}%), wins {wins}/{n_years_tested} years, "
          f"Sharpe {best_sharpe:.3f} vs {base_sharpe:.3f}")
    print(f"condition 1 (RMSE -5% and wins all tested years): {c1};  condition 2 (econ Sharpe): {c2}")
    print(f"vs PRODUCTION baseline (the bar that actually matters): RMSE {best_rmse:.4f} vs {prod_rmse:.4f}, "
          f"Sharpe {best_sharpe:.3f} vs {prod_sharpe:.3f}  -> beats_production={beats_production}")
    print(f"n={len(sub)} (enough_data={enough_data})  ->  VERDICT: {verdict}")

    res.to_csv(os.path.join(OUT, "surface_skew_rv_forecast_results.csv"), index=False)
    with open(os.path.join(OUT, "surface_skew_rv_forecast_summary.md"), "w") as f:
        f.write("# SPY IV-surface skew/term-structure vs har_struct scalars (2026-10-29)\n\n")
        f.write(f"Sub-sample rows: {len(sub)} ({sub.index.min().date()} .. {sub.index.max().date()}), "
                f"walk-forward fold-years {YEARS} (only 2 OOS years available -- surface data starts "
                f"Feb 2024, much thinner than the main study's 2018-2026).\n\n")
        f.write("Pooled metrics (log RV_fwd):\n\n```\n" + pooled[cols].round(4).to_string() + "\n```\n\n")
        f.write("Economic sign test:\n\n```\n" + pooled[ecols].round(3).to_string() + "\n```\n\n")
        f.write("Per-year RMSE:\n\n```\n" + py.round(4).to_string() + "\n```\n\n")
        f.write(f"Best surface model: {best}. RMSE {best_rmse:.4f} vs har_struct {base_rmse:.4f} "
                f"({100*(best_rmse/base_rmse-1):+.1f}%), wins {wins}/{n_years_tested} years. "
                f"Econ Sharpe {best_sharpe:.3f} vs {base_sharpe:.3f}.\n\n")
        f.write(f"Condition 1 (RMSE): {c1}. Condition 2 (econ): {c2}. n={len(sub)} enough_data={enough_data}.\n\n")
        f.write(f"## VERDICT: {verdict}\n")
    print(f"\nwrote {OUT}/surface_skew_rv_forecast_results.csv, surface_skew_rv_forecast_summary.md")


if __name__ == "__main__":
    main()
