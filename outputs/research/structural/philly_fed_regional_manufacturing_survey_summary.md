# Philadelphia Fed Manufacturing Business Outlook Survey (Current General Activity) vs SPX forward returns/vol

n=184 monthly observations, reference months 2011-05-01 to 2026-08-01, signal (20-calendar-day publication-lag proxy, 3rd-Thursday-of-month release confirmed via web search) dates 2011-05-21 to 2026-08-21. Limited to 2011-05+ by spy_gex_daily.csv price history start. Series id GACDFSA066MSFRBPHI (the queue-cited GACDISA066MSFRBPHI 403s, not a real series - corrected before fetching). See script docstring for pre-registered H1-H4 and the skeptical prior given this program's near-uniform history of monthly survey-based macro FAILs/PARTIALs.

Result: 0 PASS, 1 PARTIAL, 22 FAIL out of 23 cells (23 had a computable NW t-stat, Bonferroni m=23).

Best cell by |NW t|: H1_level_q1_weakest_fwd1m (family H1_level), n=37, NW t=+2.38, bonf_p=0.403, sign_agree=True, verdict=PARTIAL.

| hyp                         | family      |   n |        mean |      nw_t |      mean_H1 |      mean_H2 |        t_H1 |        t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:----------------------------|:------------|----:|------------:|----------:|-------------:|-------------:|------------:|------------:|:-------------|----------:|---------:|:----------|
| H1_level_q1_weakest_fwd1m   | H1_level    |  37 |  0.020051   |  2.37602  |  0.0132978   |  0.023709    |   1.5721    |  1.92922    | True         | 0.0175006 | 0.402514 | PARTIAL   |
| H1_level_q1_weakest_fwd3m   | H1_level    |  37 |  0.0291566  |  1.94     |  0.01721     |  0.0356277   |   0.903562  |  1.74472    | True         | 0.0523792 | 1        | FAIL      |
| H1_level_q2_fwd1m           | H1_level    |  37 |  0.00120515 |  0.256247 |  0.00112501  |  0.00129943  |   0.174163  |  0.190002   | True         | 0.79776   | 1        | FAIL      |
| H1_level_q2_fwd3m           | H1_level    |  37 | -0.00348576 | -0.349012 | -0.000671056 | -0.00679719  |  -0.0603524 | -0.395649   | True         | 0.727081  | 1        | FAIL      |
| H1_level_q3_fwd1m           | H1_level    |  36 | -0.00517398 | -0.662348 | -0.00871508  |  0.000390615 |  -0.756906  |  0.0559965  | False        | 0.507748  | 1        | FAIL      |
| H1_level_q3_fwd3m           | H1_level    |  36 | -0.00248376 | -0.219529 | -0.0194508   |  0.0241788   |  -1.29179   |  5.11587    | False        | 0.826238  | 1        | FAIL      |
| H1_level_q4_fwd1m           | H1_level    |  37 | -0.011877   | -1.97409  | -0.0130951   | -0.010723    |  -1.31864   | -1.38956    | True         | 0.0483718 | 1        | FAIL      |
| H1_level_q4_fwd3m           | H1_level    |  37 | -0.0163847  | -1.40189  | -0.00475695  | -0.0274005   |  -0.610966  | -1.33755    | True         | 0.160947  | 1        | FAIL      |
| H1_level_q5_strongest_fwd1m | H1_level    |  37 | -0.00434499 | -0.383889 | -0.00141198  | -0.00744094  |  -0.282088  | -0.356285   | True         | 0.701061  | 1        | FAIL      |
| H1_level_q5_strongest_fwd3m | H1_level    |  37 | -0.00686952 | -0.557468 | -0.00757049  | -0.0061296   |  -0.537536  | -0.333929   | True         | 0.577208  | 1        | FAIL      |
| H2_mom1_q1_falling_fwd1m    | H2_momentum |  37 |  0.0050313  |  0.550381 |  0.00126391  |  0.00683964  |   0.252367  |  0.515228   | True         | 0.582058  | 1        | FAIL      |
| H2_mom1_q1_falling_fwd3m    | H2_momentum |  37 |  0.0103377  |  0.86483  |  0.0042527   |  0.0132584   |   0.320183  |  0.816287   | True         | 0.387132  | 1        | FAIL      |
| H2_mom1_q2_fwd1m            | H2_momentum |  37 | -0.00411547 | -0.5671   | -0.00658899  | -5.18222e-05 |  -0.767159  | -0.00422172 | True         | 0.570646  | 1        | FAIL      |
| H2_mom1_q2_fwd3m            | H2_momentum |  37 | -0.0085904  | -0.747778 | -0.00813697  | -0.00933531  |  -0.515053  | -0.734253   | True         | 0.454594  | 1        | FAIL      |
| H2_mom1_q3_fwd1m            | H2_momentum |  36 |  0.00774506 |  1.49037  |  0.00202402  |  0.0167353   |   0.319293  |  1.92582    | True         | 0.136128  | 1        | FAIL      |
| H2_mom1_q3_fwd3m            | H2_momentum |  36 |  0.0130904  |  1.29535  |  0.00508918  |  0.0256637   |   0.474837  |  1.323      | True         | 0.195201  | 1        | FAIL      |
| H2_mom1_q4_fwd1m            | H2_momentum |  37 | -0.00175849 | -0.304098 | -0.00553368  |  0.00319645  |  -0.600616  |  0.589322   | False        | 0.761053  | 1        | FAIL      |
| H2_mom1_q4_fwd3m            | H2_momentum |  37 | -0.0126917  | -1.52139  | -0.0122503   | -0.013271    |  -1.29026   | -0.89911    | True         | 0.128161  | 1        | FAIL      |
| H2_mom1_q5_rising_fwd1m     | H2_momentum |  37 | -0.00669307 | -0.574889 | -0.00363158  | -0.00855659  |  -0.383274  | -0.484275   | True         | 0.565366  | 1        | FAIL      |
| H2_mom1_q5_rising_fwd3m     | H2_momentum |  37 | -0.00179214 | -0.155475 | -0.0118329   |  0.00431963  |  -0.636024  |  0.337591   | False        | 0.876447  | 1        | FAIL      |
| H3_contractionCross_fwd3m   | H3_extreme  |  17 |  0.0283449  |  1.66852  |  0.0063619   |  0.0437331   | nan         |  1.50633    | True         | 0.0952129 | 1        | FAIL      |
| H3_expansionCross_fwd3m     | H3_extreme  |  17 | -0.0132603  | -1.36827  | -0.0153271   | -0.0118136   | nan         | -1.00694    | True         | 0.171227  | 1        | FAIL      |
| H4_weakestQuintile_fwd3m_rv | H4_vol      |  37 |  0.00973431 |  0.698705 |  0.0135009   |  0.00769405  |   0.664525  |  0.397127   | True         | 0.484736  | 1        | FAIL      |

OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - treat as noise until an independent holdout or additional data confirms it. Not moved to backtest_strategy stage.
