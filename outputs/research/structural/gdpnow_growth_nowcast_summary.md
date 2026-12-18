# Atlanta Fed GDPNow real-time GDP growth nowcast vs SPX forward returns/vol

n=60 quarterly observations, GDPNow reference quarters 2011-07-01 to 2026-04-01, no-lookahead signal dates 2011-10-30 to 2026-07-30 (quarter_end + 30 calendar days, proxying BEA advance-release timing - see script docstring; using FRED's observation_date directly would be a severe lookahead since that value is already the LAST nowcast for the quarter). **Pre-registered power caveat: quarterly frequency gives only n=60, the thinnest regular-frequency sample in this program.** 2020 Q2/Q3 COVID-crash/recovery outliers are excluded in a required robustness check for any cell that mechanically clears Bonferroni.

Result: 0 PASS, 1 PARTIAL, 17 FAIL out of 18 cells (18 had a computable NW t-stat, Bonferroni m=18).

Best cell by |NW t|: H2_qoqchg_q4_fwd63rv (family H2_qoq_change), n=12, NW t=-2.73, bonf_p=0.114, sign_agree=True, verdict=PARTIAL.

| hyp                   | family        |   n |       nw_t |   bonf_p |      mean_H1 |     mean_H2 | sign_agree   |   nw_t_ex_covid | verdict   |
|:----------------------|:--------------|----:|-----------:|---------:|-------------:|------------:|:-------------|----------------:|:----------|
| H1_level_q1_fwd63ret  | H1_level      |  12 | -0.0479131 | 1        |  0.000814031 | -0.00205061 | False        |       nan       | FAIL      |
| H1_level_q1_fwd63rv   | H1_level      |  12 |  0.215841  | 1        | -0.0457976   |  0.0550451  | False        |       nan       | FAIL      |
| H1_level_q2_fwd63ret  | H1_level      |  12 | -0.491166  | 1        | -0.00541601  | -0.00537925 | True         |       nan       | FAIL      |
| H1_level_q2_fwd63rv   | H1_level      |  12 |  0.430662  | 1        | -0.0233677   |  0.0539941  | False        |       nan       | FAIL      |
| H1_level_q3_fwd63ret  | H1_level      |  12 | -1.10413   | 1        | -0.00722094  | -0.0278326  | True         |       nan       | FAIL      |
| H1_level_q3_fwd63rv   | H1_level      |  12 | -0.311739  | 1        | -0.0192831   |  0.00802548 | False        |       nan       | FAIL      |
| H1_level_q4_fwd63ret  | H1_level      |  12 |  0.955723  | 1        |  0.00189303  |  0.017107   | True         |       nan       | FAIL      |
| H1_level_q4_fwd63rv   | H1_level      |  12 | -0.712965  | 1        | -0.0180312   | -0.00246188 | True         |       nan       | FAIL      |
| H1_level_q5_fwd63ret  | H1_level      |  12 |  0.817887  | 1        | -0.0128328   |  0.0312839  | False        |       nan       | FAIL      |
| H1_level_q5_fwd63rv   | H1_level      |  12 | -0.126539  | 1        |  0.00198593  | -0.00319307 | False        |       nan       | FAIL      |
| H2_qoqchg_q1_fwd63ret | H2_qoq_change |  12 |  0.864133  | 1        | -0.00573721  |  0.0177066  | False        |       nan       | FAIL      |
| H2_qoqchg_q1_fwd63rv  | H2_qoq_change |  12 | -0.13859   | 1        | -0.056291    |  0.0244398  | False        |       nan       | FAIL      |
| H2_qoqchg_q2_fwd63ret | H2_qoq_change |  12 | -1.12241   | 1        | -0.00543507  | -0.0262373  | True         |       nan       | FAIL      |
| H2_qoqchg_q2_fwd63rv  | H2_qoq_change |  12 |  0.377438  | 1        | -0.0193081   |  0.041757   | False        |       nan       | FAIL      |
| H2_qoqchg_q4_fwd63ret | H2_qoq_change |  12 | -1.64157   | 1        | -0.0187674   | -0.0211082  | True         |       nan       | FAIL      |
| H2_qoqchg_q4_fwd63rv  | H2_qoq_change |  12 | -2.73092   | 0.113685 | -0.0274609   | -0.0175521  | True         |        -2.73092 | PARTIAL   |
| H2_qoqchg_q5_fwd63ret | H2_qoq_change |  12 |  0.897513  | 1        | -0.00646671  |  0.0430675  | False        |       nan       | FAIL      |
| H2_qoqchg_q5_fwd63rv  | H2_qoq_change |  12 | -0.123695  | 1        | -0.0143293   |  0.0159174  | False        |       nan       | FAIL      |


OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni, one half disagrees, or is fragile to the 2020-exclusion robustness check - treat as noise given the severe power limitation here. Not moved to backtest_strategy stage.
