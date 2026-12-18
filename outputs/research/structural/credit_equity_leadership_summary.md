# Credit relative-strength/momentum leadership (HYG/LQD) vs SPX forward returns/vol

n=2449 trading days, 2016-12-30 to 2026-09-29 (Alpaca feed=sip HYG/LQD, sample limited to 2016+ since that is this account's sip history start for these ETFs, same limitation as factor_style_rotation_study.py). See script docstring for pre-registered H1-H4.

Result: 0 PASS, 0 PARTIAL, 29 FAIL out of 29 cells (29 had a computable NW t-stat, Bonferroni m=29).

Best cell by |NW t|: H2_momentum_q1_lowest_fwd63excess (family H2_momentum), n=490, NW t=+1.56, bonf_p=1, sign_agree=True, verdict=FAIL.

| hyp                                | family        |   n |         mean |       nw_t |      mean_H1 |      mean_H2 |       t_H1 |       t_H2 | sign_agree   |    raw_p |   bonf_p | verdict   |
|:-----------------------------------|:--------------|----:|-------------:|-----------:|-------------:|-------------:|-----------:|-----------:|:-------------|---------:|---------:|:----------|
| H1_level_q1_lowest_fwd21excess     | H1_level      | 490 |  0.00761141  |  0.709271  |  0.00702104  |  0.0142531   |  0.604226  |  1.59555   | True         | 0.478156 |        1 | FAIL      |
| H1_level_q1_lowest_fwd63excess     | H1_level      | 490 |  0.0160208   |  0.739859  |  0.0151772   |  0.0255123   |  0.647243  |  3.67312   | True         | 0.459386 |        1 | FAIL      |
| H1_level_q2_fwd21excess            | H1_level      | 490 |  0.00619697  |  1.52857   |  0.00532244  |  0.00687504  |  1.17595   |  1.09697   | True         | 0.126371 |        1 | FAIL      |
| H1_level_q2_fwd63excess            | H1_level      | 490 |  0.0118876   |  1.41847   |  0.0100613   |  0.0133037   |  1.18669   |  1.01943   | True         | 0.156052 |        1 | FAIL      |
| H1_level_q3_fwd21excess            | H1_level      | 489 | -0.00391125  | -0.824018  | -0.0103291   | -0.00052184  | -1.58457   | -0.0839836 | True         | 0.409929 |        1 | FAIL      |
| H1_level_q3_fwd63excess            | H1_level      | 489 | -0.00241275  | -0.280693  | -0.00171304  | -0.00278229  | -0.314456  | -0.213884  | True         | 0.778946 |        1 | FAIL      |
| H1_level_q4_fwd21excess            | H1_level      | 490 | -0.00208605  | -0.440168  | -0.00812697  |  0.00118137  | -1.01313   |  0.202612  | False        | 0.659816 |        1 | FAIL      |
| H1_level_q4_fwd63excess            | H1_level      | 490 | -0.0145665   | -1.08876   | -0.0324535   | -0.00388391  | -1.45452   | -0.265943  | True         | 0.276258 |        1 | FAIL      |
| H1_level_q5_highest_fwd21excess    | H1_level      | 490 | -0.00781906  | -1.0944    |  0.00564606  | -0.0187005   |  1.25218   | -1.63139   | False        | 0.273779 |        1 | FAIL      |
| H1_level_q5_highest_fwd63excess    | H1_level      | 490 | -0.0121229   | -0.818432  |  0.0113699   | -0.0319875   |  1.51522   | -1.26528   | False        | 0.41311  |        1 | FAIL      |
| H2_momentum_q1_lowest_fwd5excess   | H2_momentum   | 490 |  0.00161397  |  0.649809  |  0.000799379 |  0.00273701  |  0.202062  |  1.21372   | True         | 0.515815 |        1 | FAIL      |
| H2_momentum_q1_lowest_fwd21excess  | H2_momentum   | 490 |  0.0018213   |  0.177969  |  0.00353251  | -0.000537856 |  0.210721  | -0.0706305 | False        | 0.858747 |        1 | FAIL      |
| H2_momentum_q1_lowest_fwd63excess  | H2_momentum   | 490 |  0.0178283   |  1.55648   |  0.0170799   |  0.0188602   |  1.05076   |  1.32011   | True         | 0.119595 |        1 | FAIL      |
| H2_momentum_q2_fwd5excess          | H2_momentum   | 490 |  0.000404611 |  0.291678  |  0.00229353  | -0.0019136   |  1.80249   | -0.732316  | False        | 0.770533 |        1 | FAIL      |
| H2_momentum_q2_fwd21excess         | H2_momentum   | 490 | -0.00176911  | -0.418993  |  0.00151671  | -0.00580172  |  0.313059  | -0.820469  | False        | 0.675221 |        1 | FAIL      |
| H2_momentum_q2_fwd63excess         | H2_momentum   | 490 |  0.000604009 |  0.105283  |  0.000151728 |  0.00116676  |  0.0295474 |  0.111087  | True         | 0.916151 |        1 | FAIL      |
| H2_momentum_q3_fwd5excess          | H2_momentum   | 489 | -0.00134421  | -1.13939   | -0.0014801   | -0.00121107  | -0.899239  | -0.716547  | True         | 0.254541 |        1 | FAIL      |
| H2_momentum_q3_fwd21excess         | H2_momentum   | 489 | -0.000692214 | -0.215682  |  0.00236877  | -0.00369123  |  0.492823  | -0.846686  | False        | 0.829236 |        1 | FAIL      |
| H2_momentum_q3_fwd63excess         | H2_momentum   | 489 | -0.000306095 | -0.0475266 |  0.0017953   | -0.00248866  |  0.158487  | -0.279579  | False        | 0.962094 |        1 | FAIL      |
| H2_momentum_q4_fwd5excess          | H2_momentum   | 490 |  0.00066157  |  0.466352  |  0.000383022 |  0.000914105 |  0.204235  |  0.434719  | True         | 0.640964 |        1 | FAIL      |
| H2_momentum_q4_fwd21excess         | H2_momentum   | 490 |  0.00207548  |  0.447624  | -0.000950511 |  0.00481889  | -0.151682  |  0.709579  | False        | 0.654425 |        1 | FAIL      |
| H2_momentum_q4_fwd63excess         | H2_momentum   | 490 | -0.00978443  | -0.845144  | -0.00962238  | -0.00994442  | -0.629864  | -0.520177  | True         | 0.398031 |        1 | FAIL      |
| H2_momentum_q5_highest_fwd5excess  | H2_momentum   | 490 | -0.00133869  | -0.726694  |  0.000152394 | -0.00232432  |  0.0644289 | -0.885845  | False        | 0.467413 |        1 | FAIL      |
| H2_momentum_q5_highest_fwd21excess | H2_momentum   | 490 | -0.00143686  | -0.247805  |  0.00321533  | -0.00451204  |  0.480768  | -0.524556  | False        | 0.804285 |        1 | FAIL      |
| H2_momentum_q5_highest_fwd63excess | H2_momentum   | 490 | -0.00883898  | -0.62283   |  0.0129089   | -0.0234123   |  0.870482  | -1.18173   | False        | 0.533396 |        1 | FAIL      |
| H3_bearishNonConfirm_fwd21excess   | H3_divergence | 220 | -0.00761139  | -1.2253    | -0.00950437  | -0.00497768  | -0.993637  | -0.850919  | True         | 0.220461 |        1 | FAIL      |
| H3_bullishNonConfirm_fwd21excess   | H3_divergence |  94 |  0.013707    |  1.27535   |  0.0301781   |  0.0100705   |  3.53918   |  0.767445  | True         | 0.202184 |        1 | FAIL      |
| H4_lowestRatioGap_fwd21rv_excess   | H4_vol        | 490 |  0.0433666   |  1.26972   |  0.0487482   | -0.0171765   |  1.3193    | -4.30786   | False        | 0.204186 |        1 | FAIL      |
| H4_lowestRatioMom21_fwd21rv_excess | H4_vol        | 490 |  0.0416786   |  1.22195   |  0.0600896   |  0.0162963   |  1.0683    |  0.768272  | True         | 0.221727 |        1 | FAIL      |

OVERALL VERDICT: FAIL. No cell clears the pre-registered bar. Neither HYG/LQD ratio level, momentum at any of the three tested horizons, the bearish/bullish divergence (non-confirmation) events, nor the vol-regime split shows a stable forward-return or forward-vol signature in SPX over this sample. The classic "credit leads equities" intermarket thesis does not show up as a usable lead/lag signal in daily HYG/LQD-ratio price action over 2016-2026, distinct from (and no more supported than) the already-closed HY OAS spread-level test.
