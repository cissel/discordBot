# amihud_illiquidity_premium: strategy-backtest stage (WFCV)

n=1990 days, 2019-01-15 to 2026-12-14 (bounded by SPY Alpaca sip volume history start 2016-01-04, same as the hypothesis-test stage). Holdout = final 20% of sample, starting 2025-05-15 (n=398 days). Illiquidity quintile computed WALK-FORWARD (trailing 756d percentile rank of illiq_z756, min_periods=500, lagged 1 day) -- no lookahead, unlike the hypothesis-test stage's full-sample pd.qcut.

Hypothesis-test stage found one credible surviving cell (highest-quintile Amihud ILLIQ -> higher forward-63d SPX return, NW t=+2.97, bonf_p=0.072, both halves agree, and -- unusually for this program -- the robustness check did NOT collapse it: corr with trailing realized vol=+0.72 is a real confound concern but exclusion/era-split checks all stayed t=+1.67 to +2.36, never near zero). This is a RETURN-premium thesis, so the strategy test here is an exposure-TILT-UP overlay (unlike the vol-selling gates or exposure-timing-OFF overlays tested for other candidates). BASELINE = SPY always long 1.0x. PROPOSED = 1.5x exposure on walk-forward top-quintile illiquidity days, 1.0x the rest of the time. 2bp transaction cost charged per exposure flip (plain equity position).

| label                                                                            |   mean_exposure |   mean_daily_ret |   ann_sharpe |   worst_month_ret |   nw_t |   mean_H1 |   mean_H2 |   mean_holdout |   n_holdout |   total_ret |
|:---------------------------------------------------------------------------------|----------------:|-----------------:|-------------:|------------------:|-------:|----------:|----------:|---------------:|------------:|------------:|
| BASELINE (SPY always long, 1.0x)                                                 |           1     |         0.000575 |        0.746 |           -0.0966 |   2.34 |  0.000505 |  0.000646 |       0.000466 |         398 |      1.7045 |
| PROPOSED (1.5x exposure on walk-forward top-quintile ILLIQ days, 1.0x otherwise) |           1.081 |         0.000643 |        0.666 |           -0.1372 |   2.17 |  0.000569 |  0.000717 |       0.000456 |         398 |      1.8427 |

## Pass checks (PROPOSED vs BASELINE)

- a_sharpe_improves: FAIL
- b_worst_month_not_worse: FAIL
- c_both_halves_positive: PASS
- d_nw_t_ge_2: PASS
- e_holdout_positive: PASS

**VERDICT: done_fail (backtest stage)**

At least one criterion fails (a_sharpe_improves, b_worst_month_not_worse): tilting extra SPY exposure into walk-forward top-quintile Amihud illiquidity days does not reliably improve on simple buy-and-hold once realistic walk-forward construction and transaction costs are applied, despite the hypothesis-test stage PASS surviving every robustness check. Close this candidate as done_fail at the backtest stage.
