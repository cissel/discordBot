#!/usr/bin/env python3
"""
spyBreadthWfcvTest.py
========================
Pre-registered test (Oct 29 2026): does adding S&P 500 cross-sectional
breadth/dispersion features (spyBreadthFeatures.py, built from the 502-ticker
panel in fetchSP500Panel.py) improve the SPY direction model beyond its
existing feature set (trainSpyModel.py's SPY_FEATURES)?

Motivation: spySampleSizeLearningCurve.py already showed the SPY-own-series
AUC ceiling (~0.55-0.57) is flat regardless of how much training HISTORY the
existing daily panel gets -- the constraint is the TYPE of data (single-
series daily OHLCV/macro), not calendar time. Cross-sectional breadth is a
genuinely different data type: breadth_above_50/200dma, advance/decline
ratio, cross-sectional return dispersion, 21d momentum spread (top vs bottom
decile), and new-high/new-low fractions across 502 tickers -- none of this
is derivable from SPY's own series or from the single EOD GEX/VIX scalars
already in use.

CAVEATS (flagged up front):
  - Panel history only starts 2020-07-27 (Alpaca free IEX feed has no
    individual-equity history before ~mid-2020, confirmed by direct probe --
    unlike the SPY/QQQ/GLD/USO ETF series, which does go back to 2016). This
    cuts the usable window to ~6.25yr / ~1,571 days vs the full model's
    ~10.5yr -- still much thicker than the options-surface test's 2.7yr.
  - Current S&P 500 membership applied retroactively (survivorship bias) --
    see fetchSP500Panel.py docstring.

METHOD: same production WFCV geometry as trainSpyModel.py (5 expanding
252-day folds) and the SAME model classes/hyperparameters
(trainSpyModel.build_model, imported unchanged) -- logistic (C=0.1) and GBM
classifier (300 trees) -- comparing:
  baseline  : SPY_FEATURES only
  breadth   : SPY_FEATURES + BREADTH_FEATS
on the restricted overlap window (spy_features.csv joined to
spy_breadth_features.csv, inner join -> ~2020-07 to now).

METRIC: pooled OOS log-loss and ROC-AUC vs next_dir_1d (AUC is the
discriminative-skill metric that matters most, per the learning-curve
test's finding that log-loss can improve from calibration alone).

Usage:
  venv/bin/python3 python/spyBreadthWfcvTest.py
"""
import os
import sys
import warnings
import numpy as np
import pandas as pd
from sklearn.metrics import log_loss, roc_auc_score

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from trainSpyModel import SPY_FEATURES, prep_df, build_model

FEAT_PATH = os.path.expanduser("~/discordBot/outputs/features/markets/spy_features.csv")
BREADTH_PATH = os.path.expanduser("~/discordBot/outputs/features/markets/spy_breadth_features.csv")
OUT_DIR = os.path.expanduser("~/discordBot/outputs/research/structural")
os.makedirs(OUT_DIR, exist_ok=True)

N_FOLDS = 5
FOLD_SIZE = 252
MIN_TRAIN = 300
MODELS = ["logistic", "gbm"]
BREADTH_FEATS = ["breadth_above_50dma", "breadth_above_200dma", "adv_decl_ratio",
                  "cs_dispersion_1d", "mom_spread_21d", "new_high_frac", "new_low_frac", "hilo_spread"]


def run_wfcv(df, avail, dates, n, train_start_idx, model_type):
    pooled_p, pooled_y = [], []
    fold_rows = []
    for i in range(N_FOLDS):
        fold_start = dates[train_start_idx + FOLD_SIZE + i * FOLD_SIZE]
        fold_end_idx = min(train_start_idx + FOLD_SIZE + (i + 1) * FOLD_SIZE - 1, n - 1)
        fold_end = dates[fold_end_idx]
        tr = df[df["date"] < fold_start]
        va = df[(df["date"] >= fold_start) & (df["date"] <= fold_end)]
        if len(tr) < MIN_TRAIN or len(va) < 20:
            continue
        model = build_model(model_type, is_clf=True)
        model.fit(tr[avail].values, tr["next_dir_1d"].values)
        p = model.predict_proba(va[avail].values)[:, 1]
        y = va["next_dir_1d"].values
        pooled_p.extend(p.tolist())
        pooled_y.extend(y.tolist())
        fold_rows.append((i + 1, len(tr), len(va), fold_start.date(), fold_end.date()))
    return np.array(pooled_p), np.array(pooled_y), fold_rows


def main():
    df_raw = pd.read_csv(FEAT_PATH, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    breadth = pd.read_csv(BREADTH_PATH, parse_dates=["date"])
    df_raw = df_raw.merge(breadth, on="date", how="inner")
    print(f"[breadth_wfcv] joined rows: {len(df_raw)} ({df_raw.date.min().date()} - {df_raw.date.max().date()})")

    df, avail_base = prep_df(df_raw, SPY_FEATURES, "next_dir_1d")
    avail_breadth = avail_base + [f for f in BREADTH_FEATS if f in df.columns]
    df = df.dropna(subset=avail_breadth)
    print(f"  after dropna on breadth feats: {len(df)} rows, "
          f"{len(avail_base)} base features, {len(avail_breadth)} base+breadth features")

    dates = sorted(df["date"].unique())
    n = len(dates)
    total_window = FOLD_SIZE * N_FOLDS
    train_start_idx = max(0, n - total_window - FOLD_SIZE)
    print(f"  max pre-fold-1 training history: {train_start_idx + FOLD_SIZE} days\n")

    results = []
    for model_type in MODELS:
        for label, avail in [("base", avail_base), ("base+breadth", avail_breadth)]:
            p, y, folds = run_wfcv(df, avail, dates, n, train_start_idx, model_type)
            if len(p) == 0:
                print(f"  {model_type} {label}: NO FOLDS (insufficient data)")
                continue
            p = np.clip(p, 1e-6, 1 - 1e-6)
            ll = log_loss(y, p)
            try:
                auc = roc_auc_score(y, p)
            except ValueError:
                auc = np.nan
            results.append(dict(model=model_type, features=label, n_pooled=len(p),
                                 pooled_log_loss=ll, pooled_auc=auc, n_folds=len(folds)))
            print(f"  {model_type:>9} {label:>14}: n={len(p):>4}  log_loss={ll:.4f}  auc={auc:.4f}  "
                  f"folds={len(folds)}")

    res = pd.DataFrame(results)
    res.to_csv(os.path.join(OUT_DIR, "breadth_wfcv_results.csv"), index=False)

    print("\n" + "=" * 70)
    print("VERDICT (base vs base+breadth, per model)")
    print("=" * 70)
    verdict_lines = []
    for model_type in MODELS:
        sub = res[res["model"] == model_type].set_index("features")
        if "base" not in sub.index or "base+breadth" not in sub.index:
            continue
        d_ll = sub.loc["base+breadth", "pooled_log_loss"] - sub.loc["base", "pooled_log_loss"]
        d_auc = sub.loc["base+breadth", "pooled_auc"] - sub.loc["base", "pooled_auc"]
        improved = (d_ll < 0) and (d_auc > 0.01)  # require a real AUC bump, not noise-level
        line = (f"  {model_type}: log_loss {sub.loc['base','pooled_log_loss']:.4f} -> "
                f"{sub.loc['base+breadth','pooled_log_loss']:.4f} ({d_ll:+.4f}), "
                f"AUC {sub.loc['base','pooled_auc']:.4f} -> {sub.loc['base+breadth','pooled_auc']:.4f} "
                f"({d_auc:+.4f})  -> {'IMPROVED' if improved else 'NO MEANINGFUL IMPROVEMENT'}")
        print(line)
        verdict_lines.append(line)

    with open(os.path.join(OUT_DIR, "breadth_wfcv_summary.md"), "w") as f:
        f.write("# Cross-sectional breadth features vs SPY direction model (2026-10-29)\n\n")
        f.write(f"Joined rows: {len(df)} ({df.date.min().date()} - {df.date.max().date()}), "
                f"5x252-day expanding WFCV (production geometry), logistic (C=0.1) + GBM (300 trees) unchanged.\n\n")
        f.write("```\n" + res.round(4).to_string(index=False) + "\n```\n\n")
        f.write("## Verdict\n\n" + "\n".join(verdict_lines) + "\n")
    print(f"\nwrote {OUT_DIR}/breadth_wfcv_results.csv, breadth_wfcv_summary.md")


if __name__ == "__main__":
    main()
