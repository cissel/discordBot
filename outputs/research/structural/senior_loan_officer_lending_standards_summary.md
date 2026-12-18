# Fed SLOOS net % tightening C&I lending standards (DRTSCILM) vs SPX forward returns/vol

n=61 quarterly observations, SLOOS reference quarters 2011-07-01 to 2026-07-01, no-lookahead signal dates 2011-07-31 to 2026-07-31 (observation_date + 30 calendar days, proxying the Fed's ~3-4 week publication lag after the survey is conducted - see script docstring). **Pre-registered power caveat: quarterly frequency gives only n=61, same recurring limitation as margin_debt/consumer_sentiment/ERP/GDPNow in this program.** 2020 Q1-Q3 COVID-shock survey quarters are excluded in a required robustness check for any cell that mechanically clears Bonferroni.

Result: 0 PASS, 1 PARTIAL, 15 FAIL out of 18 cells (18 had a computable NW t-stat, Bonferroni m=18).

Best cell by |NW t|: H2_qoqchg_q1_fwd63rv (family H2_qoq_change), n=14, NW t=-5.01, bonf_p=9.76e-06, sign_agree=True, verdict=FAIL (fragile - concentrated in 2020+ era / no usable pre-2016 holdout, not credible).

| hyp                   | family        |   n |       nw_t |      bonf_p |      mean_H1 |      mean_H2 | sign_agree   |   nw_t_ex_covid | verdict                                                                               |
|:----------------------|:--------------|----:|-----------:|------------:|-------------:|-------------:|:-------------|----------------:|:--------------------------------------------------------------------------------------|
| H1_level_q1_fwd63ret  | H1_level      |  13 | -1.05605   | 1           |  -0.00566119 |  -0.0311588  | True         |       nan       | FAIL                                                                                  |
| H1_level_q1_fwd63rv   | H1_level      |  13 |  0.166713  | 1           |   0.00300616 |   0.00462199 | True         |       nan       | FAIL                                                                                  |
| H1_level_q2_fwd63ret  | H1_level      |  12 | -0.944216  | 1           |  -0.00917047 | nan          | False        |       nan       | FAIL                                                                                  |
| H1_level_q2_fwd63rv   | H1_level      |  12 | -0.917638  | 1           |  -0.00981064 | nan          | False        |       nan       | FAIL                                                                                  |
| H1_level_q3_fwd63ret  | H1_level      |  12 | -0.309704  | 1           |   0.0160247  |  -0.0141336  | False        |       nan       | FAIL                                                                                  |
| H1_level_q3_fwd63rv   | H1_level      |  12 |  0.210194  | 1           |  -0.0783566  |   0.0545433  | False        |       nan       | FAIL                                                                                  |
| H1_level_q4_fwd63ret  | H1_level      |  12 |  0.0661024 | 1           |  -0.0180885  |   0.0143844  | False        |       nan       | FAIL                                                                                  |
| H1_level_q4_fwd63rv   | H1_level      |  12 | -0.503036  | 1           |  -0.0177254  |  -0.00123432 | True         |       nan       | FAIL                                                                                  |
| H1_level_q5_fwd63ret  | H1_level      |  12 |  1.87711   | 1           | nan          |   0.0270294  | False        |       nan       | FAIL                                                                                  |
| H1_level_q5_fwd63rv   | H1_level      |  12 |  0.229529  | 1           | nan          |   0.00387766 | False        |       nan       | FAIL                                                                                  |
| H2_qoqchg_q1_fwd63ret | H2_qoq_change |  14 |  2.958     | 0.0557361   |   0.00639242 |   0.0394607  | True         |         2.958   | FAIL (fragile - concentrated in 2020+ era / no usable pre-2016 holdout, not credible) |
| H2_qoqchg_q1_fwd63rv  | H2_qoq_change |  14 | -5.01075   | 9.75949e-06 |  -0.0288861  |  -0.028365   | True         |        -5.01075 | FAIL (fragile - concentrated in 2020+ era / no usable pre-2016 holdout, not credible) |
| H2_qoqchg_q3_fwd63ret | H2_qoq_change |  12 |  1.57139   | 1           |   0.00659278 |   0.0254787  | True         |       nan       | FAIL                                                                                  |
| H2_qoqchg_q3_fwd63rv  | H2_qoq_change |  12 | -2.61072   | 0.162635    |  -0.0310317  |  -0.0198418  | True         |        -2.61072 | PARTIAL                                                                               |
| H2_qoqchg_q4_fwd63ret | H2_qoq_change |  12 | -1.02228   | 1           |   0.0134099  |  -0.0310194  | False        |       nan       | FAIL                                                                                  |
| H2_qoqchg_q4_fwd63rv  | H2_qoq_change |  12 | -0.218207  | 1           |  -0.0379875  |   0.0134971  | False        |       nan       | FAIL                                                                                  |
| H2_qoqchg_q5_fwd63ret | H2_qoq_change |  12 | -0.0522875 | 1           |  -0.0252355  |   0.0110196  | False        |       nan       | FAIL                                                                                  |
| H2_qoqchg_q5_fwd63rv  | H2_qoq_change |  12 |  1.67099   | 1           |   0.00583714 |   0.0386188  | True         |       nan       | FAIL                                                                                  |

### Credibility downgrade detail for mechanically-PASSing cells
- `H2_qoqchg_q1_fwd63ret`: 71% of events in the 2020+ era, pre-2016 holdout n=2 (too thin to compute). DOWNGRADED to FAIL/not credible.
- `H2_qoqchg_q1_fwd63rv`: 71% of events in the 2020+ era, pre-2016 holdout n=2 (too thin to compute). DOWNGRADED to FAIL/not credible.


OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni, one half disagrees, or is fragile to the 2020-exclusion robustness check - treat as noise given the severe power limitation here. Not moved to backtest_strategy stage.
