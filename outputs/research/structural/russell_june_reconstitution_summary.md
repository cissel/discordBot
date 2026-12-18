# Russell US Indexes June reconstitution day effect on SPX

n=3906 trading days 2011-05-03 to 2026-11-11 (SPX). ReconFri events: 16. RegularOpExFri control events: 125.

Recon dates used: 2011-06-24, 2012-06-22, 2013-06-28, 2014-06-27, 2015-06-26, 2016-06-24, 2017-06-23, 2018-06-22, 2019-06-28, 2020-06-26, 2021-06-25, 2022-06-24, 2023-06-23, 2024-06-28, 2025-06-27, 2026-06-26

Bonferroni m=12. Overall verdict: **PARTIAL**

| Hyp | Metric | n | mean | NW t | bonf_p | sign_agree | verdict |
|---|---|---|---|---|---|---|---|
| H1_ReconFri_ret_excess | ret_excess | 16 | -0.002461 | -0.98 | 1.000 | False | FAIL |
| H1_ReconFri_vol_excess | vol_excess | 16 | 0.000081 | 1.56 | 1.000 | False | FAIL |
| H2_PreReconFri_ret_excess | ret_excess | 16 | 0.001136 | 0.54 | 1.000 | False | FAIL |
| H2_PreReconFri_vol_excess | vol_excess | 16 | -0.000048 | -2.11 | 0.419 | False | PARTIAL (half-split sign disagrees) |
| H3_PostReconFri_ret_excess | ret_excess | 16 | -0.001582 | -0.59 | 1.000 | False | FAIL |
| H3_PostReconFri_vol_excess | vol_excess | 16 | -0.000005 | -0.16 | 1.000 | False | FAIL |
| H4_ReconFri_vs_RegularOpExFri_ret | ret_diff | 16 | -0.002495 | -1.00 | 1.000 | False | FAIL |
| H4_ReconFri_vs_RegularOpExFri_vol | vol_diff | 16 | 0.000121 | 2.34 | 0.234 | False | PARTIAL (half-split sign disagrees) |
| H5_ReconWeek_ret_excess | ret_excess | 78 | -0.000081 | -0.09 | 1.000 | False | FAIL |
| H5_ReconWeek_vol_excess | vol_excess | 78 | -0.000022 | -0.89 | 1.000 | True | FAIL |
| H6_fwd5after_ReconFri_ret_excess | fwd5_ret_excess | 16 | 0.012658 | 3.05 | 0.027 | False | PARTIAL (half-split sign disagrees) |
| H6_fwd5after_ReconFri_vol_excess | fwd5_vol_excess | 16 | -0.000184 | -3.06 | 0.027 | False | PARTIAL (half-split sign disagrees) |

Best cell by |NW t|: H6_fwd5after_ReconFri_vol_excess (fwd5_vol_excess), NW t=-3.06, bonf_p=0.027, n=16

Cells: 0 PASS, 4 PARTIAL, 8 FAIL (of 12 total).

No cell cleared PASS, so no holdout check was run.
