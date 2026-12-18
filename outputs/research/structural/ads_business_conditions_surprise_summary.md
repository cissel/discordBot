# Philadelphia Fed ADS Business Conditions Index vs SPX forward returns/vol

n=3884 trading days, 2011-05-02 to 2026-10-09. ADS index (Philadelphia Fed, fetchAdsIndex.py, most-current-vintage xlsx) merged onto the SPX trading calendar (spy_gex_daily.csv). See script docstring for pre-registered H1-H4.

Result: 0 PASS, 2 PARTIAL, 19 FAIL out of 21 cells (21 had a computable NW t-stat, Bonferroni m=21).

Best cell by |NW t|: H1_level_q5_best_fwd21excess (family H1_level), n=777, NW t=+4.43, bonf_p=0.000198, sign_agree=True, verdict=FAIL (fragile to 2020-21 exclusion / weak pre-2016 holdout, not credible).

| hyp                             | family      |   n |         mean |      nw_t |      mean_H1 |      mean_H2 |       t_H1 |      t_H2 | sign_agree   |       raw_p |      bonf_p | verdict                                                                   |
|:--------------------------------|:------------|----:|-------------:|----------:|-------------:|-------------:|-----------:|----------:|:-------------|------------:|------------:|:--------------------------------------------------------------------------|
| H1_level_q1_worst_fwd5excess    | H1_level    | 777 | -0.0013465   | -0.737939 |  6.78383e-05 | -0.0022555   |  0.0431901 | -0.800566 | False        | 0.460552    | 1           | FAIL                                                                      |
| H1_level_q1_worst_fwd21excess   | H1_level    | 777 | -0.00403434  | -0.998483 | -0.00886683  | -0.000928473 | -2.39115   | -0.150699 | True         | 0.318045    | 1           | FAIL                                                                      |
| H1_level_q2_fwd5excess          | H1_level    | 777 |  0.000429793 |  0.319225 | -0.000888112 |  0.00222439  | -0.487661  |  1.13426  | False        | 0.749556    | 1           | FAIL                                                                      |
| H1_level_q2_fwd21excess         | H1_level    | 777 |  0.00097592  |  0.303727 | -0.00104832  |  0.00373233  | -0.272676  |  0.683048 | False        | 0.761336    | 1           | FAIL                                                                      |
| H1_level_q3_fwd5excess          | H1_level    | 776 | -0.000930787 | -0.710156 | -0.00332082  |  0.00120275  | -1.72153   |  0.690484 | False        | 0.477608    | 1           | FAIL                                                                      |
| H1_level_q3_fwd21excess         | H1_level    | 776 |  0.00175947  |  0.635079 | -0.00207026  |  0.00517821  | -0.557452  |  1.29566  | False        | 0.525377    | 1           | FAIL                                                                      |
| H1_level_q4_fwd5excess          | H1_level    | 777 | -0.00138271  | -1.11083  | -0.000341037 | -0.00283913  | -0.21575   | -1.42626  | True         | 0.266642    | 1           | FAIL                                                                      |
| H1_level_q4_fwd21excess         | H1_level    | 777 | -0.00891294  | -2.61012  | -0.00578374  | -0.0135153   | -1.41607   | -2.3051   | True         | 0.00905116  | 0.190074    | PARTIAL                                                                   |
| H1_level_q5_best_fwd5excess     | H1_level    | 777 |  0.00322901  |  2.60189  |  0.00162471  |  0.004695    |  0.976839  |  2.60113  | True         | 0.00927124  | 0.194696    | PARTIAL                                                                   |
| H1_level_q5_best_fwd21excess    | H1_level    | 777 |  0.0100306   |  4.43038  |  0.00580475  |  0.0138922   |  2.3195    |  3.84031  | True         | 9.40652e-06 | 0.000197537 | FAIL (fragile to 2020-21 exclusion / weak pre-2016 holdout, not credible) |
| H2_chg5_q1_falling_fwd5excess   | H2_momentum | 776 |  0.00101131  |  0.576217 |  0.00170001  |  0.000628999 |  1.21785   |  0.240388 | True         | 0.564469    | 1           | FAIL                                                                      |
| H2_chg5_q1_falling_fwd21excess  | H2_momentum | 776 |  0.00204846  |  0.460358 |  0.00342285  |  0.00128552  |  0.802592  |  0.197926 | True         | 0.64526     | 1           | FAIL                                                                      |
| H2_chg5_q2_fwd5excess           | H2_momentum | 776 | -0.000553916 | -0.399199 | -0.0005549   | -0.00055282  | -0.32303   | -0.250077 | True         | 0.689747    | 1           | FAIL                                                                      |
| H2_chg5_q2_fwd21excess          | H2_momentum | 776 | -0.00292882  | -0.953358 |  0.00131199  | -0.00765495  |  0.415369  | -1.42512  | False        | 0.340409    | 1           | FAIL                                                                      |
| H2_chg5_q3_fwd5excess           | H2_momentum | 775 | -0.000719864 | -0.649769 | -0.000948174 | -0.000393503 | -0.664045  | -0.221382 | True         | 0.515842    | 1           | FAIL                                                                      |
| H2_chg5_q3_fwd21excess          | H2_momentum | 775 | -0.00408076  | -1.39385  | -0.00503108  | -0.00267834  | -1.43239   | -0.530414 | True         | 0.163364    | 1           | FAIL                                                                      |
| H2_chg5_q4_fwd5excess           | H2_momentum | 776 | -0.000673542 | -0.519753 | -0.000523136 | -0.000891322 | -0.293516  | -0.482734 | True         | 0.603236    | 1           | FAIL                                                                      |
| H2_chg5_q4_fwd21excess          | H2_momentum | 776 | -0.00337571  | -1.35399  | -0.00896218  |  0.00486927  | -2.49969   |  1.72118  | False        | 0.175738    | 1           | FAIL                                                                      |
| H2_chg5_q5_rising_fwd5excess    | H2_momentum | 776 |  0.000958725 |  0.748955 | -0.00207593  |  0.0032761   | -1.02257   |  2.06168  | False        | 0.453885    | 1           | FAIL                                                                      |
| H2_chg5_q5_rising_fwd21excess   | H2_momentum | 776 |  0.00855286  |  3.00244  |  0.00228128  |  0.0133421   |  0.613422  |  3.28933  | True         | 0.00267825  | 0.0562432   | FAIL (fragile to 2020-21 exclusion / weak pre-2016 holdout, not credible) |
| H4_worstQuintile_fwd21rv_excess | H4_vol      | 777 |  0.0223223   |  1.84785  | -0.0190037   |  0.0488828   | -3.54538   |  2.58068  | False        | 0.0646241   | 1           | FAIL                                                                      |

## Post-hoc robustness checks (disclosed, not pre-registered)

**H1_level_q5_best_fwd21excess**: event-days by year = {2011: 55, 2012: 67, 2013: 38, 2014: 89, 2016: 17, 2017: 74, 2018: 31, 2019: 6, 2020: 143, 2021: 167, 2022: 20, 2023: 33, 2024: 26, 2025: 11}. 40% of event-days fall in 2020-2021 (COVID crash + V-shaped recovery, a single non-independent macro episode). Excluding 2020-2021: n=467, NW t=+1.69 (vs full-sample cell NW t above). Pre-2016 holdout: n=249, NW t=+1.40. FRAGILE - drops below the |t|>=2.0 bar on at least one of these checks, downgraded to FAIL/not credible, same treatment as dollar_regime_fx_study.py far_below cell.

**H2_chg5_q5_rising_fwd21excess**: event-days by year = {2011: 53, 2012: 43, 2013: 52, 2014: 35, 2015: 24, 2016: 48, 2017: 51, 2018: 30, 2019: 58, 2020: 71, 2021: 70, 2022: 54, 2023: 44, 2024: 73, 2025: 69, 2026: 1}. 18% of event-days fall in 2020-2021 (COVID crash + V-shaped recovery, a single non-independent macro episode). Excluding 2020-2021: n=635, NW t=+1.75 (vs full-sample cell NW t above). Pre-2016 holdout: n=207, NW t=+1.06. FRAGILE - drops below the |t|>=2.0 bar on at least one of these checks, downgraded to FAIL/not credible, same treatment as dollar_regime_fx_study.py far_below cell.



OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - treat as noise until an independent holdout or additional data confirms it. Not moved to backtest_strategy stage.
