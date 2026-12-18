# Pre-holiday effect (Ariel 1990) vs SPX same-day return

n=3928 trading days, 2011-05-03 to 2026-12-14 (repo standard SPX series, spy_gex_daily.csv; NYSE regular-holiday calendar from pandas_market_calendars, excludes one-off adhoc closures like Hurricane Sandy). PreHoliday event-days n=144, PostHoliday event-days n=144. See script docstring for pre-registered H1-H4.

Result: 0 PASS, 1 PARTIAL, 13 FAIL out of 14 cells (13 had a computable NW t-stat, Bonferroni m=13).

Best cell by |NW t|: H2_PreHoliday_Independence (family H2_preholiday_byholiday), n=16, NW t=+3.70, bonf_p=0.00278, sign_agree=True, verdict=FAIL (fragile to single-year exclusion / weak late-period holdout, not credible).

| hyp                                    | family                  |   n |         mean |       nw_t |       mean_H1 |     mean_H2 |         t_H1 |      t_H2 | sign_agree   |        raw_p |       bonf_p | verdict                                                                          |
|:---------------------------------------|:------------------------|----:|-------------:|-----------:|--------------:|------------:|-------------:|----------:|:-------------|-------------:|-------------:|:---------------------------------------------------------------------------------|
| H1_PreHoliday_any                      | H1_preholiday_any       | 144 |  0.000736483 |   1.39502  |   7.73479e-06 |  0.00144527 |   0.00914634 |   2.74236 | True         |   0.163009   |   1          | FAIL                                                                             |
| H2_PreHoliday_NewYears                 | H2_preholiday_byholiday |  15 | -0.00203755  |  -1.24955  |  -0.00100763  | -0.0032146  | nan          | nan       | True         |   0.211463   |   1          | FAIL                                                                             |
| H2_PreHoliday_MLK                      | H2_preholiday_byholiday |  15 |  0.000841024 |   0.718656 |   0.00054469  |  0.00117969 | nan          | nan       | True         |   0.472353   |   1          | FAIL                                                                             |
| H2_PreHoliday_Presidents               | H2_preholiday_byholiday |  15 |  0.00184894  |   0.945497 |   0.00485328  | -0.0015846  | nan          | nan       | False        |   0.344405   |   1          | FAIL                                                                             |
| H2_PreHoliday_GoodFriday               | H2_preholiday_byholiday |  15 |  0.00206957  |   1.88536  |   0.00170949  |  0.00238465 | nan          | nan       | True         |   0.0593813  |   0.771957   | FAIL                                                                             |
| H2_PreHoliday_Memorial                 | H2_preholiday_byholiday |  16 |  0.0027669   |   1.57976  |   0.000223739 |  0.00531006 | nan          | nan       | True         |   0.114162   |   1          | FAIL                                                                             |
| H2_PreHoliday_Juneteenth               | H2_preholiday_byholiday |   5 |  0.00184167  | nan        | nan           |  0.00184167 | nan          | nan       | False        | nan          | nan          | FAIL                                                                             |
| H2_PreHoliday_Independence             | H2_preholiday_byholiday |  16 |  0.00395335  |   3.7021   |   0.00277468  |  0.00513203 | nan          | nan       | True         |   0.00021382 |   0.00277966 | FAIL (fragile to single-year exclusion / weak late-period holdout, not credible) |
| H2_PreHoliday_Labor                    | H2_preholiday_byholiday |  16 | -0.00334626  |  -2.49404  |  -0.00411356  | -0.00257896 | nan          | nan       | True         |   0.0126298  |   0.164187   | PARTIAL                                                                          |
| H2_PreHoliday_Thanksgiving             | H2_preholiday_byholiday |  16 | -0.000227885 |  -0.160998 |  -0.00190774  |  0.00145197 | nan          | nan       | False        |   0.872095   |   1          | FAIL                                                                             |
| H2_PreHoliday_Christmas                | H2_preholiday_byholiday |  15 |  0.00037851  |   0.170884 |  -0.00279461  |  0.00400494 | nan          | nan       | False        |   0.864315   |   1          | FAIL                                                                             |
| H3_PostHoliday_any                     | H3_postholiday_any      | 144 | -0.000343676 |  -0.52201  |   0.00112848  | -0.00181583 |   1.2919     |  -2.36115 | False        |   0.601664   |   1          | FAIL                                                                             |
| H4_PreHoliday_isFriday_weekendConfound | H4_weekend_confound     |  78 |  0.000698354 |   1.18098  |   0.000512994 |  0.00089347 |   0.587483   |   1.18656 | True         |   0.237612   |   1          | FAIL                                                                             |
| H4_PreHoliday_notFriday_genuine        | H4_weekend_confound     |  66 |  0.000781544 |   0.978434 |  -0.000644212 |  0.00204436 |  -0.500372   |   2.57055 | False        |   0.32786    |   1          | FAIL                                                                             |

## Post-hoc robustness checks (disclosed, not pre-registered)

**H2_PreHoliday_Independence**: event-days by year = {2011: 1, 2012: 1, 2013: 1, 2014: 1, 2015: 1, 2016: 1, 2017: 1, 2018: 1, 2019: 1, 2020: 1, 2021: 1, 2022: 1, 2023: 1, 2024: 1, 2025: 1, 2026: 1}. Biggest single year = 2011 (6% of event-days). Excluding that year: n=15, NW t=+3.45. Late-period (last 20%) holdout: n=3, NW t=+nan. FRAGILE - downgraded to FAIL/not credible.



OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - treat as noise. Not moved to backtest_strategy stage.
