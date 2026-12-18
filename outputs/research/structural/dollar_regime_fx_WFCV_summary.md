# dollar_regime_fx: strategy-backtest stage (WFCV)

n=2326 days, 2017-06-22 to 2026-09-23 (limited by vix_term_history.csv start of 2016-06-23, same as the implied-correlation WFCV). Holdout = final 20% of sample, starting 2024-11-12 (n=466 days), never used to fit anything (252dma length and 5% threshold are fixed constants carried over unchanged from the hypothesis-test stage, not tuned on this data).

BASELINE reproduces vrp_regime_study.py's gate_both (already live in the vol book's GEX/term gate) exactly. PROPOSED additionally turns the gate OFF whenever DXY is >=5% above its trailing 252dma (the 'dollar stress' state found at the hypothesis stage to predict elevated forward-21d realized vol) -- opposite polarity to the implied_correlation_dispersion precedent, which ADDED a low-vol-predicting condition; here we EXCLUDE a high-vol-predicting condition. Both charge a conservative 0.05 vol-point cost per gate flip (regime on/off), as a stand-in for the real iron-condor roll cost.

| label                                                    |   eligible_frac |   n_days |   mean_volpts |   hit_rate |   monthly_sharpe |   worst_month_volpts |   nw_t |   mean_H1 |   mean_H2 |   mean_holdout |   n_holdout |
|:---------------------------------------------------------|----------------:|---------:|--------------:|-----------:|-----------------:|---------------------:|-------:|----------:|----------:|---------------:|------------:|
| UNCONDITIONAL (every day, reference only)                |           1     |     2326 |        1.4756 |      0.831 |            0.451 |              -138.71 |   1.13 |     0.437 |     2.514 |          2.474 |         466 |
| BASELINE (live gate: not-GEXq1 AND term-not-inverted)    |           0.768 |     1787 |        1.8359 |      0.858 |            1.937 |              -111.15 |   1.54 |     0.738 |     2.93  |          3.625 |         362 |
| PROPOSED (live gate AND NOT DXY-far-above-252dma stress) |           0.748 |     1739 |        1.7803 |      0.859 |            1.869 |              -111.15 |   1.45 |     0.635 |     2.954 |          3.628 |         361 |

## Pass checks (PROPOSED vs BASELINE)

- a_sharpe_improves: FAIL
- b_worst_month_not_worse: PASS
- c_both_halves_positive: PASS
- d_nw_t_ge_2: FAIL
- e_holdout_positive: PASS

**VERDICT: done_fail (backtest stage)**

At least one criterion fails: excluding the DXY-far-above-252dma 'dollar stress' state does not reliably improve on the vol book's existing GEX/term gate once realistic out-of-sample construction and a held-out window are applied. Close this candidate as done_fail at the backtest stage.
