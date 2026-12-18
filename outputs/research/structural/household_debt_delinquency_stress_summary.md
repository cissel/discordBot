# NY Fed Household Debt and Credit (Consumer Credit Panel/Equifax) delinquency stress vs SPX forward returns/vol

n=62 quarterly observations, HHDC quarter-end dates 2011-03-31 to 2026-06-30, no-lookahead signal dates 2011-05-15 to 2026-08-14 (quarter_end + 45 calendar days, proxying the NY Fed's observed ~41-45 day publication lag - see script docstring). **Pre-registered power caveat: quarterly frequency gives only n=62, same recurring limitation as margin_debt/consumer_sentiment/SLOOS/GDPNow/buffett_indicator in this program.** Both features z-scored vs their own 40-quarter (10y) trailing mean/std to guard against the cyclical-swing scale confound (2008-2010 GFC spike vs 2015-2019 cyclical lows vs 2022-2026 post-forbearance rise). 2020 Q1-Q3 COVID-shock quarters excluded in a required robustness check for any cell that mechanically clears Bonferroni.

Result: 0 PASS, 0 PARTIAL, 29 FAIL out of 30 cells (30 had a computable NW t-stat, Bonferroni m=30).

Best cell by |NW t|: H1_aggz_q5_fwd63rv (family H1_agg_level), n=11, NW t=-5.15, bonf_p=7.89e-06, sign_agree=True, verdict=FAIL (fragile - concentrated in 2020+ era / no usable pre-2016 holdout, not credible).

| hyp                   | family       |   n |       nw_t |      bonf_p |       mean_H1 |     mean_H2 | sign_agree   |   nw_t_ex_covid | verdict                                                                               |
|:----------------------|:-------------|----:|-----------:|------------:|--------------:|------------:|:-------------|----------------:|:--------------------------------------------------------------------------------------|
| H1_aggz_q1_fwd63ret   | H1_agg_level |  11 | -1.37271   | 1           |  -0.0216273   | -0.0188382  | True         |        nan      | FAIL                                                                                  |
| H1_aggz_q1_fwd63rv    | H1_agg_level |  11 |  1.11813   | 1           |   0.0204178   |  0.024891   | True         |        nan      | FAIL                                                                                  |
| H1_aggz_q2_fwd63ret   | H1_agg_level |  11 |  0.948998  | 1           |  -0.00464912  |  0.0344989  | False        |        nan      | FAIL                                                                                  |
| H1_aggz_q2_fwd63rv    | H1_agg_level |  11 | -1.93206   | 1           |  -0.0306508   | -0.0270545  | True         |        nan      | FAIL                                                                                  |
| H1_aggz_q3_fwd63ret   | H1_agg_level |  11 |  0.323868  | 1           |   0.0103716   | -0.00178075 | False        |        nan      | FAIL                                                                                  |
| H1_aggz_q3_fwd63rv    | H1_agg_level |  11 |  0.47671   | 1           |  -0.0359031   |  0.0895271  | False        |        nan      | FAIL                                                                                  |
| H1_aggz_q4_fwd63ret   | H1_agg_level |  11 | -0.240478  | 1           |  -0.0176423   |  0.0294301  | False        |        nan      | FAIL                                                                                  |
| H1_aggz_q4_fwd63rv    | H1_agg_level |  11 |  0.600101  | 1           |  -0.010595    |  0.0696436  | False        |        nan      | FAIL                                                                                  |
| H1_aggz_q5_fwd63ret   | H1_agg_level |  11 |  1.10024   | 1           |   0.00645116  |  0.0119708  | True         |        nan      | FAIL                                                                                  |
| H1_aggz_q5_fwd63rv    | H1_agg_level |  11 | -5.1481    | 7.89418e-06 |  -0.0342239   | -0.0219703  | True         |         -5.1481 | FAIL (fragile - concentrated in 2020+ era / no usable pre-2016 holdout, not credible) |
| H2_aggqoq_q1_fwd63ret | H2_agg_qoq   |  14 | -0.822221  | 1           |  -0.00649391  | -0.00116257 | True         |        nan      | FAIL                                                                                  |
| H2_aggqoq_q1_fwd63rv  | H2_agg_qoq   |  14 | -0.6575    | 1           |  -0.0130713   |  0.00379252 | False        |        nan      | FAIL                                                                                  |
| H2_aggqoq_q2_fwd63ret | H2_agg_qoq   |  11 | -0.0772606 | 1           |  -0.00820434  |  0.0105148  | False        |        nan      | FAIL                                                                                  |
| H2_aggqoq_q2_fwd63rv  | H2_agg_qoq   |  11 |  0.294363  | 1           |   0.0080825   | -0.00043128 | False        |        nan      | FAIL                                                                                  |
| H2_aggqoq_q3_fwd63ret | H2_agg_qoq   |  14 | -0.449304  | 1           |   0.00320331  | -0.0146853  | False        |        nan      | FAIL                                                                                  |
| H2_aggqoq_q3_fwd63rv  | H2_agg_qoq   |  14 | -0.401985  | 1           |  -0.0234313   |  0.0119828  | False        |        nan      | FAIL                                                                                  |
| H2_aggqoq_q4_fwd63ret | H2_agg_qoq   |  10 |  0.0915625 | 1           |  -0.0106608   |  0.0137417  | False        |        nan      | FAIL                                                                                  |
| H2_aggqoq_q4_fwd63rv  | H2_agg_qoq   |  10 | -0.308181  | 1           |  -0.0311727   |  0.0181764  | False        |        nan      | FAIL                                                                                  |
| H2_aggqoq_q5_fwd63ret | H2_agg_qoq   |  13 |  0.871801  | 1           |  -0.0060131   |  0.0134395  | False        |        nan      | FAIL                                                                                  |
| H2_aggqoq_q5_fwd63rv  | H2_agg_qoq   |  13 |  0.489434  | 1           |  -0.0745721   |  0.0247706  | False        |        nan      | FAIL                                                                                  |
| H3_ccz_q1_fwd63ret    | H3_cc_level  |  11 | -0.32368   | 1           |   0.00722402  | -0.0196173  | False        |        nan      | FAIL                                                                                  |
| H3_ccz_q1_fwd63rv     | H3_cc_level  |  11 | -0.354181  | 1           |  -0.0389255   |  0.0294556  | False        |        nan      | FAIL                                                                                  |
| H3_ccz_q2_fwd63ret    | H3_cc_level  |  11 | -1.68368   | 1           |  -0.0189377   | -0.0361729  | True         |        nan      | FAIL                                                                                  |
| H3_ccz_q2_fwd63rv     | H3_cc_level  |  11 |  0.222285  | 1           |  -0.0095174   |  0.0626565  | False        |        nan      | FAIL                                                                                  |
| H3_ccz_q3_fwd63ret    | H3_cc_level  |  11 |  0.556898  | 1           |  -0.000604608 |  0.030532   | False        |        nan      | FAIL                                                                                  |
| H3_ccz_q3_fwd63rv     | H3_cc_level  |  11 | -1.37317   | 1           |  -0.0305608   |  0.00189897 | False        |        nan      | FAIL                                                                                  |
| H3_ccz_q4_fwd63ret    | H3_cc_level  |  11 |  0.258556  | 1           |   0.0105707   |  0.0012998  | True         |        nan      | FAIL                                                                                  |
| H3_ccz_q4_fwd63rv     | H3_cc_level  |  11 |  0.88157   | 1           |  -0.0237266   |  0.0593472  | False        |        nan      | FAIL                                                                                  |
| H3_ccz_q5_fwd63ret    | H3_cc_level  |  11 |  1.88901   | 1           | nan           |  0.0181631  | False        |        nan      | FAIL                                                                                  |
| H3_ccz_q5_fwd63rv     | H3_cc_level  |  11 | -0.479778  | 1           | nan           | -0.00779367 | False        |        nan      | FAIL                                                                                  |

### Credibility downgrade detail for mechanically-PASSing cells
- `H1_aggz_q5_fwd63rv`: 55% of events in the 2020+ era, pre-2016 holdout n=5 (too thin to compute). DOWNGRADED to FAIL/not credible.


OVERALL VERDICT: FAIL. No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves sign agreement). Given the n=62 quarterly ceiling, this FAIL is underpowered evidence, not strong evidence against the household-credit-stress mechanism - treat as "not demonstrated with available data" rather than "disproven", consistent with the program's broader pattern that coincident/lagging macro-credit indicators (jobless claims, SLOOS) do not translate into a short-horizon SPX timing edge. Closed - do not re-propose this exact quarterly operationalization.
