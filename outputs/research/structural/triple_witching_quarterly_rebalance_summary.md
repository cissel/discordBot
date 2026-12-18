# Triple/quad-witching quarterly rebalance effect on SPX

n=3898 trading days 2011-05-03 to 2026-10-30 (SPX). TripleWitchFri events: 62. RegularOpExFri events: 124.

Bonferroni m=12. Overall verdict: **PASS**

| Hyp | Metric | n | mean | NW t | bonf_p | sign_agree | verdict |
|---|---|---|---|---|---|---|---|
| H1_TripleWitchFri_ret_excess | ret_excess | 62 | -0.002817 | -2.26 | 0.286 | True | PARTIAL (fails Bonferroni m=12) |
| H1_TripleWitchFri_vol_excess | vol_excess | 62 | -0.000031 | -1.07 | 1.000 | False | FAIL |
| H2_RegularOpExFri_ret_excess | ret_excess | 124 | -0.000067 | -0.09 | 1.000 | False | FAIL |
| H2_RegularOpExFri_vol_excess | vol_excess | 124 | -0.000040 | -2.94 | 0.039 | True | PASS |
| H3_TripleWitchFri_vs_RegularOpExFri_ret | ret_diff | 62 | -0.002750 | -2.21 | 0.329 | True | PARTIAL (fails Bonferroni m=12) |
| H3_TripleWitchFri_vs_RegularOpExFri_vol | vol_diff | 62 | 0.000009 | 0.30 | 1.000 | False | FAIL |
| H4_PreTripleWitch_ret_excess | ret_excess | 62 | 0.000246 | 0.21 | 1.000 | False | FAIL |
| H4_PreTripleWitch_vol_excess | vol_excess | 62 | -0.000015 | -0.52 | 1.000 | False | FAIL |
| H5_PostTripleWitch_ret_excess | ret_excess | 62 | -0.000292 | -0.22 | 1.000 | False | FAIL |
| H5_PostTripleWitch_vol_excess | vol_excess | 62 | -0.000031 | -1.56 | 1.000 | True | FAIL |
| H6_TripleWitchWeek_vs_RegularOpExWeek_ret | ret_diff | 307 | -0.000036 | -0.06 | 1.000 | False | FAIL |
| H6_TripleWitchWeek_vs_RegularOpExWeek_vol | vol_diff | 307 | 0.000081 | 1.24 | 1.000 | False | FAIL |

Best cell by |NW t|: H2_RegularOpExFri_vol_excess (vol_excess), NW t=-2.94, bonf_p=0.039, n=124

Cells: 1 PASS, 2 PARTIAL, 9 FAIL (of 12 total).

## Holdout check (pre-2016 vs 2016+)

- {'hyp': 'RegularOpExFri', 'metric': 'ret_sq', 'n_pre2016': 37, 'n_2016plus': 87, 't_pre2016': -1.3176476424623642, 't_2016plus': -2.811779359191516, 'sign_agree_holdout': True}
