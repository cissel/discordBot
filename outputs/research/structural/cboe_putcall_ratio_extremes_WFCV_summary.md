# cboe_putcall_ratio_extremes: strategy-backtest stage (WFCV)

n=1622 days, 2013-04-29 to 2019-10-04. **DATA LIMITATION: free Cboe coverage ends 2019-10-04 -- this backtest cannot include 2020-2026 (COVID, 2022 bear market, 2025-26); a paid Cboe DataShop subscription or alternate vendor would be required before any live use.** Holdout = final 20% of sample, starting 2018-06-21 (n=325 days). Equity put/call-ratio quintile computed WALK-FORWARD (trailing 756d percentile, min_periods=500, lagged 1 day) -- no lookahead, unlike the hypothesis-test stage's full-sample quantile cut.

BASELINE = SPY always long (buy-and-hold). PROPOSED = BASELINE but flat (0% exposure) whenever the trailing walk-forward equity put/call-ratio percentile is in its bottom quintile (most call-heavy/complacent single-stock option flow, the state found at the hypothesis stage to predict lower forward 5d SPX returns). 2bp transaction cost charged per exposure flip (plain equity position, not options).

| label                                                     |   exposure_frac |   mean_daily_ret |   ann_sharpe |   worst_month_ret |   nw_t |   mean_H1 |   mean_H2 |   mean_holdout |   n_holdout |   total_ret |
|:----------------------------------------------------------|----------------:|-----------------:|-------------:|------------------:|-------:|----------:|----------:|---------------:|------------:|------------:|
| BASELINE (SPY always long)                                |           1     |         0.000418 |        0.808 |           -0.0929 |   2.17 |  0.000421 |  0.000416 |       0.000245 |         325 |      0.8657 |
| PROPOSED (flat on walk-forward lowest equity-PC quintile) |           0.751 |         0.000345 |        0.709 |           -0.0803 |   1.94 |  0.000341 |  0.000349 |       0.000284 |         325 |      0.668  |

## Pass checks (PROPOSED vs BASELINE)

- a_sharpe_improves: FAIL
- b_worst_month_not_worse: PASS
- c_both_halves_positive: PASS
- d_nw_t_ge_2: FAIL
- e_holdout_positive: PASS

**VERDICT: done_fail (backtest stage)**

At least one criterion fails: timing SPY exposure off during the walk-forward lowest equity put/call-ratio quintile does not reliably improve on simple buy-and-hold once realistic walk-forward construction, transaction costs, and a held-out window are applied. Close this candidate as done_fail at the backtest stage -- the hypothesis-stage PASS (itself only marginal, bonf_p=0.096) does not translate into a usable timing strategy, and the 2019 data cutoff means it couldn't be used live even if it had.
