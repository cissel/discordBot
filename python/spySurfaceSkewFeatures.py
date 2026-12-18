#!/usr/bin/env python3
"""
spySurfaceSkewFeatures.py
===========================
Builds daily SPY IV-surface summary features (skew, term structure,
curvature) from the backfilled historical surface
(outputs/markets/cache/spy_options_iv_surface.csv, fetchSpyOptionsHistory.py,
Feb 2024 - present, Friday expiries, +-15% moneyness).

This is the new data type the rv_forecast_model.py study (PARTIAL-ECON,
Oct 19 2026) never had access to: that study's GEX quintile / term_slope /
VVIX features are all single EOD SCALARS. These features instead read the
actual cross-section of strikes at each date, which a single scalar can't
represent -- e.g. skew (crash-insurance premium) and curvature (smile
convexity) are both OTM-strike-shape facts with no EOD-scalar equivalent.

Per date, per "tenor window" (near ~7-15 DTE, mid ~20-40 DTE matching the
vol book's actual 30-DTE target / 21-45-DTE hold window, far ~45-65 DTE):
  atm_iv_<tenor>     : avg(call, put) IV nearest moneyness=1.0
  skew25_<tenor>     : 25-delta put IV minus 25-delta call IV (risk reversal)
  skew16_<tenor>     : 16-delta put IV minus ATM IV (matches vol book's own
                       short-strike delta, SHORT_DELTA=0.16 in volBook.py)
  curvature_<tenor>  : avg(25d call IV, 25d put IV) minus ATM IV (smile
                       convexity / tail richness)
plus:
  term_slope_surface : atm_iv_near - atm_iv_mid (near-vs-mid term structure,
                       our own vs. optionsSnapshot.py's single-point slope)

Output: outputs/features/markets/spy_iv_surface_features.csv (date-indexed)

Usage:
  venv/bin/python3 python/spySurfaceSkewFeatures.py
"""
import os
import numpy as np
import pandas as pd

IV_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/spy_options_iv_surface.csv")
OUT_PATH = os.path.expanduser("~/discordBot/outputs/features/markets/spy_iv_surface_features.csv")
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)

TENORS = {"near": (5, 15), "mid": (20, 40), "far": (45, 65)}


def nearest_by_delta(df, dte_lo, dte_hi, otype, target_delta):
    sub = df[(df["dte"].between(dte_lo, dte_hi)) & (df["type"] == otype) &
             df["delta"].notna() & df["iv"].notna()].copy()
    if sub.empty:
        return pd.Series(dtype=float)
    sub["dist"] = (sub["delta"] - target_delta).abs()
    idx = sub.groupby("date")["dist"].idxmin()
    return sub.loc[idx].set_index("date")["iv"]


def nearest_atm(df, dte_lo, dte_hi):
    sub = df[(df["dte"].between(dte_lo, dte_hi)) & df["iv"].notna()].copy()
    if sub.empty:
        return pd.Series(dtype=float)
    sub["dist"] = (sub["moneyness"] - 1.0).abs()
    idx = sub.groupby(["date", "type"])["dist"].idxmin()
    picked = sub.loc[idx]
    atm = picked.groupby("date")["iv"].mean()  # average call/put at their own nearest-ATM strike
    return atm


def main():
    print(f"[surface_features] loading {IV_PATH} ...")
    df = pd.read_csv(IV_PATH, parse_dates=["date"], usecols=["date", "type", "dte", "moneyness", "iv", "delta"])
    df = df.dropna(subset=["iv"])
    print(f"  {len(df)} valid-IV rows, {df['date'].nunique()} dates "
          f"({df['date'].min().date()} - {df['date'].max().date()})")

    feats = {}
    for tname, (lo, hi) in TENORS.items():
        print(f"  tenor '{tname}' ({lo}-{hi} DTE)...")
        atm = nearest_atm(df, lo, hi)
        put25 = nearest_by_delta(df, lo, hi, "put", -0.25)
        call25 = nearest_by_delta(df, lo, hi, "call", 0.25)
        put16 = nearest_by_delta(df, lo, hi, "put", -0.16)
        feats[f"atm_iv_{tname}"] = atm
        feats[f"skew25_{tname}"] = (put25 - call25)
        feats[f"skew16_{tname}"] = (put16 - atm)
        feats[f"curvature_{tname}"] = ((put25 + call25) / 2.0) - atm

    out = pd.DataFrame(feats)
    out["term_slope_surface"] = out["atm_iv_near"] - out["atm_iv_mid"]
    out["term_slope_surface_far"] = out["atm_iv_mid"] - out["atm_iv_far"]
    out = out.sort_index()
    out.index.name = "date"
    out.to_csv(OUT_PATH)

    print(f"\n[surface_features] {len(out)} dates -> {OUT_PATH}")
    print("\ncoverage (non-null %):")
    print((out.notna().mean() * 100).round(1).to_string())
    print("\nsample (last 5 rows):")
    print(out.tail(5).round(4).to_string())


if __name__ == "__main__":
    main()
