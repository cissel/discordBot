# University of Michigan Consumer Sentiment (UMCSENT) extremes vs SPX forward returns/vol

n=183 monthly observations, reference months 2011-05-01 to 2026-07-01, signal (1-month-lag proxy publication) dates 2011-06-01 to 2026-08-01. Limited to 2011-05+ by spy_gex_daily.csv price history start. See script docstring for pre-registered H1-H3.

Result: 0 PASS, 2 PARTIAL, 22 FAIL out of 24 cells (24 had a computable NW t-stat, Bonferroni m=24).

Best cell by |NW t|: H3_extreme_pessimism_fwd3m_rv (family H3_extreme), n=35, NW t=+2.51, bonf_p=0.291, sign_agree=True, verdict=PARTIAL.

| hyp                            | family      |   n |         mean |       nw_t |      mean_H1 |      mean_H2 |        t_H1 |        t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:-------------------------------|:------------|----:|-------------:|-----------:|-------------:|-------------:|------------:|------------:|:-------------|----------:|---------:|:----------|
| H1_level_q1_lowest_fwd1m       | H1_level    |  37 |  0.00297393  |  0.375559  | -0.00657624  |  0.00446615  | nan         |   0.566449  | False        | 0.707245  | 1        | FAIL      |
| H1_level_q1_lowest_fwd3m       | H1_level    |  37 |  0.013033    |  0.88      |  0.0472653   |  0.00768415  | nan         |   0.460288  | True         | 0.378859  | 1        | FAIL      |
| H1_level_q2_fwd1m              | H1_level    |  37 | -0.00267084  | -0.435845  |  0.00114763  | -0.00389821  | nan         |  -0.524334  | False        | 0.662949  | 1        | FAIL      |
| H1_level_q2_fwd3m              | H1_level    |  37 | -0.0151151   | -1.08925   | -0.0206272   | -0.0133434   | nan         |  -0.805289  | True         | 0.276043  | 1        | FAIL      |
| H1_level_q3_fwd1m              | H1_level    |  37 |  0.00799121  |  1.74574   |  0.00423931  |  0.0149178   |   0.725109  |   2.04481   | True         | 0.0808555 | 1        | FAIL      |
| H1_level_q3_fwd3m              | H1_level    |  37 |  0.0196569   |  2.40438   |  0.00778634  |  0.0415717   |   0.86342   |   3.74011   | True         | 0.0161999 | 0.388797 | PARTIAL   |
| H1_level_q4_fwd1m              | H1_level    |  35 | -0.00061022  | -0.0864125 | -0.00828955  |  0.0253075   |  -1.26543   | nan         | False        | 0.931139  | 1        | FAIL      |
| H1_level_q4_fwd3m              | H1_level    |  35 |  0.00329152  |  0.296926  | -0.00810616  |  0.0417587   |  -0.93286   | nan         | False        | 0.766523  | 1        | FAIL      |
| H1_level_q5_highest_fwd1m      | H1_level    |  37 | -0.00771706  | -1.15452   | -0.00611062  | -0.0115141   |  -0.966126  |  -0.626151  | True         | 0.248288  | 1        | FAIL      |
| H1_level_q5_highest_fwd3m      | H1_level    |  37 | -0.0206883   | -1.68241   | -0.020159    | -0.0219395   |  -1.62315   |  -0.737957  | True         | 0.092489  | 1        | FAIL      |
| H2_chg6_q1_falling_most_fwd1m  | H2_momentum |  37 |  0.00237401  |  0.324874  | -0.00437171  |  0.00367964  | nan         |   0.502466  | False        | 0.745276  | 1        | FAIL      |
| H2_chg6_q1_falling_most_fwd3m  | H2_momentum |  37 |  0.00512134  |  0.311736  |  0.0408169   | -0.00178749  | nan         |  -0.0971693 | False        | 0.755241  | 1        | FAIL      |
| H2_chg6_q2_fwd1m               | H2_momentum |  37 | -0.00128902  | -0.19383   | -0.00600336  |  0.00425727  |  -0.815672  |   0.374926  | False        | 0.846309  | 1        | FAIL      |
| H2_chg6_q2_fwd3m               | H2_momentum |  37 |  0.00794506  |  0.783399  | -0.00851691  |  0.0273121   |  -0.752389  |   2.02957   | False        | 0.433393  | 1        | FAIL      |
| H2_chg6_q3_fwd1m               | H2_momentum |  36 | -0.00311513  | -0.559146  | -0.00527539  |  0.00179457  |  -0.745304  |   0.158208  | False        | 0.576062  | 1        | FAIL      |
| H2_chg6_q3_fwd3m               | H2_momentum |  36 | -0.0126831   | -1.02387   | -0.00937977  | -0.0201906   |  -0.871572  |  -0.621076  | True         | 0.305896  | 1        | FAIL      |
| H2_chg6_q4_fwd1m               | H2_momentum |  36 |  0.00206927  |  0.428225  | -7.25743e-05 |  0.00474656  |  -0.0149659 |   0.547084  | False        | 0.668487  | 1        | FAIL      |
| H2_chg6_q4_fwd3m               | H2_momentum |  36 |  0.000680938 |  0.0774264 | -0.00840823  |  0.0120424   |  -0.736407  |   0.9617    | False        | 0.938284  | 1        | FAIL      |
| H2_chg6_q5_rising_most_fwd1m   | H2_momentum |  37 | -6.74019e-05 | -0.0117891 | -0.00119347  |  0.00125738  |  -0.237839  |   0.114519  | False        | 0.990594  | 1        | FAIL      |
| H2_chg6_q5_rising_most_fwd3m   | H2_momentum |  37 | -0.00138864  | -0.159947  | -0.00886754  |  0.00741007  |  -1.17004   |   0.478797  | False        | 0.872923  | 1        | FAIL      |
| H3_extreme_pessimism_fwd3m_ret | H3_extreme  |  35 |  0.00492312  |  0.266879  |  0.0108182   |  0.00474973  | nan         |   0.250779  | True         | 0.789563  | 1        | FAIL      |
| H3_extreme_pessimism_fwd3m_rv  | H3_extreme  |  35 |  0.0380953   |  2.50835   |  0.145538    |  0.0349352   | nan         |   2.36824   | True         | 0.0121295 | 0.291108 | PARTIAL   |
| H3_extreme_euphoria_fwd3m_ret  | H3_extreme  |  20 | -0.00708143  | -0.772906  | -0.00750533  |  0.000972694 |  -0.786187  | nan         | False        | 0.439578  | 1        | FAIL      |
| H3_extreme_euphoria_fwd3m_rv   | H3_extreme  |  20 | -0.00898058  | -0.365588  | -0.0331592   |  0.450414    |  -3.45313   | nan         | False        | 0.714673  | 1        | FAIL      |


OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - treat as noise until an independent holdout or additional data confirms it. Not moved to backtest_strategy stage.
