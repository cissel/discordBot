# Santa Claus Rally narrow-window (last 5 Dec + first 2 Jan trading days) effect on SPX

n=3914 trading days 2011-05-03 to 2026-11-23 (SPX). SCRWindow events: 105 (15 annual instances, turn-years 2011-2025). Dec5: 75. Jan2: 30.

Pre-registered skeptical prior: literature finds this effect faded to ~nothing in the most recent 15 years (paperswithbacktest.com 97-year study). This repo's SPX history (2011-05+) sits entirely inside that already-faded window, so this is expected to replicate the null, not discover a new live edge.

Bonferroni m=11. Overall verdict: **PARTIAL**

| Hyp | Metric | n | mean | NW t | bonf_p | sign_agree | verdict |
|---|---|---|---|---|---|---|---|
| H1_SCRWindow_ret_excess | ret_excess | 105 | -0.000108 | -0.15 | 1.000 | True | FAIL |
| H1_SCRWindow_vol_excess | vol_excess | 105 | -0.000030 | -1.03 | 1.000 | False | FAIL |
| H2_Dec5_ret_excess | ret_excess | 75 | -0.000104 | -0.12 | 1.000 | True | FAIL |
| H2_Dec5_vol_excess | vol_excess | 75 | -0.000037 | -0.96 | 1.000 | True | FAIL |
| H3_Jan2_ret_excess | ret_excess | 30 | -0.000120 | -0.07 | 1.000 | False | FAIL |
| H3_Jan2_vol_excess | vol_excess | 30 | -0.000013 | -0.55 | 1.000 | False | FAIL |
| H4_SCRWindow_vs_RestOfDec_ret | ret_diff | 105 | 0.000390 | 0.54 | 1.000 | True | FAIL |
| H4_SCRWindow_vs_RestOfDec_vol | vol_diff | 105 | 0.000004 | 0.14 | 1.000 | False | FAIL |
| H5_fwd5after_SCRWindow_ret_excess | fwd5_ret_excess | 15 | 0.005493 | 1.40 | 1.000 | False | FAIL |
| H5_fwd5after_SCRWindow_vol_excess | fwd5_vol_excess | 15 | -0.000203 | -3.09 | 0.022 | False | PARTIAL (half-split sign disagrees) |
| H6_AnnualWindowCumReturn_excess | annual_cum_excess | 15 | -0.000973 | -0.27 | 1.000 | False | FAIL |
| H7a_AnnualWindow_EarlyEra_excess | annual_cum_excess | 8 | -0.001397 | nan | nan | True | FAIL |
| H7b_AnnualWindow_LateEra_excess | annual_cum_excess | 7 | -0.000489 | nan | nan | True | FAIL |

Best cell by |NW t|: H5_fwd5after_SCRWindow_vol_excess (fwd5_vol_excess), NW t=-3.09, bonf_p=0.022, n=15

Cells: 0 PASS, 1 PARTIAL, 12 FAIL (of 13 total).

## Annual compounded window returns (H6/H7 input, one obs/year)

| turn_year | cum_ret | excess_vs_expected |
|---|---|---|
| 2011 | 0.0186 | 0.0152 |
| 2012 | 0.0204 | 0.0170 |
| 2013 | 0.0018 | -0.0016 |
| 2014 | -0.0296 | -0.0330 |
| 2015 | -0.0230 | -0.0265 |
| 2016 | 0.0043 | 0.0009 |
| 2017 | 0.0106 | 0.0072 |
| 2018 | 0.0129 | 0.0095 |
| 2019 | 0.0034 | -0.0000 |
| 2020 | 0.0100 | 0.0066 |
| 2021 | 0.0143 | 0.0109 |
| 2022 | 0.0080 | 0.0046 |
| 2023 | -0.0088 | -0.0122 |
| 2024 | -0.0053 | -0.0087 |
| 2025 | -0.0011 | -0.0045 |

No cell cleared PASS, so no holdout check was run.
