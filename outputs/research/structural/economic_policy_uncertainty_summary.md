# Economic Policy Uncertainty (EPU) index vs SPX forward returns/vol

n=3876 trading days, 2011-05-02 to 2026-09-29. FRED USEPUINDXD (Baker-Bloom-Davis daily EPU), 21d-smoothed, merged onto the SPX calendar. Horizon-matched NW lags applied (20 for fwd21, 62 for fwd63, per the 2026-10-30 fix). See script docstring for pre-registered H1-H4.

Result: 0 PASS, 4 PARTIAL, 17 FAIL out of 21 cells (21 had a computable NW t-stat, Bonferroni m=21).

Best cell by |NW t|: H1_epuLevel_q5_highest_fwd63excess (family H1_level), n=775, NW t=+2.70, bonf_p=0.148, sign_agree=True, verdict=PARTIAL.

| hyp                                | family    |   n |         mean |       nw_t |      mean_H1 |      mean_H2 |      t_H1 |       t_H2 | sign_agree   |      raw_p |   bonf_p | verdict   |
|:-----------------------------------|:----------|----:|-------------:|-----------:|-------------:|-------------:|----------:|-----------:|:-------------|-----------:|---------:|:----------|
| H1_epuLevel_q1_lowest_fwd21excess  | H1_level  | 777 | -0.0079535   | -2.06679   | -0.00784525  | -0.00971447  | -1.94371  | -0.895787  | True         | 0.0387541  | 0.813836 | PARTIAL   |
| H1_epuLevel_q1_lowest_fwd63excess  | H1_level  | 777 | -0.0156909   | -1.83435   | -0.0150934   | -0.025411    | -1.67924  | -7.87722   | True         | 0.0666021  | 1        | FAIL      |
| H1_epuLevel_q2_fwd21excess         | H1_level  | 774 | -0.00748844  | -1.61199   | -0.0039122   | -0.0147248   | -1.09798  | -1.24518   | True         | 0.106963   | 1        | FAIL      |
| H1_epuLevel_q2_fwd63excess         | H1_level  | 774 | -0.0114375   | -1.36206   | -0.0148006   | -0.00463239  | -1.38483  | -0.342205  | True         | 0.17318    | 1        | FAIL      |
| H1_epuLevel_q3_fwd21excess         | H1_level  | 775 |  0.000699097 |  0.16509   | -0.00100766  |  0.00169732  | -0.215081 |  0.279299  | False        | 0.868873   | 1        | FAIL      |
| H1_epuLevel_q3_fwd63excess         | H1_level  | 775 | -0.00483883  | -0.523329  | -0.00551255  | -0.00444479  | -0.450757 | -0.352795  | True         | 0.600746   | 1        | FAIL      |
| H1_epuLevel_q4_fwd21excess         | H1_level  | 775 |  0.00349425  |  0.712556  |  0.00885017  | -9.55918e-05 |  1.4704   | -0.0138036 | False        | 0.476121   | 1        | FAIL      |
| H1_epuLevel_q4_fwd63excess         | H1_level  | 775 |  0.000802426 |  0.0634754 |  0.0189025   | -0.0113293   |  1.89987  | -0.608938  | False        | 0.949388   | 1        | FAIL      |
| H1_epuLevel_q5_highest_fwd21excess | H1_level  | 775 |  0.0112595   |  2.11323   |  0.00854062  |  0.0116212   |  0.840435 |  1.97984   | True         | 0.0345813  | 0.726207 | PARTIAL   |
| H1_epuLevel_q5_highest_fwd63excess | H1_level  | 775 |  0.0329777   |  2.69512   |  0.0329492   |  0.0329817   |  4.20742  |  2.38789   | True         | 0.00703636 | 0.147763 | PARTIAL   |
| H2_epuChg_q1_lowest_fwd21excess    | H2_change | 771 |  7.41767e-05 |  0.0182218 |  0.00162401  | -0.000746867 |  0.306911 | -0.134     | False        | 0.985462   | 1        | FAIL      |
| H2_epuChg_q1_lowest_fwd63excess    | H2_change | 771 |  0.00748313  |  1.06007   | -0.00471885  |  0.0142423   | -0.379534 |  1.9664    | False        | 0.289113   | 1        | FAIL      |
| H2_epuChg_q2_fwd21excess           | H2_change | 771 | -0.00703185  | -2.0505    | -0.00780991  | -0.00614818  | -1.94692  | -1.08129   | True         | 0.0403157  | 0.84663  | PARTIAL   |
| H2_epuChg_q2_fwd63excess           | H2_change | 771 | -0.00830197  | -1.23361   | -0.0147919   | -0.000848539 | -1.65066  | -0.0850255 | True         | 0.217348   | 1        | FAIL      |
| H2_epuChg_q3_fwd21excess           | H2_change | 771 | -0.00312111  | -1.15156   | -0.00534826  |  0.00108295  | -1.54269  |  0.260545  | False        | 0.249504   | 1        | FAIL      |
| H2_epuChg_q3_fwd63excess           | H2_change | 771 | -0.0102341   | -1.44969   | -0.013904    | -0.00322801  | -1.62462  | -0.273197  | True         | 0.147144   | 1        | FAIL      |
| H2_epuChg_q4_fwd21excess           | H2_change | 771 |  0.00164118  |  0.506461  | -0.000679035 |  0.00499996  | -0.178055 |  0.876646  | False        | 0.612533   | 1        | FAIL      |
| H2_epuChg_q4_fwd63excess           | H2_change | 771 |  0.000313504 |  0.0505968 |  0.0030047   | -0.00360722  |  0.503148 | -0.297402  | False        | 0.959647   | 1        | FAIL      |
| H2_epuChg_q5_highest_fwd21excess   | H2_change | 771 |  0.00979886  |  1.80643   |  0.00819753  |  0.010712    |  1.09493  |  1.46735   | True         | 0.0708513  | 1        | FAIL      |
| H2_epuChg_q5_highest_fwd63excess   | H2_change | 771 |  0.0151452   |  1.37298   |  0.0167016   |  0.0142374   |  1.32799  |  0.903274  | True         | 0.169758   | 1        | FAIL      |
| H4_highestEPU_fwd21rv_excess       | H4_vol    | 775 |  0.0239007   |  1.73537   |  0.0725432   |  0.0174292   |  1.43085  |  1.23741   | True         | 0.0826752  | 1        | FAIL      |

OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - treat as noise. Not moved to backtest_strategy stage.
