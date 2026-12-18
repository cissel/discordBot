# halloween_sell_in_may_seasonality: strategy-backtest stage (WFCV)

n=3896 days, 2011-05-03 to 2026-10-28. Holdout = final 20% of sample, starting 2023-09-20 (n=780 days). No walk-forward fitting needed -- calendar month is zero-lookahead public information, unlike every other backtest-stage candidate in this repo.

ORIGINAL Halloween/Sell-in-May thesis (winter vs summer 6-month regime) was a clean FAIL at the hypothesis-test stage. This backtest instead tests the one cell that DID pass: a specific June calendar-month effect (NW t=+4.51, bonf_p=0.0001, m=16, both halves agree, survives exclusion/holdout robustness checks, NOT concentrated in any single year). BASELINE = SPY always long 1.0x. PROPOSED = 1.5x exposure during June only, 1.0x the rest of the year. 2bp transaction cost per exposure change (2 flips/year).

| label                                            |   mean_exposure |   mean_daily_ret |   ann_sharpe |   worst_month_ret |   nw_t |   mean_H1 |   mean_H2 |   mean_holdout |   n_holdout |   total_ret |
|:-------------------------------------------------|----------------:|-----------------:|-------------:|------------------:|-------:|----------:|----------:|---------------:|------------:|------------:|
| BASELINE (SPY always long, 1.0x)                 |           1     |         0.000505 |        0.741 |           -0.0966 |   3.21 |  0.000383 |  0.000627 |       0.000756 |         780 |      4.689  |
| PROPOSED (1.5x exposure in June, 1.0x otherwise) |           1.043 |         0.000528 |        0.741 |           -0.1261 |   3.2  |  0.000388 |  0.000668 |       0.000803 |         780 |      5.0857 |

## Pass checks (PROPOSED vs BASELINE)

- a_sharpe_improves: FAIL
- b_worst_month_not_worse: FAIL
- c_both_halves_positive: PASS
- d_nw_t_ge_2: PASS
- e_holdout_positive: PASS

**VERDICT: done_fail (backtest stage)**

At least one criterion fails: tilting extra SPY exposure into June does not reliably improve on simple buy-and-hold once realistic transaction costs and a held-out window are applied, despite the hypothesis-test stage PASS. Close this candidate as done_fail at the backtest stage.
