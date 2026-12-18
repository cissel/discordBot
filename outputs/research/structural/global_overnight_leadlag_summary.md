# Global overnight lead-lag (EWJ/EWG/FXI/EEM) vs SPX next-day return

n=2724 trading days, 2016-01-05 to 2026-11-03 (Alpaca feed=sip, sample limited to 2016+ since that is this account's sip history start for these ETFs, same limitation as every other ETF pull in this program). See script docstring for pre-registered H1-H3.

Result: 0 PASS, 1 PARTIAL, 33 FAIL out of 34 cells (34 had a computable NW t-stat, Bonferroni m=34).

Best cell by |NW t|: H1_FXI_q3_fwd1excess (family H1_individual), n=544, NW t=+2.23, bonf_p=0.879, sign_agree=True, verdict=PARTIAL.

| hyp                                | family        |   n |         mean |       nw_t |      mean_H1 |      mean_H2 |        t_H1 |       t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:-----------------------------------|:--------------|----:|-------------:|-----------:|-------------:|-------------:|------------:|-----------:|:-------------|----------:|---------:|:----------|
| H1_EWJ_q1_lowest_fwd1excess        | H1_individual | 545 |  0.000434036 |  0.721421  |  0.00147638  | -0.00035024  |  1.34746    | -0.549788  | False        | 0.47065   | 1        | FAIL      |
| H1_EWJ_q2_fwd1excess               | H1_individual | 545 |  0.000230927 |  0.728357  |  8.23835e-05 |  0.000386729 |  0.179817   |  0.886085  | True         | 0.466395  | 1        | FAIL      |
| H1_EWJ_q3_fwd1excess               | H1_individual | 544 |  0.000335039 |  1.01719   |  0.000785561 | -0.000261805 |  2.12772    | -0.45454   | False        | 0.309065  | 1        | FAIL      |
| H1_EWJ_q4_fwd1excess               | H1_individual | 545 |  0.000124438 |  0.31892   | -0.000486379 |  0.000906487 | -1.14739    |  1.32442   | False        | 0.749787  | 1        | FAIL      |
| H1_EWJ_q5_highest_fwd1excess       | H1_individual | 545 | -0.00112382  | -1.81238   | -0.00166939  | -0.0007164   | -1.36589    | -1.2383    | True         | 0.069928  | 1        | FAIL      |
| H1_EWG_q1_lowest_fwd1excess        | H1_individual | 545 |  0.000989001 |  1.57317   |  0.00134916  |  0.000694868 |  1.29522    |  0.91658   | True         | 0.115679  | 1        | FAIL      |
| H1_EWG_q2_fwd1excess               | H1_individual | 545 |  6.75933e-05 |  0.162597  | -0.000166856 |  0.00031898  | -0.257952   |  0.626921  | False        | 0.870836  | 1        | FAIL      |
| H1_EWG_q3_fwd1excess               | H1_individual | 544 | -2.99647e-05 | -0.0910928 |  0.000463835 | -0.000542259 |  1.21488    | -1.02585   | False        | 0.927419  | 1        | FAIL      |
| H1_EWG_q4_fwd1excess               | H1_individual | 545 |  9.05567e-05 |  0.243319  |  0.000441338 | -0.000323366 |  1.01697    | -0.518631  | False        | 0.807758  | 1        | FAIL      |
| H1_EWG_q5_highest_fwd1excess       | H1_individual | 545 | -0.00111724  | -1.90786   | -0.00177941  | -0.000499685 | -1.94484    | -0.682107  | True         | 0.056409  | 1        | FAIL      |
| H1_FXI_q1_lowest_fwd1excess        | H1_individual | 545 |  0.000404413 |  0.674788  |  0.00154876  | -0.000382104 |  1.34473    | -0.631146  | False        | 0.49981   | 1        | FAIL      |
| H1_FXI_q2_fwd1excess               | H1_individual | 545 | -0.00056153  | -1.28818   |  0.000129348 | -0.00128617  |  0.238938   | -1.91511   | False        | 0.197682  | 1        | FAIL      |
| H1_FXI_q3_fwd1excess               | H1_individual | 544 |  0.000957138 |  2.22855   |  0.000800734 |  0.00116279  |  1.24663    |  2.21654   | True         | 0.0258442 | 0.878701 | PARTIAL   |
| H1_FXI_q4_fwd1excess               | H1_individual | 545 | -0.000124566 | -0.323343  | -0.000334693 |  0.000123384 | -0.701161   |  0.198808  | False        | 0.746435  | 1        | FAIL      |
| H1_FXI_q5_highest_fwd1excess       | H1_individual | 545 | -0.000673699 | -1.15909   | -0.00176818  |  0.000302972 | -1.69101    |  0.554196  | False        | 0.246419  | 1        | FAIL      |
| H1_EEM_q1_lowest_fwd1excess        | H1_individual | 545 |  0.000350822 |  0.502629  |  0.00147391  | -0.000768158 |  1.24826    | -1.08947   | False        | 0.615225  | 1        | FAIL      |
| H1_EEM_q2_fwd1excess               | H1_individual | 545 |  4.39359e-05 |  0.111033  |  9.20569e-06 |  7.38062e-05 |  0.0175484  |  0.126885  | True         | 0.91159   | 1        | FAIL      |
| H1_EEM_q3_fwd1excess               | H1_individual | 544 |  0.000414185 |  1.08412   |  0.000584164 |  0.000246687 |  1.09228    |  0.454106  | True         | 0.278311  | 1        | FAIL      |
| H1_EEM_q4_fwd1excess               | H1_individual | 545 | -0.000107091 | -0.249393  | -0.000613113 |  0.000378908 | -0.939084   |  0.686735  | False        | 0.803056  | 1        | FAIL      |
| H1_EEM_q5_highest_fwd1excess       | H1_individual | 545 | -0.000701091 | -1.24351   | -0.0010733   | -0.000241927 | -1.22837    | -0.375165  | True         | 0.21368   | 1        | FAIL      |
| H2_composite_q1_lowest_fwd1excess  | H2_composite  | 545 |  0.000263852 |  0.448299  |  0.0013434   | -0.000651016 |  1.32634    | -1.01905   | False        | 0.653937  | 1        | FAIL      |
| H2_composite_q1_lowest_fwd5excess  | H2_composite  | 545 |  0.00023888  |  0.141821  | -0.000158289 |  0.000576609 | -0.050397   |  0.359163  | False        | 0.887222  | 1        | FAIL      |
| H2_composite_q2_fwd1excess         | H2_composite  | 545 |  0.000880174 |  1.81264   |  0.000855261 |  0.000903752 |  1.41327    |  1.20057   | True         | 0.0698868 | 1        | FAIL      |
| H2_composite_q2_fwd5excess         | H2_composite  | 545 |  0.000962975 |  0.940723  |  0.00186483  |  0.000106378 |  1.33647    |  0.0717819 | True         | 0.346847  | 1        | FAIL      |
| H2_composite_q3_fwd1excess         | H2_composite  | 544 | -1.95005e-05 | -0.0574578 | -1.20166e-06 | -3.96362e-05 | -0.00293892 | -0.0717449 | True         | 0.95418   | 1        | FAIL      |
| H2_composite_q3_fwd5excess         | H2_composite  | 544 | -0.000183449 | -0.190381  |  9.33898e-05 | -0.000490449 |  0.0777604  | -0.319797  | False        | 0.849011  | 1        | FAIL      |
| H2_composite_q4_fwd1excess         | H2_composite  | 545 | -1.75885e-05 | -0.0464925 | -0.000134731 |  0.000117612 | -0.272575   |  0.202399  | False        | 0.962918  | 1        | FAIL      |
| H2_composite_q4_fwd5excess         | H2_composite  | 545 | -0.000451914 | -0.507519  | -0.000169348 | -0.000778038 | -0.163817   | -0.518701  | True         | 0.61179   | 1        | FAIL      |
| H2_composite_q5_highest_fwd1excess | H2_composite  | 545 | -0.00110697  | -1.78702   | -0.00166158  | -0.000562452 | -1.55016    | -0.90314   | True         | 0.0739347 | 1        | FAIL      |
| H2_composite_q5_highest_fwd5excess | H2_composite  | 545 | -0.000565297 | -0.41947   |  0.000222591 | -0.00133886  |  0.107791   | -0.773433  | False        | 0.674873  | 1        | FAIL      |
| H3_shockRiskOff_fwd1excess         | H3_extreme    | 273 |  0.000252101 |  0.233508  |  0.00173654  | -0.00107771  |  0.935427   | -0.967322  | False        | 0.815367  | 1        | FAIL      |
| H3_shockRiskOff_fwd5excess         | H3_extreme    | 273 |  0.000593716 |  0.227461  |  0.00082834  |  0.000382063 |  0.169805   |  0.166563  | True         | 0.820065  | 1        | FAIL      |
| H3_shockRiskOn_fwd1excess          | H3_extreme    | 273 | -0.00202994  | -1.90791   | -0.00271868  | -0.00144824  | -1.37253    | -1.42969   | True         | 0.0564035 | 1        | FAIL      |
| H3_shockRiskOn_fwd5excess          | H3_extreme    | 273 | -0.00164295  | -0.706564  |  0.000155924 | -0.00316227  |  0.0369086  | -1.35088   | False        | 0.479838  | 1        | FAIL      |

OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - treat as noise. Not moved to backtest_strategy stage.
