# S&P 500 "Fed Model" Equity Risk Premium (earnings yield - DGS10) vs SPX forward returns/vol

n=183 monthly observations, reference months 2011-05-01 to 2026-07-01, signal (1-month-lag proxy publication) dates 2011-06-01 to 2026-08-01. Limited to 2011-05+ by spy_gex_daily.csv price history start. See script docstring for pre-registered H1-H3.

Result: 0 PASS, 0 PARTIAL, 22 FAIL out of 22 cells (22 had a computable NW t-stat, Bonferroni m=22).

Best cell by |NW t|: H2_chg6_q2_fwd1m (family H2_momentum), n=35, NW t=-1.73, bonf_p=1, sign_agree=True, verdict=FAIL.

| hyp                                | family      |   n |         mean |        nw_t |       mean_H1 |      mean_H2 |        t_H1 |        t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:-----------------------------------|:------------|----:|-------------:|------------:|--------------:|-------------:|------------:|------------:|:-------------|----------:|---------:|:----------|
| H1_level_q1_lowest_expensive_fwd1m | H1_level    |  37 |  0.00436844  |  0.710208   | nan           |  0.00436844  | nan         |   0.710208  | False        | 0.477575  |        1 | FAIL      |
| H1_level_q1_lowest_expensive_fwd3m | H1_level    |  37 |  0.0105818   |  0.806442   | nan           |  0.0105818   | nan         |   0.806442  | False        | 0.419988  |        1 | FAIL      |
| H1_level_q2_fwd1m                  | H1_level    |  37 | -0.00165907  | -0.315878   |  -0.00886759  |  0.00594993  |  -1.07249   |   1.00012   | False        | 0.752095  |        1 | FAIL      |
| H1_level_q2_fwd3m                  | H1_level    |  37 | -0.00144066  | -0.132736   |  -0.0211847   |  0.0194003   |  -1.36797   |   2.06962   | False        | 0.894402  |        1 | FAIL      |
| H1_level_q3_fwd1m                  | H1_level    |  36 | -0.00845636  | -1.13031    |  -0.0115848   | -0.00532789  |  -1.65816   |  -0.409472  | True         | 0.258346  |        1 | FAIL      |
| H1_level_q3_fwd3m                  | H1_level    |  36 | -0.00812072  | -0.733291   |  -0.0137318   | -0.00250964  |  -1.01548   |  -0.152639  | True         | 0.463381  |        1 | FAIL      |
| H1_level_q4_fwd1m                  | H1_level    |  36 |  4.0027e-05  |  0.00857457 |   0.00492858  | -0.00764199  |   0.876828  |  -1.00666   | False        | 0.993159  |        1 | FAIL      |
| H1_level_q4_fwd3m                  | H1_level    |  36 | -0.0169545   | -1.43403    |   0.00552381  | -0.0522776   |   0.820565  |  -2.43075   | False        | 0.151563  |        1 | FAIL      |
| H1_level_q5_highest_cheap_fwd1m    | H1_level    |  37 |  0.00547949  |  0.716417   |  -0.00109127  |  0.0475324   |  -0.157338  | nan         | False        | 0.473734  |        1 | FAIL      |
| H1_level_q5_highest_cheap_fwd3m    | H1_level    |  37 |  0.0152564   |  1.01105    |   0.00070974  |  0.108355    |   0.054421  | nan         | True         | 0.311994  |        1 | FAIL      |
| H2_chg6_q1_shrinking_most_fwd1m    | H2_momentum |  38 | -0.000656229 | -0.0956864  |  -0.00753569  |  0.00622323  |  -0.81364   |   0.642756  | False        | 0.92377   |        1 | FAIL      |
| H2_chg6_q1_shrinking_most_fwd3m    | H2_momentum |  38 |  0.011859    |  1.2349     |   0.00115137  |  0.0225666   |   0.0982608 |   1.56741   | True         | 0.216868  |        1 | FAIL      |
| H2_chg6_q2_fwd1m                   | H2_momentum |  35 | -0.011933    | -1.72513    |  -0.00467889  | -0.0180418   |  -0.514231  |  -1.83638   | True         | 0.0845034 |        1 | FAIL      |
| H2_chg6_q2_fwd3m                   | H2_momentum |  35 | -0.010641    | -1.01303    |  -0.0229637   | -0.000263883 |  -1.47054   |  -0.0208242 | True         | 0.311047  |        1 | FAIL      |
| H2_chg6_q3_fwd1m                   | H2_momentum |  37 |  0.000570822 |  0.112924   |   0.00306683  | -0.00308998  |   0.640995  |  -0.302011  | False        | 0.910091  |        1 | FAIL      |
| H2_chg6_q3_fwd3m                   | H2_momentum |  37 | -0.0105779   | -1.30283    |  -0.00743398  | -0.015189    |  -1.07066   |  -0.903704  | True         | 0.192633  |        1 | FAIL      |
| H2_chg6_q4_fwd1m                   | H2_momentum |  36 |  0.00112708  |  0.168233   |  -0.00748086  |  0.0146539   |  -0.835553  |   1.23345   | False        | 0.8664    |        1 | FAIL      |
| H2_chg6_q4_fwd3m                   | H2_momentum |  36 | -0.00821421  | -0.631022   |  -0.0130364   | -0.000636564 |  -0.765513  |  -0.0258196 | True         | 0.528026  |        1 | FAIL      |
| H2_chg6_q5_widening_most_fwd1m     | H2_momentum |  37 |  0.0102945   |  1.52893    |   0.000970503 |  0.01477     |   0.0735782 |   1.96665   | True         | 0.126283  |        1 | FAIL      |
| H2_chg6_q5_widening_most_fwd3m     | H2_momentum |  37 |  0.0164564   |  1.52869    |   0.0242038   |  0.0127377   |   1.38204   |   0.976206  | True         | 0.126341  |        1 | FAIL      |
| H3_extreme_expensive_fwd3m_ret     | H3_extreme  |  37 | -0.00194861  | -0.155544   |  -0.0226067   |  0.00570253  |  -1.62235   |   0.355259  | False        | 0.876392  |        1 | FAIL      |
| H3_extreme_expensive_fwd3m_rv      | H3_extreme  |  37 | -0.0082748   | -0.671943   |  -0.0207068   | -0.00367034  |  -1.52575   |  -0.233911  | True         | 0.50162   |        1 | FAIL      |


OVERALL VERDICT: FAIL. No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves sign agreement). Neither the static ERP level test, the 6-month ERP-change momentum test, nor the extreme z-score expensive/cheap events show a stable forward-return or forward-vol signature in SPX 2011-2026 at monthly sampling. Consistent with the Fed Model's own contested literature (Asness 2003 and others argue it breaks down as a pure level predictor post-2008) and with this program's broader pattern that monthly-frequency macro/valuation regime variables are underpowered against this repo's Bonferroni-corrected discipline (margin_debt_leverage_cycle, consumer_sentiment_extremes both showed the same thing).
