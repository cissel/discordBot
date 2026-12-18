# 10-year breakeven inflation rate (FRED T10YIE) vs SPX forward return/vol

n=3910 trading days, 2011-05-02 to 2026-11-16 (bounded by spy_gex_daily.csv SPX series start ~2011-05; T10YIE itself available daily since 2003-01-02). FRED T10YIE merged onto the SPX calendar via fetchBreakevenInflation.py (new fetch script). Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). See script docstring for H1-H5.

Result: 0 PASS, 1 PARTIAL, 29 FAIL out of 30 cells (30 had a computable NW t-stat, Bonferroni m=30).

Best cell by |NW t|: H4_vol_q1_lowest_fwd21rv_excess (family H4_volregime), n=779, NW t=+2.56, bonf_p=0.317, sign_agree=True, verdict=PARTIAL.

| hyp                              | family        | target   |   n |         mean |        nw_t |      mean_H1 |     mean_H2 |       t_H1 |      t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:---------------------------------|:--------------|:---------|----:|-------------:|------------:|-------------:|------------:|-----------:|----------:|:-------------|----------:|---------:|:----------|
| H1_levelz_q1_lowest_fwd21excess  | H1_level      | fwd21    | 707 | -2.86458e-05 | -0.00359965 | -0.00402376  |  0.00643753 | -0.623331  |  0.359955 | False        | 0.997128  | 1        | FAIL      |
| H1_levelz_q1_lowest_fwd63excess  | H1_level      | fwd63    | 707 |  0.00666309  |  0.486774   | -0.0174826   |  0.0461824  | -1.63767   |  2.26124  | False        | 0.626419  | 1        | FAIL      |
| H1_levelz_q2_fwd21excess         | H1_level      | fwd21    | 706 |  0.00585732  |  1.72079    |  0.00189087  |  0.00873761 |  0.460564  |  1.81648  | True         | 0.0852884 | 1        | FAIL      |
| H1_levelz_q2_fwd63excess         | H1_level      | fwd63    | 706 |  0.00157096  |  0.146106   |  0.00632447  | -0.00193224 |  0.717516  | -0.109087 | False        | 0.883837  | 1        | FAIL      |
| H1_levelz_q3_fwd21excess         | H1_level      | fwd21    | 707 |  0.0039326   |  1.01582    |  0.0031899   |  0.00431189 |  0.613002  |  0.830486 | True         | 0.309717  | 1        | FAIL      |
| H1_levelz_q3_fwd63excess         | H1_level      | fwd63    | 707 |  0.014608    |  1.98433    |  0.0118888   |  0.0160087  |  1.37447   |  1.55407  | True         | 0.0472187 | 1        | FAIL      |
| H1_levelz_q4_fwd21excess         | H1_level      | fwd21    | 706 | -0.00164859  | -0.326619   |  0.00148951  | -0.00388791 |  0.257882  | -0.511697 | False        | 0.743956  | 1        | FAIL      |
| H1_levelz_q4_fwd63excess         | H1_level      | fwd63    | 706 |  0.00308401  |  0.496234   |  0.0116171   | -0.00346622 |  2.10161   | -0.368299 | False        | 0.61973   | 1        | FAIL      |
| H1_levelz_q5_highest_fwd21excess | H1_level      | fwd21    | 707 | -0.00476919  | -0.955559   | -0.00237356  | -0.00665061 | -0.398322  | -0.879429 | True         | 0.339295  | 1        | FAIL      |
| H1_levelz_q5_highest_fwd63excess | H1_level      | fwd63    | 707 | -0.018758    | -1.28863    | -0.0150852   | -0.0216425  | -0.709799  | -1.02336  | True         | 0.197528  | 1        | FAIL      |
| H2_chg21_q1_lowest_fwd21excess   | H2_momentum21 | fwd21    | 779 |  0.00163376  |  0.259354   |  0.00173569  |  0.00151932 |  0.276458  |  0.134468 | True         | 0.795362  | 1        | FAIL      |
| H2_chg21_q1_lowest_fwd63excess   | H2_momentum21 | fwd63    | 779 |  0.0150342   |  1.87679    |  0.0121294   |  0.018368   |  1.69729   |  1.21499  | True         | 0.0605464 | 1        | FAIL      |
| H2_chg21_q2_fwd21excess          | H2_momentum21 | fwd21    | 871 | -0.00127609  | -0.400076   |  0.000776566 | -0.00356291 |  0.245429  | -0.622522 | False        | 0.689101  | 1        | FAIL      |
| H2_chg21_q2_fwd63excess          | H2_momentum21 | fwd63    | 871 |  0.00225134  |  0.407926   |  0.000950503 |  0.00373663 |  0.132295  |  0.4432   | True         | 0.683328  | 1        | FAIL      |
| H2_chg21_q3_fwd21excess          | H2_momentum21 | fwd21    | 694 |  0.000320889 |  0.127235   |  0.00188997  | -0.00135093 |  0.826125  | -0.294214 | False        | 0.898755  | 1        | FAIL      |
| H2_chg21_q3_fwd63excess          | H2_momentum21 | fwd63    | 694 | -0.00156964  | -0.255532   | -0.00804699  |  0.00574547 | -0.816141  |  0.998867 | False        | 0.798312  | 1        | FAIL      |
| H2_chg21_q4_fwd21excess          | H2_momentum21 | fwd21    | 806 |  0.00254895  |  0.81952    |  0.000102476 |  0.00490018 |  0.0311803 |  0.943801 | True         | 0.41249   | 1        | FAIL      |
| H2_chg21_q4_fwd63excess          | H2_momentum21 | fwd63    | 806 | -0.000747627 | -0.0972263  | -0.00748876  |  0.00581087 | -0.708977  |  0.558215 | False        | 0.922547  | 1        | FAIL      |
| H2_chg21_q5_highest_fwd21excess  | H2_momentum21 | fwd21    | 739 | -0.00189224  | -0.422892   | -0.0123966   |  0.00569833 | -1.70158   |  1.12471  | False        | 0.672374  | 1        | FAIL      |
| H2_chg21_q5_highest_fwd63excess  | H2_momentum21 | fwd63    | 739 | -0.0118492   | -1.16079    | -0.0179414   | -0.00744685 | -2.01731   | -0.460391 | True         | 0.245726  | 1        | FAIL      |
| H3_chg63_q1_lowest_fwd63excess   | H3_momentum63 | fwd63    | 814 |  0.0168906   |  1.4982     |  0.0126045   |  0.02235    |  1.55947   |  0.957085 | True         | 0.134081  | 1        | FAIL      |
| H3_chg63_q2_fwd63excess          | H3_momentum63 | fwd63    | 730 |  0.0039283   |  0.534456   |  0.00173744  |  0.00581581 |  0.177629  |  0.550653 | True         | 0.593026  | 1        | FAIL      |
| H3_chg63_q3_fwd63excess          | H3_momentum63 | fwd63    | 788 | -0.000512301 | -0.0533964  | -0.0107248   |  0.010949   | -0.77126   |  1.0823   | False        | 0.957416  | 1        | FAIL      |
| H3_chg63_q4_fwd63excess          | H3_momentum63 | fwd63    | 746 | -0.00469829  | -0.542422   | -0.00321876  | -0.00608186 | -0.299238  | -0.453546 | True         | 0.587528  | 1        | FAIL      |
| H3_chg63_q5_highest_fwd63excess  | H3_momentum63 | fwd63    | 769 | -0.00649827  | -0.52239    | -0.00593644  | -0.00694694 | -0.562213  | -0.339318 | True         | 0.601399  | 1        | FAIL      |
| H4_vol_q5_highest_fwd21rv_excess | H4_volregime  | fwd21_rv | 739 |  0.00159756  |  0.162423   | -0.00996148  |  0.00995025 | -0.565371  |  0.927281 | False        | 0.870973  | 1        | FAIL      |
| H4_vol_q1_lowest_fwd21rv_excess  | H4_volregime  | fwd21_rv | 779 |  0.0522546   |  2.55709    |  0.0262883   |  0.0814048  |  1.80007   |  2.0894   | True         | 0.0105551 | 0.316654 | PARTIAL   |
| H5_spikeEvent_fwd21excess        | H5_spikeevent | fwd21    | 337 |  0.00623337  |  1.24305    | -0.00318129  |  0.0112403  | -0.472889  |  1.83591  | False        | 0.213849  | 1        | FAIL      |
| H5_spikeEvent_fwd63excess        | H5_spikeevent | fwd63    | 337 | -0.0065839   | -0.538925   | -0.00598603  | -0.00690185 | -0.602249  | -0.392043 | True         | 0.589939  | 1        | FAIL      |
| H5_spikeEvent_fwd21_rvexcess     | H5_spikeevent | fwd21_rv | 337 | -0.000955739 | -0.0826945  | -0.0306698   |  0.0148467  | -2.10526   |  1.10736  | False        | 0.934094  | 1        | FAIL      |

OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - treat as noise. Not moved to backtest_strategy stage.
