#!/usr/bin/env python3
"""
spySampleSizeLearningCurve.py
===============================
Decisive pre-registered test (Oct 29 2026, James's request): is the SPY
direction model's "indistinguishable from always-UP" result a SAMPLE-SIZE
ceiling (OOS quality still climbing as training history grows -> more data
would help, and a GPU would matter for whatever lets us get more of it) or
an already-SATURATED ceiling (OOS quality flat/non-monotonic regardless of
how much training history is given -> an efficient-market wall that no
amount of compute moves, because the panel (~2,500-4,000 independent
trading days) is the fixed resource, not FLOPs)?

This directly follows two prior falsified "more data fixes it" results
already in this repo:
  - spyRlIntradayTrain.py: PPO retrained on 5-min bars (~1000x more
    transitions than the daily-bar spike) -> OOS Sharpe -1.22 / -5.07,
    WORSE than the daily hand-coded baseline.
  - rv_forecast_summary.md: adding 1-min-bar intraday realized-vol features
    to the RV forecast model (har_struct_intra) -> RMSE 0.435 vs 0.426
    without them, WORSE.
Both already point at sample-size/overfitting, not compute, as the binding
constraint. This test asks the same question directly on the core
production classifiers (trainSpyModel.py's logistic + GBM, UNCHANGED
hyperparameters) instead of inferring it from adjacent studies.

METHOD
  Same 4 x 252-trading-day expanding OOS fold geometry as
  spyVolTargetWFCV.py (unchanged). At each fold's cutoff date, instead of
  always training on ALL prior history (production's expanding-window
  default), refit on just the most recent TRAIN_WINDOW trading days before
  cutoff, for TRAIN_WINDOW in {504, 756, 1008, 1260, 1512, 2016, all}
  (roughly 2/3/4/5/6/8 years, and full history). Same feature set
  (SPY_FEATURES), same model classes/hyperparameters
  (trainSpyModel.build_model, imported unchanged) -- logistic (C=0.1) and
  GBM classifier (300 trees, depth 2, lr 0.03) fit SEPARATELY, no blend, no
  sample weighting -- so the only thing that varies across points on the
  curve is how many training rows each model saw.

METRIC
  Pooled OOS (across the 4 folds) log-loss and ROC-AUC vs next_dir_1d, per
  model per window size -- a learning curve: x = avg training rows used,
  y = OOS log-loss / AUC. Reference line: per-fold always-UP baseline
  (constant p = training-fold UP base rate), pooled the same way.

PRE-REGISTERED READ (written before running):
  - Monotonically improving log-loss/AUC all the way to "all" (longest
    window = best metric) -> NOT yet saturated; more training history
    would still help -> worth pursuing more data for this exact panel.
  - Flat / non-monotonic / best metric at a SHORT window -> SATURATED;
    the ceiling is a sample-size wall, not a compute wall. A GPU does not
    fix this by training a bigger model on the same ~2,500-4,000 rows.

Usage:
  venv/bin/python3 python/spySampleSizeLearningCurve.py
"""
import os
import sys
import warnings
import numpy as np
import pandas as pd
from sklearn.metrics import log_loss, roc_auc_score
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(__file__))
from trainSpyModel import SPY_FEATURES, prep_df, build_model

FEAT_PATH = os.path.expanduser("~/discordBot/outputs/features/markets/spy_features.csv")
OUT_DIR   = os.path.expanduser("~/discordBot/outputs/research/structural")
OUT_CSV   = os.path.join(OUT_DIR, "spy_learning_curve_results.csv")
OUT_PLOT  = os.path.join(OUT_DIR, "spy_learning_curve.png")
OUT_MD    = os.path.join(OUT_DIR, "spy_learning_curve_summary.md")
os.makedirs(OUT_DIR, exist_ok=True)

N_FOLDS   = 4
FOLD_SIZE = 252
MIN_TRAIN = 500

WINDOWS = [504, 756, 1008, 1260, 1512, 2016, None]
WINDOW_LABELS = {504: "2yr", 756: "3yr", 1008: "4yr", 1260: "5yr",
                 1512: "6yr", 2016: "8yr", None: "all"}
MODELS = ["logistic", "gbm"]


def fold_bounds(dates, n, train_start_idx, i):
    fold_start = dates[train_start_idx + FOLD_SIZE + i * FOLD_SIZE]
    fold_end_idx = min(train_start_idx + FOLD_SIZE + (i + 1) * FOLD_SIZE - 1, n - 1)
    fold_end = dates[fold_end_idx]
    return fold_start, fold_end


def run_curve(df, avail, dates, n, train_start_idx):
    results = []
    for model_type in MODELS:
        for w in WINDOWS:
            fold_rows = []
            pooled_p, pooled_y = [], []
            n_train_list = []
            for i in range(N_FOLDS):
                fold_start, fold_end = fold_bounds(dates, n, train_start_idx, i)
                full_tr = df[df["date"] < fold_start]
                tr = full_tr.tail(w) if w is not None else full_tr
                va = df[(df["date"] >= fold_start) & (df["date"] <= fold_end)]
                if len(tr) < MIN_TRAIN or len(va) < 20:
                    continue
                model = build_model(model_type, is_clf=True)
                model.fit(tr[avail].values, tr["next_dir_1d"].values)
                p = model.predict_proba(va[avail].values)[:, 1]
                y = va["next_dir_1d"].values
                pooled_p.extend(p.tolist())
                pooled_y.extend(y.tolist())
                n_train_list.append(len(tr))
                fold_rows.append(i + 1)
            if not fold_rows:
                continue
            pooled_p = np.clip(np.array(pooled_p), 1e-6, 1 - 1e-6)
            pooled_y = np.array(pooled_y)
            ll = log_loss(pooled_y, pooled_p)
            try:
                auc = roc_auc_score(pooled_y, pooled_p)
            except ValueError:
                auc = np.nan
            avg_n_train = int(np.mean(n_train_list))
            label = WINDOW_LABELS[w]
            results.append(dict(model=model_type, window=label, avg_n_train=avg_n_train,
                                 pooled_log_loss=ll, pooled_auc=auc,
                                 n_folds_used=len(fold_rows), n_pooled=len(pooled_p)))
            print(f"  {model_type:>9} window={label:>4}  avg_train_n={avg_n_train:>5}  "
                  f"pooled_logloss={ll:.4f}  pooled_auc={auc:.4f}  (folds={len(fold_rows)})")
    return pd.DataFrame(results)


def run_baseline(df, avail, dates, n, train_start_idx):
    """Always-UP baseline: constant p = training-fold UP base rate, pooled the
    same way as the models above, for a reference line."""
    pooled_p, pooled_y = [], []
    for i in range(N_FOLDS):
        fold_start, fold_end = fold_bounds(dates, n, train_start_idx, i)
        tr = df[df["date"] < fold_start]
        va = df[(df["date"] >= fold_start) & (df["date"] <= fold_end)]
        if len(tr) < MIN_TRAIN or len(va) < 20:
            continue
        base_rate = float(tr["next_dir_1d"].mean())
        pooled_p.extend([base_rate] * len(va))
        pooled_y.extend(va["next_dir_1d"].values.tolist())
    pooled_p = np.clip(np.array(pooled_p), 1e-6, 1 - 1e-6)
    pooled_y = np.array(pooled_y)
    ll = log_loss(pooled_y, pooled_p)
    try:
        auc = roc_auc_score(pooled_y, pooled_p)
    except ValueError:
        auc = np.nan
    return ll, auc


def verdict(res, model_type, base_ll):
    sub = res[res["model"] == model_type].copy()
    sub["window_order"] = sub["window"].map({v: k for k, v in enumerate(WINDOW_LABELS.values())})
    sub = sub.sort_values("avg_n_train")
    ll = sub["pooled_log_loss"].values
    best_idx = int(np.argmin(ll))
    best_window = sub.iloc[best_idx]["window"]
    best_is_longest = best_idx == len(sub) - 1
    # Spearman trend: n_train vs log_loss (negative = improving with more data)
    from scipy.stats import spearmanr
    rho, pval = spearmanr(sub["avg_n_train"].values, ll)
    monotonic_improving = best_is_longest and rho < -0.5 and pval < 0.2
    beats_baseline = float(ll.min()) < base_ll
    return dict(model=model_type, best_window=best_window, best_ll=float(ll.min()),
                best_is_longest_window=best_is_longest, spearman_rho=float(rho),
                spearman_p=float(pval), beats_always_up=beats_baseline,
                read="SAMPLE-SIZE-BOUND (still improving)" if monotonic_improving
                     else "SATURATED (flat/non-monotonic)")


def main():
    df_raw = pd.read_csv(FEAT_PATH, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    df, avail = prep_df(df_raw, SPY_FEATURES, "next_dir_1d")
    print(f"[learning_curve] {len(df)} prepped rows, {len(avail)} features, "
          f"{df.date.min().date()}-{df.date.max().date()}")

    dates = sorted(df["date"].unique())
    n = len(dates)
    total_window = FOLD_SIZE * N_FOLDS
    train_start_idx = n - total_window - FOLD_SIZE
    print(f"Max available pre-fold-1 history: {train_start_idx + FOLD_SIZE} trading days "
          f"(~{(train_start_idx + FOLD_SIZE) / 252:.1f}yr)\n")

    res = run_curve(df, avail, dates, n, train_start_idx)
    res.to_csv(OUT_CSV, index=False)

    base_ll, base_auc = run_baseline(df, avail, dates, n, train_start_idx)
    print(f"\nAlways-UP baseline (pooled, per-fold base rate): log_loss={base_ll:.4f}  auc={base_auc:.4f}")

    verdicts = [verdict(res, m, base_ll) for m in MODELS]

    # ── navy-themed plot ──────────────────────────────────────────────────
    NAVY, GRID = "#02233F", "#274066"
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), facecolor=NAVY)
    colors = {"logistic": "#5DADE2", "gbm": "#2E9E4E"}
    for ax, metric, metric_label in zip(axes, ["pooled_log_loss", "pooled_auc"],
                                          ["OOS log-loss (lower=better)", "OOS AUC (higher=better)"]):
        ax.set_facecolor(NAVY)
        for model_type in MODELS:
            sub = res[res["model"] == model_type].sort_values("avg_n_train")
            ax.plot(sub["avg_n_train"], sub[metric], marker="o", color=colors[model_type],
                    lw=1.8, label=model_type)
        if metric == "pooled_log_loss":
            ax.axhline(base_ll, color="#F5B041", ls="--", lw=1.4, label="always-UP baseline")
        else:
            ax.axhline(0.5, color="#F5B041", ls="--", lw=1.4, label="AUC=0.5 (no skill)")
        ax.set_xlabel("Avg. training rows used", color="white")
        ax.set_ylabel(metric_label, color="white")
        ax.tick_params(colors="white")
        for spine in ax.spines.values():
            spine.set_color(GRID)
        ax.grid(True, color=GRID, alpha=0.6, linewidth=0.6)
        ax.legend(facecolor=NAVY, edgecolor=GRID, labelcolor="white", loc="best", fontsize=9)
        ax.set_title(metric_label, color="white", fontsize=11)
    fig.suptitle("SPY direction model: OOS quality vs training-window size (learning curve)\n"
                  "4x252-day expanding WFCV folds, logistic (C=0.1) & GBM (300 trees) unchanged from production",
                  color="white", fontsize=12)
    fig.text(0.5, 0.01, "Pre-registered read: best metric at the LONGEST window + monotonic trend "
                        "= sample-size-bound. Flat/non-monotonic = saturated (GPU buys nothing here).",
              ha="center", color="white", fontsize=8.5)
    fig.tight_layout(rect=[0, 0.04, 1, 0.90])
    fig.savefig(OUT_PLOT, facecolor=NAVY, dpi=140)
    print(f"\nSaved plot: {OUT_PLOT}")

    # ── markdown summary ────────────────────────────────────────────────────
    lines = ["# SPY sample-size learning curve (2026-10-29)\n",
             f"Pre-registered test: is the direction model's ceiling sample-size-bound "
             f"(more data would help) or saturated (it would not)?\n",
             f"Always-UP baseline (pooled OOS, per-fold base rate): "
             f"log_loss={base_ll:.4f}, auc={base_auc:.4f}\n",
             "```", res.to_string(index=False), "```\n"]
    for v in verdicts:
        lines.append(f"**{v['model']}**: best window = {v['best_window']} "
                     f"(log_loss={v['best_ll']:.4f}), best-at-longest-window="
                     f"{v['best_is_longest_window']}, Spearman rho(n_train, log_loss)="
                     f"{v['spearman_rho']:.3f} (p={v['spearman_p']:.3f}), "
                     f"beats always-UP={v['beats_always_up']}  "
                     f"-> **{v['read']}**\n")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines))
    print(f"Saved summary: {OUT_MD}")

    print("\n" + "=" * 70)
    print("VERDICT")
    print("=" * 70)
    for v in verdicts:
        print(f"  {v['model']:>9}: {v['read']}  (best={v['best_window']}, "
              f"rho={v['spearman_rho']:+.3f}, p={v['spearman_p']:.3f}, "
              f"beats_always_up={v['beats_always_up']})")


if __name__ == "__main__":
    main()
