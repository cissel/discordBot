# cot_asset_manager_positioning: strategy-backtest stage (WFCV)

n=3069 days, 2014-08-13 to 2026-10-28. Holdout = final 20%, starting 2024-05-17 (n=614). Walk-forward trailing 756d (~3y) percentile rank of weekly CFTC TFF Asset Manager net_ratio (forward-filled from release_date onto the daily SPX calendar, capped at 10 stale trading days; min_periods=400, lagged 1 extra day). Bottom-decile threshold (0.1) carried over unchanged from the hypothesis-test stage, not re-fit here.

BASELINE = SPY always long 1.0x (buy-and-hold). PROPOSED = 1.3x exposure when in the walk-forward bottom-decile AM net_ratio regime (institutional real money at its LEAST net-long, most 'dry powder' state), 1.0x otherwise. 2bp cost per exposure flip.

| label                                                             |   mean_exposure |   mean_daily_ret |   ann_sharpe |   worst_month_ret |   nw_t |   mean_H1 |   mean_H2 |   mean_holdout |   n_holdout |   total_ret |
|:------------------------------------------------------------------|----------------:|-----------------:|-------------:|------------------:|-------:|----------:|----------:|---------------:|------------:|------------:|
| BASELINE (SPY always long 1.0x)                                   |           1     |         0.000525 |        0.758 |           -0.0966 |   2.92 |  0.000451 |  0.000598 |       0.000667 |         614 |      3.1564 |
| PROPOSED (1.3x in walk-forward bottom-decile AM net_ratio regime) |           1.039 |         0.000571 |        0.766 |           -0.1188 |   2.94 |  0.000543 |  0.0006   |       0.000667 |         614 |      3.6548 |

## Pass checks

- a_sharpe_improves: PASS
- b_worst_month_not_worse: FAIL
- c_both_halves_positive: PASS
- d_nw_t_ge_2: PASS
- e_holdout_positive: PASS

**VERDICT: done_fail (backtest stage)**

At least one criterion fails. Close as done_fail at the backtest stage - the hypothesis-stage PASS does not translate into a usable overlay once walk-forward construction and costs apply. Same outcome pattern as dollar_regime_fx, implied_correlation_dispersion, cboe_putcall_ratio_extremes, halloween_sell_in_may_seasonality, and factor_style_rotation. Do not wire into any live strategy, do not re-propose this candidate.
