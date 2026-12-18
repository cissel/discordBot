# Bitcoin weekend/overnight return lead-lag vs SPX

n=600 weekend observations, 2014-12-05 to 2026-12-04 (FRED CBBTCUSD, confirmed to cover weekends/holidays unlike every other series in this program -- see fetchBitcoinWeekendLeadlag.py diagnostic output). See script docstring for pre-registered H1-H5 and the lookahead-discipline rationale (Friday-to-SUNDAY, not Monday).

Result: 0 PASS, 0 PARTIAL, 21 FAIL out of 21 cells (21 had a computable NW t-stat, Bonferroni m=21).

Best cell by |NW t|: H5_crashWeekend_highCorrRegime_fwd1excess (family H5_corrregime), n=26, NW t=-1.84, bonf_p=1, sign_agree=True, verdict=FAIL.

| hyp                                       | family           |   n |         mean |      nw_t |      mean_H1 |      mean_H2 |        t_H1 |        t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:------------------------------------------|:-----------------|----:|-------------:|----------:|-------------:|-------------:|------------:|------------:|:-------------|----------:|---------:|:----------|
| H1_weekendret_q1_lowest_fwd1excess        | H1_weekend_fwd1  | 120 | -0.00250625  | -1.34157  | -0.00121051  | -0.00375951  |  -0.366661  |  -2.09054   | True         | 0.179737  |        1 | FAIL      |
| H1_weekendret_q2_fwd1excess               | H1_weekend_fwd1  | 120 |  0.000286915 |  0.376843 | -0.00114709  |  0.00154167  |  -0.95301   |   1.70035   | False        | 0.70629   |        1 | FAIL      |
| H1_weekendret_q3_fwd1excess               | H1_weekend_fwd1  | 120 |  0.000149347 |  0.153673 |  0.000312793 |  1.10461e-05 |   0.17604   |   0.0110015 | True         | 0.877868  |        1 | FAIL      |
| H1_weekendret_q4_fwd1excess               | H1_weekend_fwd1  | 120 |  0.00115139  |  1.58805  |  0.000254714 |  0.00196266  |   0.210645  |   2.3885    | True         | 0.112275  |        1 | FAIL      |
| H1_weekendret_q5_highest_fwd1excess       | H1_weekend_fwd1  | 120 |  0.000918603 |  0.930528 | -0.000184703 |  0.00263225  |  -0.151741  |   1.64597   | False        | 0.352098  |        1 | FAIL      |
| H2_weekendret_q1_lowest_fwd5excess        | H2_weekend_fwd5  | 120 | -0.0020769   | -0.809543 | -0.00210149  | -0.00205311  |  -0.527087  |  -0.631548  | True         | 0.418203  |        1 | FAIL      |
| H2_weekendret_q2_fwd5excess               | H2_weekend_fwd5  | 120 |  0.000824819 |  0.482032 | -0.000617489 |  0.00208684  |  -0.25788   |   0.869925  | False        | 0.629783  |        1 | FAIL      |
| H2_weekendret_q3_fwd5excess               | H2_weekend_fwd5  | 120 | -0.000253135 | -0.110521 |  0.00288903  | -0.00291189  |   0.852806  |  -0.96095   | False        | 0.911996  |        1 | FAIL      |
| H2_weekendret_q4_fwd5excess               | H2_weekend_fwd5  | 120 |  0.00219899  |  1.3305   |  0.00166267  |  0.00268424  |   0.718338  |   1.14893   | True         | 0.183355  |        1 | FAIL      |
| H2_weekendret_q5_highest_fwd5excess       | H2_weekend_fwd5  | 120 | -0.000699611 | -0.363256 | -0.00124646  |  0.000168212 |  -0.499417  |   0.0554839 | False        | 0.716414  |        1 | FAIL      |
| H3_weekmom_q1_lowest_fwd5excess           | H3_momentum_fwd5 | 120 | -0.00448129  | -1.76068  | -0.00766111  | -0.00113699  |  -2.00432   |  -0.35495   | True         | 0.0782918 |        1 | FAIL      |
| H3_weekmom_q2_fwd5excess                  | H3_momentum_fwd5 | 120 |  0.00109815  |  0.569245 |  0.00255876  |  0.00012441  |   0.913133  |   0.0478254 | True         | 0.56919   |        1 | FAIL      |
| H3_weekmom_q3_fwd5excess                  | H3_momentum_fwd5 | 119 | -0.000618346 | -0.416091 | -0.00137989  |  3.61092e-05 |  -0.683501  |   0.0167881 | False        | 0.677344  |        1 | FAIL      |
| H3_weekmom_q4_fwd5excess                  | H3_momentum_fwd5 | 120 |  0.00186121  |  0.939978 |  0.00521243  | -0.00172114  |   1.85572   |  -0.650465  | False        | 0.347229  |        1 | FAIL      |
| H3_weekmom_q5_highest_fwd5excess          | H3_momentum_fwd5 | 120 |  0.00241286  |  1.32819  |  0.00190616  |  0.00319985  |   0.770896  |   1.23196   | True         | 0.184116  |        1 | FAIL      |
| H4_crashWeekend_fwd1excess                | H4_extreme       |  60 | -0.00528929  | -1.54724  | -0.00376576  | -0.00774019  |  -0.721316  |  -2.68135   | True         | 0.121805  |        1 | FAIL      |
| H4_crashWeekend_fwd5excess                | H4_extreme       |  60 | -0.00397141  | -0.904014 | -0.00227824  | -0.00669521  |  -0.375753  |  -1.1051    | True         | 0.365988  |        1 | FAIL      |
| H4_euphoriaWeekend_fwd1excess             | H4_extreme       |  60 |  0.000484879 |  0.416349 | -0.000309406 |  0.00185683  |  -0.188147  |   1.41193   | False        | 0.677155  |        1 | FAIL      |
| H4_euphoriaWeekend_fwd5excess             | H4_extreme       |  60 | -0.00150299  | -0.636355 |  0.00101961  | -0.0060677   |   0.356524  |  -1.58504   | False        | 0.524545  |        1 | FAIL      |
| H5_crashWeekend_highCorrRegime_fwd1excess | H5_corrregime    |  26 | -0.012546    | -1.84001  | -0.0244797   | -0.00814943  | nan         |  -2.50049   | True         | 0.0657667 |        1 | FAIL      |
| H5_crashWeekend_lowCorrRegime_fwd1excess  | H5_corrregime    |  27 | -0.000769525 | -0.319862 |  0.000104697 | -0.0057963   |   0.0411287 | nan         | False        | 0.749073  |        1 | FAIL      |

OVERALL VERDICT: FAIL. No cell clears the pre-registered bar. Neither the weekend-return quintile sort (fwd1 or fwd5), the trailing-week BTC momentum cut, nor extreme crash/euphoria-weekend events show a stable SPX return signature over this sample. The "BTC weekend move telegraphs Monday equities" thesis does not show up as a usable lagged signal.
