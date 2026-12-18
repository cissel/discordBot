# Chicago Fed NFCI (+ Leverage/Credit/Risk subindices) vs SPX forward return/vol

n=3891 trading days, 2011-05-02 to 2026-10-20 (bounded by spy_gex_daily.csv SPX series start ~2011-05; NFCI itself available back to 1971-01). FRED NFCI/NFCILEVERAGE/NFCICREDIT/NFCIRISK merged onto the SPX calendar via fetchNfci.py (new fetch script), publication lag = week_end_date + 6 calendar days (release_date), merge_asof backward so no lookahead. Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). See script docstring for H1-H5.

Result: 0 PASS, 5 PARTIAL, 2 mechanically-PASSing-but-downgraded, 28 FAIL out of 35 cells (35 had a computable NW t-stat, Bonferroni m=35).

Best cell by |NW t|: H4_vol_q1_lowest_fwd21rv_excess (family H4_vol), n=788, NW t=-3.64, bonf_p=0.00954, sign_agree=True, verdict=PASS_downgraded.

| hyp                                | family      |   n |         mean |       nw_t |      mean_H1 |      mean_H2 |       t_H1 |       t_H2 | sign_agree   |       raw_p |     bonf_p | verdict         |
|:-----------------------------------|:------------|----:|-------------:|-----------:|-------------:|-------------:|-----------:|-----------:|:-------------|------------:|-----------:|:----------------|
| H1_level_q1_lowest_fwd21excess     | H1_level    | 788 | -0.000763941 | -0.192157  |  0.000103759 | -0.00265329  |  0.0258374 | -0.299447  | False        | 0.847619    | 1          | FAIL            |
| H1_level_q1_lowest_fwd63excess     | H1_level    | 788 |  0.00244164  |  0.404963  |  2.56134e-05 |  0.00770235  |  0.0037819 |  0.776776  | True         | 0.685504    | 1          | FAIL            |
| H1_level_q2_fwd21excess            | H1_level    | 788 | -0.00422675  | -1.12069   | -0.00289789  | -0.00624338  | -0.677761  | -0.901908  | True         | 0.262418    | 1          | FAIL            |
| H1_level_q2_fwd63excess            | H1_level    | 788 | -0.0291119   | -2.51412   | -0.0242446   | -0.0368184   | -1.56128   | -2.24308   | True         | 0.011933    | 0.417656   | PARTIAL         |
| H1_level_q3_fwd21excess            | H1_level    | 761 | -0.00944928  | -2.07658   | -0.0191522   | -0.00367228  | -2.29834   | -0.702296  | True         | 0.0378405   | 1          | PARTIAL         |
| H1_level_q3_fwd63excess            | H1_level    | 761 | -0.00498119  | -0.515348  | -0.0185327   |  0.00360951  | -1.83689   |  0.265013  | False        | 0.60631     | 1          | FAIL            |
| H1_level_q4_fwd21excess            | H1_level    | 778 |  0.0048408   |  0.937336  | -0.00176191  |  0.0115118   | -0.273318  |  1.44945   | False        | 0.348586    | 1          | FAIL            |
| H1_level_q4_fwd63excess            | H1_level    | 778 |  0.00278156  |  0.239987  | -0.00842692  |  0.0141059   | -0.632656  |  0.801723  | False        | 0.81034     | 1          | FAIL            |
| H1_level_q5_highest_fwd21excess    | H1_level    | 776 |  0.00948121  |  1.60342   |  0.0138061   |  0.00736441  |  2.19168   |  0.897915  | True         | 0.108843    | 1          | FAIL            |
| H1_level_q5_highest_fwd63excess    | H1_level    | 776 |  0.028505    |  2.2301    |  0.0375352   |  0.0240852   |  3.75604   |  1.31225   | True         | 0.0257411   | 0.900938   | PARTIAL         |
| H2_leverage_q1_lowest_fwd21excess  | H2_subindex | 785 | -0.000569521 | -0.116334  |  0.00248396  | -0.00423027  |  0.627007  | -0.441954  | False        | 0.907388    | 1          | FAIL            |
| H2_leverage_q2_fwd21excess         | H2_subindex | 773 |  0.00399292  |  1.27958   |  0.00380337  |  0.00439899  |  1.1832    |  0.627606  | True         | 0.200693    | 1          | FAIL            |
| H2_leverage_q3_fwd21excess         | H2_subindex | 779 | -0.00571088  | -1.30624   | -0.0165886   | -0.000324231 | -2.13999   | -0.0657221 | True         | 0.191472    | 1          | FAIL            |
| H2_leverage_q4_fwd21excess         | H2_subindex | 780 |  0.00271872  |  0.564028  | -0.00257954  |  0.00767516  | -0.463926  |  1.00774   | False        | 0.572735    | 1          | FAIL            |
| H2_leverage_q5_highest_fwd21excess | H2_subindex | 774 | -0.000402173 | -0.0502036 | -0.00491045  |  0.00341749  | -0.509735  |  0.278851  | False        | 0.95996     | 1          | FAIL            |
| H2_credit_q1_lowest_fwd21excess    | H2_subindex | 779 | -0.00211231  | -0.497294  | -0.00424849  |  0.012066    | -0.900064  |  2.67476   | False        | 0.618982    | 1          | FAIL            |
| H2_credit_q2_fwd21excess           | H2_subindex | 788 | -0.00964099  | -2.09911   | -0.00602658  | -0.0157142   | -1.4861    | -1.55988   | True         | 0.0358076   | 1          | PARTIAL         |
| H2_credit_q3_fwd21excess           | H2_subindex | 776 | -0.00481879  | -1.34211   | -0.0113147   | -0.00299649  | -1.46681   | -0.737348  | True         | 0.179562    | 1          | FAIL            |
| H2_credit_q4_fwd21excess           | H2_subindex | 770 |  0.00935754  |  1.98047   |  0.0081556   |  0.0102031   |  1.54385   |  1.43712   | True         | 0.0476503   | 1          | FAIL            |
| H2_credit_q5_highest_fwd21excess   | H2_subindex | 778 |  0.00742503  |  1.22515   |  0.00438932  |  0.00918969  |  0.603905  |  1.07143   | True         | 0.220518    | 1          | FAIL            |
| H2_risk_q1_lowest_fwd21excess      | H2_subindex | 787 | -0.00323661  | -0.699809  | -0.00791812  | -0.000321526 | -1.46941   | -0.0484169 | True         | 0.484047    | 1          | FAIL            |
| H2_risk_q2_fwd21excess             | H2_subindex | 773 |  0.00137619  |  0.421435  |  0.00465986  | -0.00406273  |  1.23689   | -0.675328  | False        | 0.673438    | 1          | FAIL            |
| H2_risk_q3_fwd21excess             | H2_subindex | 779 | -0.00271503  | -0.599124  | -0.00743733  |  0.0077638   | -1.60531   |  0.829716  | False        | 0.54909     | 1          | FAIL            |
| H2_risk_q4_fwd21excess             | H2_subindex | 780 |  0.000303544 |  0.0676501 |  0.000275407 |  0.000331251 |  0.0519773 |  0.0455252 | True         | 0.946064    | 1          | FAIL            |
| H2_risk_q5_highest_fwd21excess     | H2_subindex | 772 |  0.00435448  |  0.627056  |  0.000440708 |  0.00608825  |  0.0397839 |  0.699087  | True         | 0.530622    | 1          | FAIL            |
| H3_chg21_q1_lowest_fwd21excess     | H3_momentum | 780 |  0.000872411 |  0.220332  |  0.00287264  | -0.000705753 |  0.819816  | -0.108573  | False        | 0.825613    | 1          | FAIL            |
| H3_chg21_q2_fwd21excess            | H3_momentum | 774 |  0.00191415  |  0.775664  |  0.00381837  |  0.000358596 |  1.28921   |  0.0949979 | True         | 0.437947    | 1          | FAIL            |
| H3_chg21_q3_fwd21excess            | H3_momentum | 803 | -0.000610471 | -0.22407   | -0.00416495  |  0.0040134   | -1.29296   |  0.956145  | False        | 0.822703    | 1          | FAIL            |
| H3_chg21_q4_fwd21excess            | H3_momentum | 744 | -0.00150268  | -0.408738  | -0.00352837  |  0.000533926 | -0.762681  |  0.0949995 | False        | 0.682732    | 1          | FAIL            |
| H3_chg21_q5_highest_fwd21excess    | H3_momentum | 769 |  0.000640484 |  0.0956379 | -0.00491775  |  0.00682479  | -0.648028  |  0.612488  | False        | 0.923808    | 1          | FAIL            |
| H4_vol_q5_highest_fwd21rv_excess   | H4_vol      | 776 |  0.044475    |  2.94421   |  0.0257534   |  0.0536382   |  1.15449   |  2.64655   | True         | 0.00323781  | 0.113323   | PARTIAL         |
| H4_vol_q1_lowest_fwd21rv_excess    | H4_vol      | 788 | -0.0248625   | -3.63997   | -0.0316549   | -0.0100726   | -4.84375   | -0.654977  | True         | 0.000272669 | 0.00954341 | PASS_downgraded |
| H5_stress_event_fwd21excess        | H5_stress   | 521 | -0.00164876  | -0.187564  | -0.00456477  |  0.00198368  | -0.473568  |  0.124798  | False        | 0.851218    | 1          | FAIL            |
| H5_stress_event_fwd63excess        | H5_stress   | 521 |  0.00841269  |  0.489463  |  0.000578055 |  0.0181722   |  0.0427288 |  0.580008  | True         | 0.624514    | 1          | FAIL            |
| H5_stress_event_fwd21_rvexcess     | H5_stress   | 521 |  0.0775706   |  3.46425   |  0.0182087   |  0.151517    |  1.33786   |  3.70817   | True         | 0.000531707 | 0.0186098  | PASS_downgraded |

## Post-hoc robustness check on mechanically-PASSing cells

- H4_vol_q1_lowest_fwd21rv_excess: full NW t=-3.64. Excluding largest single-year cluster (2013, 32% of 788 events) -> NW t=-1.94. Pre-2016 holdout (n=521) -> NW t=-7.00. DOWNGRADED to not-credible (both checks must hold |t|>=2.0 same sign).
- H5_stress_event_fwd21_rvexcess: full NW t=+3.46. Excluding largest single-year cluster (2015, 32% of 521 events) -> NW t=+3.58. Pre-2016 holdout (n=180) -> NW t=+1.13. DOWNGRADED to not-credible (both checks must hold |t|>=2.0 same sign).


OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees, OR a cell that mechanically cleared Bonferroni was downgraded by the post-hoc robustness check (see above) - treat as noise. Not moved to backtest_strategy stage.
