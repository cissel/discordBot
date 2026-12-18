# factor_style_rotation: strategy-backtest stage (WFCV)

n=2422 days, 2017-03-13 to 2026-10-28. Holdout = final 20%, starting 2024-11-20 (n=485). Walk-forward trailing 504d percentile of VUG/VTV ratio (min_periods=300, lagged 1 day); q4 band (0.6, 0.8] carried over unchanged from the hypothesis-test stage, not re-fit here.

BASELINE = SPY always long 1.0x. PROPOSED = 1.3x exposure when in the walk-forward q4 growth/value regime, 1.0x otherwise. 2bp cost per exposure flip.

| label                                           |   mean_exposure |   mean_daily_ret |   ann_sharpe |   worst_month_ret |   nw_t |   mean_H1 |   mean_H2 |   mean_holdout |   n_holdout |   total_ret |
|:------------------------------------------------|----------------:|-----------------:|-------------:|------------------:|-------:|----------:|----------:|---------------:|------------:|------------:|
| BASELINE (SPY always long 1.0x)                 |           1     |         0.000556 |        0.763 |           -0.0966 |   2.62 |  0.000655 |  0.000456 |       0.000606 |         485 |      2.2639 |
| PROPOSED (1.3x in walk-forward q4 style regime) |           1.052 |         0.000601 |        0.799 |           -0.1035 |   2.74 |  0.000726 |  0.000475 |       0.000602 |         485 |      2.6005 |

## Pass checks

- a_sharpe_improves: PASS
- b_worst_month_not_worse: FAIL
- c_both_halves_positive: PASS
- d_nw_t_ge_2: PASS
- e_holdout_positive: PASS

**VERDICT: done_fail (backtest stage)**

At least one criterion fails. Close as done_fail at the backtest stage -- the hypothesis-stage PASS (itself economically unusual: an interior, non-monotonic quintile) does not translate into a usable overlay once walk-forward construction and costs apply.
