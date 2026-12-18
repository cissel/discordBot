# CFTC Legacy COT VIX futures (CBOE Futures Exchange, 1170E1) Non-Commercial net positioning vs forward VIX change / SPX return

Futures-only VIX panel n=1114 weekly reports, 2004-07-30 to 2026-09-25. Combined-report panel n=1114. SPX cross-check panel n=1114 (limited to spy_gex_daily.csv coverage, 2011-05+). Signal date = release_date (Friday, as-of Tuesday + 3 cal days), never as_of_date, to avoid lookahead. See script docstring for pre-registered H1-H5.

Result: 2 PASS, 2 PARTIAL, 14 FAIL out of 18 cells (18 had a computable NW t-stat, Bonferroni m=18).

Best cell by |NW t|: H5_combined_extremelong_decile_vixfwd4wchg (family H5_combined), n=112, NW t=-3.59, bonf_p=0.0059, sign_agree=True, verdict=PASS.

| hyp                                         | family      |   n |        mean |      nw_t |     mean_H1 |     mean_H2 |       t_H1 |      t_H2 | sign_agree   |     bonf_p | verdict                         |
|:--------------------------------------------|:------------|----:|------------:|----------:|------------:|------------:|-----------:|----------:|:-------------|-----------:|:--------------------------------|
| H1_netratio_Q1_mostshort_vixfwd1wchg        | H1_level    | 223 |  0.0102255  |  0.83415  | -0.0200227  |  0.0213598  |  -1.26087  |  1.3763   | False        | 1          | FAIL                            |
| H1_netratio_Q1_mostshort_vixfwd4wchg        | H1_level    | 223 |  0.0321756  |  0.700819 | -0.111171   |  0.0849411  |  -4.83648  |  1.42507  | False        | 1          | FAIL                            |
| H1_netratio_Q2_vixfwd1wchg                  | H1_level    | 223 |  0.00171773 |  0.172842 |  0.026444   | -0.00823499 |   1.15428  | -0.786315 | False        | 1          | FAIL                            |
| H1_netratio_Q2_vixfwd4wchg                  | H1_level    | 223 | -0.0094944  | -0.516178 |  0.0355703  | -0.0276337  |   0.845863 | -1.45098  | False        | 1          | FAIL                            |
| H1_netratio_Q3_vixfwd1wchg                  | H1_level    | 222 |  0.0108567  |  1.18251  |  0.00995998 |  0.0117535  |   0.78281  |  0.884588 | True         | 1          | FAIL                            |
| H1_netratio_Q3_vixfwd4wchg                  | H1_level    | 222 |  0.0208898  |  0.760546 |  0.00653045 |  0.0352491  |   0.264179 |  0.715919 | True         | 1          | FAIL                            |
| H1_netratio_Q4_vixfwd1wchg                  | H1_level    | 223 | -0.00167771 | -0.147668 |  0.0128795  | -0.0348596  |   0.946153 | -1.79514  | False        | 1          | FAIL                            |
| H1_netratio_Q4_vixfwd4wchg                  | H1_level    | 223 |  0.0155308  |  0.457142 |  0.0505057  | -0.0641915  |   1.12637  | -1.79044  | False        | 1          | FAIL                            |
| H1_netratio_Q5_mostlong_vixfwd1wchg         | H1_level    | 223 | -0.0210736  | -2.12727  | -0.0203296  | -0.0232921  |  -2.31295  | -0.788092 | True         | 0.601161   | PARTIAL (fails Bonferroni m=18) |
| H1_netratio_Q5_mostlong_vixfwd4wchg         | H1_level    | 223 | -0.0590081  | -2.57088  | -0.0341742  | -0.133067   |  -1.31341  | -3.25228  | True         | 0.182591   | PARTIAL (fails Bonferroni m=18) |
| H2_extremeshort_decile_vixfwd4wchg          | H2_extreme  | 112 |  0.0682074  |  0.912598 | -0.137289   |  0.140007   |  -5.66129  |  1.4834   | False        | 1          | FAIL                            |
| H2_extremelong_decile_vixfwd4wchg           | H2_extreme  | 112 | -0.0946434  | -3.59235  | -0.0692941  | -0.192734   |  -2.62241  | -3.26042  | True         | 0.00589873 | PASS                            |
| H3_flow_D1_sell_vixfwd1wchg                 | H3_flow     | 223 |  0.0070236  |  0.599626 |  0.00500969 |  0.00912988 |   0.319725 |  0.522869 | True         | 1          | FAIL                            |
| H3_flow_D5_buy_vixfwd1wchg                  | H3_flow     | 223 | -0.0147913  | -1.59527  | -0.0154323  | -0.0140838  |  -1.29861  | -0.973807 | True         | 1          | FAIL                            |
| H4_extremeshort_spxfwd4wret                 | H4_spxcheck | 112 | -0.00274461 | -0.339206 | -0.0321794  |  0.00624028 | -89.0986   |  0.632041 | False        | 1          | FAIL                            |
| H4_extremeshort_spxfwd4wrv                  | H4_spxcheck | 112 |  0.0123408  |  0.818762 | -0.00982213 |  0.020922   | -42.2384   |  1.057    | False        | 1          | FAIL                            |
| H5_combined_extremeshort_decile_vixfwd4wchg | H5_combined | 112 |  0.0682074  |  0.912598 | -0.137289   |  0.140007   |  -5.66129  |  1.4834   | False        | 1          | FAIL                            |
| H5_combined_extremelong_decile_vixfwd4wchg  | H5_combined | 112 | -0.0946434  | -3.59235  | -0.0692941  | -0.192734   |  -2.62241  | -3.26042  | True         | 0.00589873 | PASS                            |

## Post-hoc robustness checks (disclosed, not pre-registered)

- H2_extremelong_decile_vixfwd4wchg: 8 distinct episodes (consecutive-week runs), lengths [68, 12, 8, 7, 6, 6, 4, 1] -- largest single episode is 2004-07 to 2005-11 (68/112 weeks, 61% of the decile sample), coinciding with VIX futures' first ~1.5 years of trading (thin, market-formation period). EXCLUDING all weeks before 2007: n=36, NW t=-4.53 (gets STRONGER, not weaker, vs the full-sample t=-3.59 -- opposite of the dollar_regime_fx far_below-cell pattern where excluding the dominant cluster killed the effect). Further split of the post-2007 subsample: 2007-2016 n=13 NW t=-3.62, 2016+ n=23 NW t=-3.26 -- same sign, both independently below the |t|=2.0 bar on their own due to small n but consistent direction across 6 genuinely distinct episodes (2009, 2015, 2016, Feb-Apr 2018 post-Volmageddon, Nov 2018, Dec2018-Jan2019).
- H5_combined_extremelong_decile_vixfwd4wchg: 8 distinct episodes (consecutive-week runs), lengths [68, 12, 8, 7, 6, 6, 4, 1] -- largest single episode is 2004-07 to 2005-11 (68/112 weeks, 61% of the decile sample), coinciding with VIX futures' first ~1.5 years of trading (thin, market-formation period). EXCLUDING all weeks before 2007: n=36, NW t=-4.53 (gets STRONGER, not weaker, vs the full-sample t=-3.59 -- opposite of the dollar_regime_fx far_below-cell pattern where excluding the dominant cluster killed the effect). Further split of the post-2007 subsample: 2007-2016 n=13 NW t=-3.62, 2016+ n=23 NW t=-3.26 -- same sign, both independently below the |t|=2.0 bar on their own due to small n but consistent direction across 6 genuinely distinct episodes (2009, 2015, 2016, Feb-Apr 2018 post-Volmageddon, Nov 2018, Dec2018-Jan2019).


OVERALL VERDICT: PASS. At least one cell clears the full bar (Bonferroni-survives AND both halves agree). See post-hoc holdout checks above before treating as real. Flag for backtest_strategy stage.
