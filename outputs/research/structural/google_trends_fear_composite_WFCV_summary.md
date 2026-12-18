# google_trends_fear_composite: strategy-backtest stage (WFCV)

n=3908 days, 2011-05-03 to 2026-11-13 (bounded by google_trends_daily.csv's 2015-01-01 start plus a 250-day expanding-window warmup before any signal is used -- pre-warmup days default to BASELINE exposure). Holdout = final 20% of sample, starting 2023-10-04 (n=782 days), never used to fit anything: the 0.80 top-quintile threshold and the expanding-window rank construction are both fixed choices carried over unchanged from the hypothesis-test / informal-check stage, not tuned on this backtest's data.

Hypothesis-test stage (liquidity_sentiment_study.py H3, re-verified 2026-11-16 after fixing a data-wipe incident in fetchGoogleTrends.py): top-quintile Google-Trends fear-composite z-score (21d z-score of crash/recession/bankruptcy/distress search terms) predicts LOWER, not higher, forward-21d SPX returns -- a continuation/momentum-of-bad-news signal, not the textbook contrarian-panic-buying story. NW t=-4.68, n=1180, survives Bonferroni m=8, both halves agree, not concentrated in any single crisis year, stronger after residualizing out trailing-21d momentum. BASELINE = SPY always long 1.0x. PROPOSED = flat (0.0x) whenever the WALK-FORWARD (expanding-window, zero-lookahead, lagged 1 day) percentile rank of trends_fear_z21 is >= 0.8 (top quintile), 1.0x otherwise. 0.25bp transaction cost per exposure flip.

| label                                                            |   mean_exposure |   mean_daily_ret |   ann_sharpe |   worst_month_ret |   nw_t |   mean_H1 |   mean_H2 |   mean_holdout |   n_holdout |   total_ret |
|:-----------------------------------------------------------------|----------------:|-----------------:|-------------:|------------------:|-------:|----------:|----------:|---------------:|------------:|------------:|
| BASELINE (SPY always long, 1.0x)                                 |           1     |         0.000498 |        0.729 |           -0.0966 |   3.17 |  0.0004   |  0.000596 |       0.000789 |         782 |      4.5551 |
| PROPOSED (flat on walk-forward top-quintile fear_z21, else 1.0x) |           0.846 |         0.000751 |        1.22  |           -0.071  |   5.64 |  0.000465 |  0.001037 |       0.001079 |         782 |     14.6149 |

High-fear flag active on 601/3908 days (15.4% of sample, after warmup).

## Pass checks (PROPOSED vs BASELINE)

- a_sharpe_improves: PASS
- b_worst_month_not_worse: PASS
- c_both_halves_positive: PASS
- d_nw_t_ge_2: PASS
- e_holdout_positive: PASS

**VERDICT: READY_FOR_JAMES_REVIEW**

All criteria hold. This is a hard stop per protocol: do NOT wire into the live autopilot or vol book. Flag loudly to James in #test-env and await his decision. This would be the first candidate in the whole structural-edge program to clear both the hypothesis-test stage AND the strategy-backtest stage end to end.
