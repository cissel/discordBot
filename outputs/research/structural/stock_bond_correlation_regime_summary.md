# SPY-TLT rolling correlation regime vs SPX forward return/vol

n=2640 trading days, 2016-04-05 to 2026-10-02 (Alpaca feed=sip TLT, sample limited to 2016+ since that is this account's sip history start for this ETF, same limitation as factor_style_rotation_study.py / credit_equity_leadership_study.py). corr63 positive-regime fraction = 0.354. See script docstring for pre-registered H1-H4.

Result: 0 PASS, 1 PARTIAL, 23 FAIL out of 24 cells (24 had a computable NW t-stat, Bonferroni m=24).

Best cell by |NW t|: H1_regime63_positive_fwd63excess (family H1_regime), n=934, NW t=+2.15, bonf_p=0.763, sign_agree=True, verdict=PARTIAL.

| hyp                                 | family           |    n |         mean |      nw_t |      mean_H1 |      mean_H2 |        t_H1 |       t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:------------------------------------|:-----------------|-----:|-------------:|----------:|-------------:|-------------:|------------:|-----------:|:-------------|----------:|---------:|:----------|
| H1_regime63_positive_fwd21excess    | H1_regime        |  934 |  0.00329162  |  0.748054 |  0.0110722   |  0.00213364  |   1.69908   |  0.432677  | True         | 0.454428  | 1        | FAIL      |
| H1_regime63_positive_fwd63excess    | H1_regime        |  934 |  0.016524    |  2.14701  |  0.0256567   |  0.0150907   |   9.00479   |  1.70973   | True         | 0.0317927 | 0.763026 | PARTIAL   |
| H1_regime63_positive_fwd21_rvexcess | H1_regime        |  934 | -0.00392194  | -0.450823 | -0.0423321   |  0.0017947   |  -7.39298   |  0.186097  | False        | 0.652117  | 1        | FAIL      |
| H1_regime63_negative_fwd21excess    | H1_regime        | 1706 | -0.0018021   | -0.457748 |  0.00056874  | -0.00740887  |   0.115672  | -1.19863   | False        | 0.647133  | 1        | FAIL      |
| H1_regime63_negative_fwd63excess    | H1_regime        | 1706 | -0.00863974  | -0.8838   |  0.00263931  | -0.0353135   |   0.234501  | -2.24211   | False        | 0.376804  | 1        | FAIL      |
| H1_regime63_negative_fwd21_rvexcess | H1_regime        | 1706 |  0.00214718  |  0.179713 | -0.00115522  |  0.009957    |  -0.0715952 |  0.796181  | False        | 0.857378  | 1        | FAIL      |
| H2_corr63_q1_lowest_fwd21excess     | H2_magnitude     |  528 |  0.00392558  |  0.417953 |  0.00563936  | -0.033703    |   0.58273   | -8.89837   | False        | 0.675981  | 1        | FAIL      |
| H2_corr63_q1_lowest_fwd21_rvexcess  | H2_magnitude     |  528 |  0.0221643   |  0.67963  |  0.0239307   | -0.0166196   |   0.701936  | -1.38801   | False        | 0.496739  | 1        | FAIL      |
| H2_corr63_q2_fwd21excess            | H2_magnitude     |  528 | -0.00148458  | -0.298608 | -0.00128107  | -0.00208296  |  -0.262525  | -0.156063  | True         | 0.765239  | 1        | FAIL      |
| H2_corr63_q2_fwd21_rvexcess         | H2_magnitude     |  528 | -0.018815    | -1.61127  | -0.0297565   |  0.0133561   |  -2.21568   |  0.7322    | False        | 0.10712   | 1        | FAIL      |
| H2_corr63_q3_fwd21excess            | H2_magnitude     |  528 | -0.00670471  | -1.1853   | -0.00568879  | -0.00781738  |  -0.861956  | -0.8382    | True         | 0.2359    | 1        | FAIL      |
| H2_corr63_q3_fwd21_rvexcess         | H2_magnitude     |  528 | -0.0046868   | -0.402311 | -0.00526252  | -0.00405625  |  -0.334725  | -0.233407  | True         | 0.687455  | 1        | FAIL      |
| H2_corr63_q4_fwd21excess            | H2_magnitude     |  528 |  0.000771705 |  0.127981 |  0.00712032  | -0.000729959 |   1.0742    | -0.10081   | False        | 0.898164  | 1        | FAIL      |
| H2_corr63_q4_fwd21_rvexcess         | H2_magnitude     |  528 |  0.014155    |  0.961946 | -0.0307868   |  0.0247853   |  -2.60722   |  1.44169   | False        | 0.336077  | 1        | FAIL      |
| H2_corr63_q5_highest_fwd21excess    | H2_magnitude     |  528 |  0.003492    |  0.646727 |  0.0120333   |  0.00271551  |   3.97223   |  0.465888  | True         | 0.517809  | 1        | FAIL      |
| H2_corr63_q5_highest_fwd21_rvexcess | H2_magnitude     |  528 | -0.0128175   | -1.62827  | -0.0524162   | -0.00921757  | -14.7429    | -1.09251   | True         | 0.103467  | 1        | FAIL      |
| H3_flipToPositive_fwd21excess       | H3_transition    |   23 | -0.00636914  | -0.885833 |  0.00935341  | -0.0119183   | nan         | -1.02133   | False        | 0.375707  | 1        | FAIL      |
| H3_flipToPositive_fwd21_rvexcess    | H3_transition    |   23 |  0.0177229   |  1.27219  | -0.0342191   |  0.0360553   | nan         |  1.71981   | False        | 0.203305  | 1        | FAIL      |
| H3_flipToNegative_fwd21excess       | H3_transition    |   22 | -0.00298527  | -0.70839  |  0.015784    | -0.00850564  | nan         | -1.44099   | False        | 0.478703  | 1        | FAIL      |
| H3_flipToNegative_fwd21_rvexcess    | H3_transition    |   22 |  0.0172367   |  1.2448   | -0.0460243   |  0.0358428   | nan         |  4.42976   | False        | 0.213205  | 1        | FAIL      |
| H4_regime21_positive_fwd21excess    | H4_window_robust | 1049 | -0.00107763  | -0.255925 | -0.00417532  | -0.000202856 |  -0.703169  | -0.0395204 | True         | 0.798009  | 1        | FAIL      |
| H4_regime21_positive_fwd21_rvexcess | H4_window_robust | 1049 | -0.00712334  | -0.945356 | -0.0300836   | -0.00063946  |  -2.56157   | -0.0725887 | True         | 0.344477  | 1        | FAIL      |
| H4_regime21_negative_fwd21excess    | H4_window_robust | 1591 |  0.000710519 |  0.178933 |  0.0027421   | -0.00369664  |   0.519249  | -0.726316  | False        | 0.857991  | 1        | FAIL      |
| H4_regime21_negative_fwd21_rvexcess | H4_window_robust | 1591 |  0.00469666  |  0.367382 |  0.000405889 |  0.0140047   |   0.0232403 |  0.989682  | True         | 0.713334  | 1        | FAIL      |

OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - treat as noise. Not moved to backtest_strategy stage.
