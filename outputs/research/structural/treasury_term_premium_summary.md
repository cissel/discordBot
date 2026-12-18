# NY Fed ACM 10-year Treasury term premium (ACMTP10) vs SPX forward return/vol

n=3896 trading days, 2011-05-02 to 2026-10-27 (bounded by spy_gex_daily.csv SPX series start ~2011-05; ACMTP10 itself available daily since 1961-06-14). NY Fed ACM Daily sheet merged onto the SPX calendar via fetchTermPremium.py (new fetch script). Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). See script docstring for H1-H5.

Result: 0 PASS, 0 PARTIAL, 30 FAIL out of 30 cells (30 had a computable NW t-stat, Bonferroni m=30).

Best cell by |NW t|: H4_vol_q1_lowest_fwd21rv_excess (family H4_volregime), n=775, NW t=+1.51, bonf_p=1, sign_agree=True, verdict=FAIL.

| hyp                              | family        | target   |    n |         mean |       nw_t |      mean_H1 |      mean_H2 |       t_H1 |       t_H2 | sign_agree   |    raw_p |   bonf_p | verdict   |
|:---------------------------------|:--------------|:---------|-----:|-------------:|-----------:|-------------:|-------------:|-----------:|-----------:|:-------------|---------:|---------:|:----------|
| H1_levelz_q1_lowest_fwd21excess  | H1_level      | fwd21    |  704 |  0.00562717  |  0.756283  |  0.00744529  |  0.00413791  |  1.41223   |  0.323351  | True         | 0.44948  |        1 | FAIL      |
| H1_levelz_q1_lowest_fwd63excess  | H1_level      | fwd63    |  704 |  0.0120953   |  0.98394   |  0.00478275  |  0.0180852   |  0.550648  |  0.865872  | True         | 0.325145 |        1 | FAIL      |
| H1_levelz_q2_fwd21excess         | H1_level      | fwd21    |  704 | -0.00283095  | -0.61783   | -0.0034196   |  0.000683481 | -0.663886  |  0.0922482 | False        | 0.536687 |        1 | FAIL      |
| H1_levelz_q2_fwd63excess         | H1_level      | fwd63    |  704 | -0.010932    | -0.977955  | -0.00922651  | -0.021114    | -0.797674  | -0.913534  | True         | 0.328097 |        1 | FAIL      |
| H1_levelz_q3_fwd21excess         | H1_level      | fwd21    |  703 | -0.00502313  | -1.24613   | -0.00509114  | -0.00491601  | -1.28201   | -0.563141  | True         | 0.212718 |        1 | FAIL      |
| H1_levelz_q3_fwd63excess         | H1_level      | fwd63    |  703 | -0.0112353   | -1.10422   | -0.00767533  | -0.0168426   | -0.959166  | -0.73174   | True         | 0.269498 |        1 | FAIL      |
| H1_levelz_q4_fwd21excess         | H1_level      | fwd21    |  704 |  0.00081946  |  0.179715  |  0.00706148  | -0.000702445 |  1.27336   | -0.128286  | False        | 0.857376 |        1 | FAIL      |
| H1_levelz_q4_fwd63excess         | H1_level      | fwd63    |  704 |  0.00285274  |  0.26516   |  0.010088    |  0.00101394  |  3.30557   |  0.0758695 | True         | 0.790886 |        1 | FAIL      |
| H1_levelz_q5_highest_fwd21excess | H1_level      | fwd21    |  704 |  0.00485838  |  1.08543   | -0.00296352  |  0.00590382  | -0.470079  |  1.18356   | False        | 0.277731 |        1 | FAIL      |
| H1_levelz_q5_highest_fwd63excess | H1_level      | fwd63    |  704 |  0.0148064   |  1.23046   |  0.0113504   |  0.0152829   |  1.27886   |  1.11422   | True         | 0.218524 |        1 | FAIL      |
| H2_chg21_q1_lowest_fwd21excess   | H2_momentum21 | fwd21    |  775 | -0.00187628  | -0.30967   |  0.00569836  | -0.0119303   |  1.05198   | -1.03638   | False        | 0.756812 |        1 | FAIL      |
| H2_chg21_q1_lowest_fwd63excess   | H2_momentum21 | fwd63    |  775 |  0.00410173  |  0.458015  |  0.0159852   | -0.0119119   |  2.39863   | -0.711632  | False        | 0.646942 |        1 | FAIL      |
| H2_chg21_q2_fwd21excess          | H2_momentum21 | fwd21    |  775 |  0.000512699 |  0.18103   |  0.00266025  | -0.00219209  |  0.822147  | -0.454206  | False        | 0.856344 |        1 | FAIL      |
| H2_chg21_q2_fwd63excess          | H2_momentum21 | fwd63    |  775 |  0.000130863 |  0.0224732 |  0.00171907  | -0.00192952  |  0.314011  | -0.170192  | False        | 0.98207  |        1 | FAIL      |
| H2_chg21_q3_fwd21excess          | H2_momentum21 | fwd21    |  775 | -0.00148388  | -0.442522  | -0.0056746   |  0.00267452  | -1.57589   |  0.492021  | False        | 0.658112 |        1 | FAIL      |
| H2_chg21_q3_fwd63excess          | H2_momentum21 | fwd63    |  775 | -0.00463878  | -0.787281  | -0.0139909   |  0.00486098  | -1.79911   |  0.668634  | False        | 0.431118 |        1 | FAIL      |
| H2_chg21_q4_fwd21excess          | H2_momentum21 | fwd21    |  775 |  0.000934852 |  0.288011  | -0.00800813  |  0.00735952  | -1.90797   |  1.76005   | False        | 0.773338 |        1 | FAIL      |
| H2_chg21_q4_fwd63excess          | H2_momentum21 | fwd63    |  775 |  0.00143531  |  0.201766  | -0.0159366   |  0.0141983   | -1.56805   |  1.85699   | False        | 0.8401   |        1 | FAIL      |
| H2_chg21_q5_highest_fwd21excess  | H2_momentum21 | fwd21    |  775 |  0.00325994  |  0.718018  | -0.00418575  |  0.00917167  | -0.98134   |  1.28093   | False        | 0.472746 |        1 | FAIL      |
| H2_chg21_q5_highest_fwd63excess  | H2_momentum21 | fwd63    |  775 |  0.00302273  |  0.372155  | -0.0120754   |  0.0152366   | -1.35924   |  1.30981   | False        | 0.709778 |        1 | FAIL      |
| H3_chg63_q1_lowest_fwd63excess   | H3_momentum63 | fwd63    |  767 |  0.0129779   |  1.38949   |  0.0137442   |  0.0116376   |  1.70819   |  0.543951  | True         | 0.164685 |        1 | FAIL      |
| H3_chg63_q2_fwd63excess          | H3_momentum63 | fwd63    |  766 | -0.00420055  | -0.584818  | -0.000365371 | -0.00922915  | -0.0764834 | -0.608833  | True         | 0.55867  |        1 | FAIL      |
| H3_chg63_q3_fwd63excess          | H3_momentum63 | fwd63    |  767 |  0.00243531  |  0.334507  | -0.00839207  |  0.0117802   | -0.787792  |  1.38029   | False        | 0.737997 |        1 | FAIL      |
| H3_chg63_q4_fwd63excess          | H3_momentum63 | fwd63    |  766 | -0.0087979   | -1.30012   | -0.0146212   | -0.00511662  | -2.1225    | -0.53228   | True         | 0.193559 |        1 | FAIL      |
| H3_chg63_q5_highest_fwd63excess  | H3_momentum63 | fwd63    |  767 |  0.00765747  |  0.74964   | -0.00477721  |  0.0169332   | -0.368636  |  1.22583   | False        | 0.453472 |        1 | FAIL      |
| H4_vol_q5_highest_fwd21rv_excess | H4_volregime  | fwd21_rv |  775 |  0.00441669  |  0.466024  | -0.0234719   |  0.0265597   | -2.45266   |  2.00335   | False        | 0.641199 |        1 | FAIL      |
| H4_vol_q1_lowest_fwd21rv_excess  | H4_volregime  | fwd21_rv |  775 |  0.0286956   |  1.51404   |  0.0148134   |  0.0471218   |  0.937077  |  1.2322    | True         | 0.130015 |        1 | FAIL      |
| H5_negTP_fwd21excess             | H5_signregime | fwd21    | 2062 |  0.0006996   |  0.192525  |  0.000687735 |  0.000706255 |  0.170736  |  0.13592   | True         | 0.847331 |        1 | FAIL      |
| H5_negTP_fwd63excess             | H5_signregime | fwd63    | 2062 | -0.000227169 | -0.0269908 | -0.00293622  |  0.00129244  | -0.295854  |  0.108998  | False        | 0.978467 |        1 | FAIL      |
| H5_negTP_fwd21_rvexcess          | H5_signregime | fwd21_rv | 2062 |  0.00659395  |  0.65221   | -0.0282922   |  0.0261629   | -2.98769   |  1.83408   | False        | 0.514266 |        1 | FAIL      |

OVERALL VERDICT: FAIL. No cell clears the pre-registered bar. The ACM term-premium risk-compensation channel does not show a usable near-term (21d/63d) SPX return or vol signal in this sample, at the level, momentum, vol-regime, or sign-regime framings tested.
