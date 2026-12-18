# Halloween indicator / Sell-in-May seasonality vs SPX forward returns

n=3876 trading days, 2011-05-02 to 2026-09-29 (repo standard SPX series, spy_gex_daily.csv -- no new data fetch needed). See script docstring for pre-registered H1-H3.

Result: 1 PASS, 2 PARTIAL, 13 FAIL out of 16 cells (16 had a computable NW t-stat, Bonferroni m=16).

Best cell by |NW t|: H3_month06_Jun_fwd21excess (family H3_monthofyear), n=337, NW t=+4.51, bonf_p=0.000105, sign_agree=True, verdict=PASS.

| hyp                        | family          |    n |         mean |       nw_t |      mean_H1 |     mean_H2 |      t_H1 |      t_H2 | sign_agree   |       raw_p |      bonf_p | verdict                                                                          |
|:---------------------------|:----------------|-----:|-------------:|-----------:|-------------:|------------:|----------:|----------:|:-------------|------------:|------------:|:---------------------------------------------------------------------------------|
| H1_winter_fwd21excess      | H1_regime_fwd21 | 1850 | -0.00049848  | -0.196256  |  0.000624297 | -0.00158778 |  0.251565 | -0.362331 | False        | 0.84441     | 1           | FAIL                                                                             |
| H1_summer_fwd21excess      | H1_regime_fwd21 | 2026 |  0.000455177 |  0.242002  | -0.00496258  |  0.00602478 | -1.92312  |  2.2531   | False        | 0.808779    | 1           | FAIL                                                                             |
| H2_winter_fwd63excess      | H2_regime_fwd63 | 1850 |  0.000246606 |  0.0638222 |  0.00388159  | -0.00327999 |  1.11197  | -0.482339 | False        | 0.949112    | 1           | FAIL                                                                             |
| H2_summer_fwd63excess      | H2_regime_fwd63 | 1984 | -0.00022995  | -0.0793859 | -0.0145576   |  0.0151457  | -3.45293  |  4.24399  | False        | 0.936726    | 1           | FAIL                                                                             |
| H3_month01_Jan_fwd21excess | H3_monthofyear  |  304 |  0.00305952  |  0.75172   |  0.00446792  |  0.0016877  |  0.811488 |  0.285831 | True         | 0.452219    | 1           | FAIL                                                                             |
| H3_month02_Feb_fwd21excess | H3_monthofyear  |  288 | -0.0188819   | -2.01638   |  0.0119789   | -0.046112   |  2.30487  | -3.05542  | False        | 0.0437604   | 0.700166    | PARTIAL                                                                          |
| H3_month03_Mar_fwd21excess | H3_monthofyear  |  326 |  0.00340257  |  0.555567  | -0.00656883  |  0.0120065  | -1.99113  |  1.11086  | False        | 0.578507    | 1           | FAIL                                                                             |
| H3_month04_Apr_fwd21excess | H3_monthofyear  |  311 |  0.00398798  |  0.702325  | -0.00162865  |  0.00889407 | -0.35494  |  0.910828 | False        | 0.482476    | 1           | FAIL                                                                             |
| H3_month05_May_fwd21excess | H3_monthofyear  |  339 |  0.00116443  |  0.279578  | -0.00998615  |  0.0125141  | -2.11765  |  2.03216  | False        | 0.779801    | 1           | FAIL                                                                             |
| H3_month06_Jun_fwd21excess | H3_monthofyear  |  337 |  0.0123844   |  4.50769   |  0.008472    |  0.0164146  |  2.68347  |  3.75477  | True         | 6.55379e-06 | 0.000104861 | PASS                                                                             |
| H3_month07_Jul_fwd21excess | H3_monthofyear  |  339 | -0.00663885  | -1.19694   | -0.0193379   |  0.00583738 | -2.32371  |  0.885743 | False        | 0.231331    | 1           | FAIL                                                                             |
| H3_month08_Aug_fwd21excess | H3_monthofyear  |  354 | -0.00964272  | -2.43816   | -0.0067115   | -0.0126409  | -1.46436  | -1.96543  | True         | 0.0147624   | 0.236198    | PARTIAL                                                                          |
| H3_month09_Sep_fwd21excess | H3_monthofyear  |  326 | -0.00703843  | -1.61484   | -0.00629854  | -0.00776929 | -0.974172 | -1.33816  | True         | 0.106344    | 1           | FAIL                                                                             |
| H3_month10_Oct_fwd21excess | H3_monthofyear  |  331 |  0.0130288   |  2.98548   |  0.00359568  |  0.02374    |  0.558636 |  4.78406  | True         | 0.00283134  | 0.0453014   | FAIL (fragile to single-year exclusion / weak late-period holdout, not credible) |
| H3_month11_Nov_fwd21excess | H3_monthofyear  |  306 |  0.00246318  |  0.597315  | -0.00452855  |  0.0105381  | -0.741263 |  2.1359   | False        | 0.550297    | 1           | FAIL                                                                             |
| H3_month12_Dec_fwd21excess | H3_monthofyear  |  315 |  0.00153164  |  0.319316  |  0.0015188   |  0.00154594 |  0.202831 |  0.272463 | True         | 0.749487    | 1           | FAIL                                                                             |

## Post-hoc robustness checks (disclosed, not pre-registered)

**H3_month06_Jun_fwd21excess**: event-days by year = {2011: 22, 2012: 21, 2013: 20, 2014: 21, 2015: 22, 2016: 22, 2017: 22, 2018: 21, 2019: 20, 2020: 22, 2021: 22, 2022: 21, 2023: 21, 2024: 19, 2025: 20, 2026: 21}. Biggest single year = 2011 (7% of event-days). Excluding that year: n=315, NW t=+4.11. Late-period (last 20%) holdout: n=60, NW t=+2.32. Robust to both checks.

**H3_month10_Oct_fwd21excess**: event-days by year = {2011: 21, 2012: 21, 2013: 23, 2014: 23, 2015: 22, 2016: 21, 2017: 22, 2018: 23, 2019: 23, 2020: 22, 2021: 21, 2022: 21, 2023: 22, 2024: 23, 2025: 23}. Biggest single year = 2013 (7% of event-days). Excluding that year: n=308, NW t=+2.60. Late-period (last 20%) holdout: n=68, NW t=+1.62. FRAGILE - downgraded to FAIL/not credible.



## Supplementary: classic non-overlapping discrete-period test (Bouman-Jacobsen form, NOT in Bonferroni count -- disclosed for literature comparability only)

Winter periods (n=15): mean cumulative return +6.83%. Summer periods (n=16): mean cumulative return +5.35%. Welch t-test: t=+0.47, p=0.641.


OVERALL VERDICT: PASS. At least one cell clears the full bar and survives post-hoc robustness checks. Flag for backtest_strategy stage before any further action.
