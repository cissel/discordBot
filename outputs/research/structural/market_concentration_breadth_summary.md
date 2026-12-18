# Market concentration/breadth regime (RSP/SPY equal-weight vs cap-weight ratio) vs SPX forward return/vol

n=2720 trading days, 2016-01-04 to 2026-10-27 (bounded by RSP Alpaca sip history start 2016-01-04, same pattern as several recent ratio studies). RSP/SPY merged onto the SPX calendar via fetchRspSpyConcentration.py (new fetch script). Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). H1 level uses a trailing 252d rolling z-score (not raw ratio quintiles) to avoid a mechanical scale-drift confound from the 2016-2026 secular mega-cap-outperformance downtrend in the ratio. See script docstring for H1-H4.

Result: 0 PASS, 2 PARTIAL, 30 FAIL out of 32 cells (32 had a computable NW t-stat, Bonferroni m=32).

Best cell by |NW t|: H3_mom63_q2_fwd63excess (family H3_momentum63), n=531, NW t=-2.37, bonf_p=0.571, sign_agree=True, verdict=PARTIAL.

| hyp                              | family                   |   n |         mean |       nw_t |      mean_H1 |      mean_H2 |       t_H1 |        t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:---------------------------------|:-------------------------|----:|-------------:|-----------:|-------------:|-------------:|-----------:|------------:|:-------------|----------:|---------:|:----------|
| H1_levelz_q1_lowest_fwd21excess  | H1_level                 | 519 | -0.00203956  | -0.206508  | -0.00853172  |  0.00637728  | -0.510865  |  1.20076    | False        | 0.836394  | 1        | FAIL      |
| H1_levelz_q1_lowest_fwd63excess  | H1_level                 | 519 | -0.00295545  | -0.186178  | -0.00367023  | -0.00200349  | -0.136819  | -0.341691   | True         | 0.852305  | 1        | FAIL      |
| H1_levelz_q2_fwd21excess         | H1_level                 | 519 | -0.00197437  | -0.458814  |  0.00222964  | -0.00582159  |  0.472968  | -0.850668   | False        | 0.646368  | 1        | FAIL      |
| H1_levelz_q2_fwd63excess         | H1_level                 | 519 | -0.0112168   | -1.09178   | -0.0175513   | -0.00517458  | -1.41575   | -0.339181   | True         | 0.274932  | 1        | FAIL      |
| H1_levelz_q3_fwd21excess         | H1_level                 | 518 |  0.00304448  |  0.913752  |  0.00266465  |  0.00342725  |  0.537768  |  0.730316   | True         | 0.360847  | 1        | FAIL      |
| H1_levelz_q3_fwd63excess         | H1_level                 | 518 |  0.0100879   |  1.34364   |  0.013703    |  0.00635794  |  1.1543    |  0.537426   | True         | 0.179066  | 1        | FAIL      |
| H1_levelz_q4_fwd21excess         | H1_level                 | 519 |  0.000659803 |  0.117591  |  0.00751914  | -0.00298232  |  1.94382   | -0.363553   | False        | 0.906392  | 1        | FAIL      |
| H1_levelz_q4_fwd63excess         | H1_level                 | 519 |  0.00403862  |  0.248828  |  0.0175155   | -0.00354212  |  3.62172   | -0.143091   | False        | 0.803494  | 1        | FAIL      |
| H1_levelz_q5_highest_fwd21excess | H1_level                 | 519 | -0.00169939  | -0.274342  |  0.00576603  | -0.00879996  |  1.28642   | -0.806753   | False        | 0.783822  | 1        | FAIL      |
| H1_levelz_q5_highest_fwd63excess | H1_level                 | 519 | -0.00405268  | -0.397591  |  0.0156188   | -0.0227628   |  1.61117   | -1.98361    | False        | 0.690932  | 1        | FAIL      |
| H2_mom21_q1_lowest_fwd21excess   | H2_momentum21            | 540 |  0.00682116  |  1.01665   |  0.00174852  |  0.00830169  |  0.0700746 |  1.78042    | True         | 0.30932   | 1        | FAIL      |
| H2_mom21_q1_lowest_fwd63excess   | H2_momentum21            | 540 |  0.0101892   |  0.784391  |  0.0457955   | -0.000836082 |  1.88617   | -0.0687291  | False        | 0.432811  | 1        | FAIL      |
| H2_mom21_q2_fwd21excess          | H2_momentum21            | 540 | -0.00453767  | -0.870671  | -0.00761904  |  4.88917e-05 | -1.0299    |  0.00740409 | False        | 0.383934  | 1        | FAIL      |
| H2_mom21_q2_fwd63excess          | H2_momentum21            | 540 | -0.0128535   | -1.21886   | -0.0219222   |  0.00102899  | -1.87077   |  0.0588035  | False        | 0.222898  | 1        | FAIL      |
| H2_mom21_q3_fwd21excess          | H2_momentum21            | 539 |  0.00140522  |  0.464464  |  0.00100721  |  0.00220568  |  0.285098  |  0.388909   | True         | 0.642316  | 1        | FAIL      |
| H2_mom21_q3_fwd63excess          | H2_momentum21            | 539 | -0.00702943  | -1.10748   | -0.0102103   | -0.000485972 | -1.3995    | -0.0376694  | True         | 0.268088  | 1        | FAIL      |
| H2_mom21_q4_fwd21excess          | H2_momentum21            | 540 | -0.00158012  | -0.391119  |  0.00508448  | -0.0115002   |  1.22818   | -1.66161    | False        | 0.695709  | 1        | FAIL      |
| H2_mom21_q4_fwd63excess          | H2_momentum21            | 540 | -0.00279767  | -0.310724  |  0.0117692   | -0.0246818   |  1.31073   | -2.07073    | False        | 0.75601   | 1        | FAIL      |
| H2_mom21_q5_highest_fwd21excess  | H2_momentum21            | 540 | -0.0016313   | -0.336446  |  0.0147063   | -0.0121092   |  3.36933   | -1.97421    | False        | 0.736535  | 1        | FAIL      |
| H2_mom21_q5_highest_fwd63excess  | H2_momentum21            | 540 |  0.0110571   |  1.07271   |  0.0368383   | -0.00578455  |  4.53256   | -0.499565   | False        | 0.283401  | 1        | FAIL      |
| H3_mom63_q1_lowest_fwd21excess   | H3_momentum63            | 532 |  0.000660296 |  0.0933602 |  0.0113701   | -0.00149134  |  0.330645  | -0.321985   | False        | 0.925617  | 1        | FAIL      |
| H3_mom63_q1_lowest_fwd63excess   | H3_momentum63            | 532 |  0.0187067   |  1.26345   |  0.0893395   |  0.00388053  |  4.52103   |  0.349345   | True         | 0.206428  | 1        | FAIL      |
| H3_mom63_q2_fwd21excess          | H3_momentum63            | 531 | -0.013043    | -2.0829    | -0.016344    | -0.00955013  | -1.73283   | -1.20471    | True         | 0.0372601 | 1        | PARTIAL   |
| H3_mom63_q2_fwd63excess          | H3_momentum63            | 531 | -0.0268888   | -2.36887   | -0.0336078   | -0.019581    | -2.10624   | -1.29551    | True         | 0.0178425 | 0.570961 | PARTIAL   |
| H3_mom63_q3_fwd21excess          | H3_momentum63            | 531 |  0.000883654 |  0.236119  |  0.000416396 |  0.00211581  |  0.0958603 |  0.302278   | True         | 0.813341  | 1        | FAIL      |
| H3_mom63_q3_fwd63excess          | H3_momentum63            | 531 | -0.00999224  | -1.30449   | -0.0101795   | -0.00946994  | -1.10365   | -0.644734   | True         | 0.192067  | 1        | FAIL      |
| H3_mom63_q4_fwd21excess          | H3_momentum63            | 531 |  0.00644751  |  1.75707   |  0.00786902  |  0.00397817  |  2.10865   |  0.524478   | True         | 0.0789061 | 1        | FAIL      |
| H3_mom63_q4_fwd63excess          | H3_momentum63            | 531 |  0.00453052  |  0.572262  |  0.0114178   | -0.00762132  |  1.74249   | -0.438423   | False        | 0.567145  | 1        | FAIL      |
| H3_mom63_q5_highest_fwd21excess  | H3_momentum63            | 532 |  0.00319837  |  0.517858  |  0.0106177   | -0.00175557  |  2.44521   | -0.181755   | False        | 0.604558  | 1        | FAIL      |
| H3_mom63_q5_highest_fwd63excess  | H3_momentum63            | 532 |  0.010721    |  0.728613  |  0.0328183   | -0.00426859  |  6.49092   | -0.184363   | False        | 0.466239  | 1        | FAIL      |
| H4_new_low_fwd21excess           | H4_concentration_extreme | 172 | -0.00576549  | -0.614391  | -0.019972    |  0.010195    | -1.71547   |  1.3196     | False        | 0.538957  | 1        | FAIL      |
| H4_new_low_fwd21_rvexcess        | H4_concentration_extreme | 172 |  0.0332828   |  0.731795  |  0.0890595   | -0.0293798   |  1.12703   | -3.47122    | False        | 0.464294  | 1        | FAIL      |

OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees, or a mechanically-PASSing cell was downgraded by the robustness check above -- treat as noise. Not moved to backtest_strategy stage.
