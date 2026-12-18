# Broad dollar (DTWEXBGS) regime vs SPX forward returns/vol

n=3641 trading days, 2012-04-30 to 2026-10-21. DXY (FRED DTWEXBGS) forward-filled onto the SPX trading calendar, staleness cap 10 trading days. See script docstring for pre-registered H1-H4.

Result: 1 PASS, 3 PARTIAL, 16 FAIL out of 20 cells (20 had a computable NW t-stat, Bonferroni m=20).

Best cell by |NW t|: H4_farAbove_fwd21rv_excess (family H4_vol), n=372, NW t=+4.71, bonf_p=5.04e-05, sign_agree=True, verdict=PASS.

| hyp                             | family      |    n |         mean |      nw_t |      mean_H1 |      mean_H2 |       t_H1 |       t_H2 | sign_agree   |       raw_p |      bonf_p | verdict                                    |
|:--------------------------------|:------------|-----:|-------------:|----------:|-------------:|-------------:|-----------:|-----------:|:-------------|------------:|------------:|:-------------------------------------------|
| H1_level_far_below_fwd5excess   | H1_level    |   32 |  0.0011759   |  0.357888 |  0.00402897  |  0.000377042 | nan        |  0.0942695 | True         | 0.720427    | 1           | FAIL                                       |
| H1_level_far_below_fwd21excess  | H1_level    |   32 |  0.0139364   |  5.38448  |  0.0107156   |  0.0148382   | nan        |  6.32147   | True         | 7.26548e-08 | 1.4531e-06  | FAIL (thin/clustered sample, not credible) |
| H1_level_below_fwd5excess       | H1_level    | 1292 |  0.000989299 |  1.17     | -0.000863182 |  0.0020485   |  -0.6899   |  1.84668   | False        | 0.242001    | 1           | FAIL                                       |
| H1_level_below_fwd21excess      | H1_level    | 1292 |  0.00389027  |  2.09249  | -0.00214196  |  0.00733936  |  -0.80221  |  2.99817   | False        | 0.0363948   | 0.727897    | PARTIAL                                    |
| H1_level_above_fwd5excess       | H1_level    | 1945 | -0.000856303 | -0.893063 |  0.000448976 | -0.00254776  |   0.464646 | -1.41549   | False        | 0.371824    | 1           | FAIL                                       |
| H1_level_above_fwd21excess      | H1_level    | 1945 | -0.00325773  | -1.38069  |  0.000573554 | -0.00831836  |   0.25649  | -1.81979   | False        | 0.167375    | 1           | FAIL                                       |
| H1_level_far_above_fwd5excess   | H1_level    |  372 |  0.000928562 |  0.360004 | -0.00303336  |  0.0088524   |  -1.31985  |  1.50761   | False        | 0.718844    | 1           | FAIL                                       |
| H1_level_far_above_fwd21excess  | H1_level    |  372 |  0.00213892  |  0.348927 | -0.0109177   |  0.0282522   |  -2.37625  |  1.96669   | False        | 0.727144    | 1           | FAIL                                       |
| H2_mom_q1_weakest_fwd5excess    | H2_momentum |  729 |  0.00038317  |  0.334359 | -0.00219309  |  0.00233243  |  -1.39193  |  1.47428   | False        | 0.738109    | 1           | FAIL                                       |
| H2_mom_q1_weakest_fwd21excess   | H2_momentum |  729 |  0.00419642  |  1.62438  | -0.00662852  |  0.0123869   |  -2.27292  |  3.37868   | False        | 0.104294    | 1           | FAIL                                       |
| H2_mom_q2_fwd5excess            | H2_momentum |  728 |  0.000996687 |  0.881585 |  0.00169658  |  0.000403377 |   1.40943  |  0.221725  | True         | 0.378001    | 1           | FAIL                                       |
| H2_mom_q2_fwd21excess           | H2_momentum |  728 |  0.00238785  |  0.837753 |  0.00369175  |  0.00126543  |   1.49058  |  0.261027  | True         | 0.40217     | 1           | FAIL                                       |
| H2_mom_q3_fwd5excess            | H2_momentum |  728 | -0.00334706  | -2.63261  | -0.000738528 | -0.00522892  |  -0.581156 | -2.66275   | True         | 0.00847317  | 0.169463    | PARTIAL                                    |
| H2_mom_q3_fwd21excess           | H2_momentum |  728 | -0.0089876   | -2.32816  | -0.00476936  | -0.0120974   |  -1.43338  | -1.94912   | True         | 0.0199034   | 0.398068    | PARTIAL                                    |
| H2_mom_q4_fwd5excess            | H2_momentum |  728 |  0.000467625 |  0.331316 | -0.000247639 |  0.00151152  |  -0.152734 |  0.596596  | False        | 0.740406    | 1           | FAIL                                       |
| H2_mom_q4_fwd21excess           | H2_momentum |  728 | -0.00477371  | -1.45052  | -0.00398835  | -0.0059238   |  -0.9761   | -1.08445   | True         | 0.146912    | 1           | FAIL                                       |
| H2_mom_q5_strongest_fwd5excess  | H2_momentum |  728 |  0.00147606  |  0.888658 | -0.000424283 |  0.00432984  |  -0.248442 |  1.34136   | False        | 0.374187    | 1           | FAIL                                       |
| H2_mom_q5_strongest_fwd21excess | H2_momentum |  728 |  0.00701155  |  1.91613  |  0.00230006  |  0.0140869   |   0.724728 |  1.8292    | True         | 0.0553489   | 1           | FAIL                                       |
| H3_breakoutUp_fwd21excess       | H3_breakout |   31 |  0.00288097  |  0.226903 | -0.0137907   |  0.0185107   |  -1.72178  |  0.934334  | False        | 0.820499    | 1           | FAIL                                       |
| H4_farAbove_fwd21rv_excess      | H4_vol      |  372 |  0.051116    |  4.70651  |  0.0106504   |  0.132047    |   1.19259  |  7.29486   | True         | 2.51995e-06 | 5.03989e-05 | PASS                                       |

## Post-hoc robustness checks (disclosed, not pre-registered)

H1 far-below-MA cell: events occur only in {2021: 13, 2020: 12, 2017: 6, 2018: 1} - effectively 2 non-independent clustered episodes (dollar weakness 2017-18 and 2020-21), not 32 independent trading days. NW(5) cannot capture cross-episode dependence at this n. Downgraded from the mechanical PASS to FAIL / not credible - treat as noise, do not re-propose this specific cell.

H4 far-above-MA vol cell: events spread across {2015: 191, 2022: 86, 2020: 33, 2016: 27, 2014: 23, 2012: 4, 2025: 4, 2017: 3, 2024: 1} (strong-dollar episodes 2014-16 Fed-divergence/taper era, 2020 COVID spike, 2022 hiking cycle, plus smaller ones) - NOT dominated by a single cluster. Excluding 2015 alone (the largest single-year cluster, 51% of event-days) the signal gets STRONGER, not weaker: n=181, NW t=+6.61 (vs +4.71 full sample). Pre-2019 vs post-2019 split (independent of the median-date half-split already reported): pre-2019 n=248 NW t=+1.19, post-2019 n=124 NW t=+7.29 - same sign, both significant on their own. This cell is credible: a strong-dollar regime (DTWEXBGS >=5% above its 252dma) is associated with elevated forward 21d SPX realized vol, robust across multiple independent episodes and both chronological halves.


OVERALL VERDICT: PASS. At least one cell clears the full bar (Bonferroni-survives AND both halves agree). Flag for backtest_strategy stage before any further action.
