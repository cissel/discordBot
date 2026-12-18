# vix_futures_speculator_positioning: strategy-backtest stage (WFCV)

n=3896 days, 2011-05-03 to 2026-10-28 (bounded by spy_gex_daily.csv's 2011-05 start; the walk-forward percentile calc itself uses COT history back to 2004-07, so there are already ~7 years of lookback behind the percentile by the time this backtest window opens). Holdout = final 20% of sample, starting 2023-09-20 (n=780 days), never used to fit anything (trailing window 520 weekly reports, decile threshold 0.9, and the 1.5x tilt are all fixed constants carried over unchanged from the hypothesis-test stage / repo convention, not tuned on this data).

**IMPORTANT: this tests the OPPOSITE-tail finding from the original queue thesis.** The primary pre-registered cell (extreme net-SHORT speculator positioning -> forward VIX spike) failed cleanly at the hypothesis-test stage (sign flips between halves). The cell that survived and is tested here is the mirror-image: extreme net-LONG speculator positioning in VIX futures -> forward VIX DECLINE, translated into a SPY risk-on exposure tilt (an expected VIX decline implies an expected SPX tailwind via their strong negative correlation, not a direct test of the vol-spike thesis as originally framed).

BASELINE = SPY always long at 1.0x (buy-and-hold). PROPOSED = BASELINE but tilted up to 1.5x notional whenever the walk-forward trailing-520w percentile rank of VIX futures Non-Commercial net_ratio is in its top decile (the state found at the hypothesis stage to predict a forward VIX decline). 2bp transaction cost charged per exposure change (plain equity/futures notional change, not options).

| label                                                        |   mean_exposure |   mean_daily_ret |   ann_sharpe |   worst_month_ret |   nw_t |   mean_H1 |   mean_H2 |   mean_holdout |   n_holdout |   total_ret |
|:-------------------------------------------------------------|----------------:|-----------------:|-------------:|------------------:|-------:|----------:|----------:|---------------:|------------:|------------:|
| BASELINE (SPY always long, 1.0x)                             |           1     |         0.000505 |        0.741 |           -0.0966 |   3.21 |  0.000383 |  0.000627 |       0.000756 |         780 |       4.689 |
| PROPOSED (1.5x tilt on walk-forward extreme-net-long decile) |           1.024 |         0.000525 |        0.743 |           -0.1393 |   3.21 |  0.000402 |  0.000648 |       0.000809 |         780 |       5.05  |

## Pass checks (PROPOSED vs BASELINE)

- a_sharpe_improves: PASS
- b_worst_month_not_worse: FAIL
- c_both_halves_positive: PASS
- d_nw_t_ge_2: PASS
- e_holdout_positive: PASS

**VERDICT: done_fail (backtest stage)**

At least one criterion fails: tilting SPY exposure up during the walk-forward extreme-net-long VIX-futures-positioning decile does not reliably improve on simple buy-and-hold once realistic walk-forward construction, transaction costs, and a held-out window are applied. Close this candidate as done_fail at the backtest stage -- the hypothesis-stage PASS (on the opposite tail from the original thesis) does not translate into a usable timing strategy.
