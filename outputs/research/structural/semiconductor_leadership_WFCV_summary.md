# semiconductor_leadership: strategy-backtest stage (WFCV)

n=2482 days, 2016-12-13 to 2026-10-28 (limited by SOXX Alpaca sip history start 2016-01-04). Holdout = final 20% of sample, starting 2024-11-04 (n=497 days), never used to fit anything (the 252d window and 1-day lag are fixed constants reused from the hypothesis-test stage and vrp_regime_study.py's existing conventions, not tuned on this data).

The hypothesis-test stage (semiconductor_leadership_study.py, 2026-12-02) found SOXX/SPY hitting a fresh walk-forward 252d relative-strength low predicts elevated forward-21d realized SPX vol (NW t=+3.56, bonf_p=0.0128, n=36 events, survived the vol-persistence residualization check that killed 3 prior similar findings). This script tests the only economically coherent use of that signal for the live SHORT-VARIANCE book: turn the gate OFF for 1 day following a new-252d-low event (36 event-days / 1.5% of the sample), since elevated forward vol directly hurts a short-vol position. BASELINE reproduces vrp_regime_study.py's gate_both (already live in the vol book's GEX/term gate) exactly. PROPOSED adds this exclusion filter on top of it. Both charge a conservative 0.05 vol-point cost per gate flip, as a stand-in for the real iron-condor roll cost.

| label                                                    |   eligible_frac |   n_days |   mean_volpts |   hit_rate |   monthly_sharpe |   worst_month_volpts |   nw_t |   mean_H1 |   mean_H2 |   mean_holdout |   n_holdout |
|:---------------------------------------------------------|----------------:|---------:|--------------:|-----------:|-----------------:|---------------------:|-------:|----------:|----------:|---------------:|------------:|
| UNCONDITIONAL (every day, reference only)                |           1     |     2482 |        1.5362 |      0.836 |            0.084 |              -138.71 |   1.25 |     0.687 |     2.385 |          2.184 |         497 |
| BASELINE (live gate: not-GEXq1 AND term-not-inverted)    |           0.777 |     1928 |        1.8781 |      0.861 |            0.025 |              -111.15 |   1.69 |     1.076 |     2.704 |          3.204 |         388 |
| PROPOSED (live gate AND NOT new-252d-SOXX/SPY-low, lag1) |           0.772 |     1916 |        1.8786 |      0.862 |            0.022 |              -111.15 |   1.68 |     1.076 |     2.716 |          3.229 |         380 |

## Pass checks (PROPOSED vs BASELINE)

- a_sharpe_improves: FAIL
- b_worst_month_not_worse: PASS
- c_both_halves_positive: PASS
- d_nw_t_ge_2: FAIL
- e_holdout_positive: PASS

**VERDICT: done_fail (backtest stage)**

At least one criterion fails: excluding new-252d-SOXX/SPY-low event days does not reliably improve on the vol book's existing GEX/term gate once realistic out-of-sample construction and a held-out window are applied. This matches the established pattern in this program (implied_correlation_dispersion, dollar_regime_fx): a real hypothesis-stage vol-regime finding that does not translate into incremental value because the live GEX/term gate already captures most of the same stress days, and/or the event is too rare (n=36) to move the aggregate statistics. Close this candidate as done_fail at the backtest stage.
