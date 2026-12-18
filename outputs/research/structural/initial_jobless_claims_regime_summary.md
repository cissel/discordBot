# FRED ICSA weekly initial jobless claims (level z-score + momentum) vs SPX forward return/vol

n=3900 trading days, 2011-05-02 to 2026-11-02 (bounded by spy_gex_daily.csv SPX series start ~2011-05; ICSA itself available back to 1967-01). fetchJoblessClaims.py (new, FRED ICSA, 3126 weekly obs) merged onto the SPX calendar, publication lag = week_end_date + 5 calendar days (release_date), merge_asof backward so no lookahead. 4-week moving average (claims4wma) used throughout to kill weekly noise (Sahm-rule convention). Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). See script docstring for H1-H4.

Result: 0 PASS, 1 PARTIAL, 1 mechanically-PASSing-but-downgraded, 23 FAIL out of 25 cells (25 had a computable NW t-stat, Bonferroni m=25).

Best cell by |NW t|: H1_level_q5_highest_fwd21excess (family H1_level), n=779, NW t=+3.06, bonf_p=0.0557, sign_agree=True, verdict=PASS_downgraded.

| hyp                              | family      |   n |         mean |       nw_t |      mean_H1 |      mean_H2 |       t_H1 |       t_H2 | sign_agree   |     raw_p |    bonf_p | verdict         |
|:---------------------------------|:------------|----:|-------------:|-----------:|-------------:|-------------:|-----------:|-----------:|:-------------|----------:|----------:|:----------------|
| H1_level_q1_lowest_fwd21excess   | H1_level    | 780 | -0.00614209  | -1.87218   | -0.00331046  | -0.0265596   | -0.977561  | -4.07016   | True         | 0.0611823 | 1         | FAIL            |
| H1_level_q1_lowest_fwd63excess   | H1_level    | 780 | -0.0144251   | -1.54253   | -0.0141611   | -0.0173418   | -1.37383   | -1.41582   | True         | 0.122944  | 1         | FAIL            |
| H1_level_q2_fwd21excess          | H1_level    | 780 |  0.00150355  |  0.365684  |  0.000540211 |  0.00790691  |  0.125796  |  0.617754  | True         | 0.714601  | 1         | FAIL            |
| H1_level_q2_fwd63excess          | H1_level    | 780 |  0.000506671 |  0.0653128 | -0.00269685  |  0.0238614   | -0.328774  |  2.5002    | False        | 0.947925  | 1         | FAIL            |
| H1_level_q3_fwd21excess          | H1_level    | 784 | -0.00223715  | -0.366896  | -0.00371333  |  0.00108884  | -0.588368  |  0.079298  | False        | 0.713696  | 1         | FAIL            |
| H1_level_q3_fwd63excess          | H1_level    | 784 |  0.00549008  |  0.563038  | -0.000314129 |  0.0185676   | -0.0237405 |  2.24505   | False        | 0.573409  | 1         | FAIL            |
| H1_level_q4_fwd21excess          | H1_level    | 777 | -0.00663664  | -1.16388   |  0.0116257   | -0.00721871  |  4.21969   | -1.23089   | False        | 0.244472  | 1         | FAIL            |
| H1_level_q4_fwd63excess          | H1_level    | 777 | -0.0142043   | -1.06697   |  0.0501584   | -0.0162557   | 49.4874    | -1.18587   | False        | 0.285987  | 1         | FAIL            |
| H1_level_q5_highest_fwd21excess  | H1_level    | 779 |  0.0135156   |  3.05792   |  0.0104116   |  0.0135974   |  6.7833    |  2.99646   | True         | 0.0022288 | 0.0557201 | PASS_downgraded |
| H1_level_q5_highest_fwd63excess  | H1_level    | 779 |  0.0219736   |  1.85006   |  0.037475    |  0.0215651   | 44.3381    |  1.74455   | True         | 0.0643046 | 1         | FAIL            |
| H2_mom13_q1_lowest_fwd21excess   | H2_momentum | 780 |  0.00257331  |  0.580479  |  0.00182859  |  0.00285127  |  0.231485  |  0.544753  | True         | 0.561591  | 1         | FAIL            |
| H2_mom13_q1_lowest_fwd63excess   | H2_momentum | 780 |  0.00363952  |  0.286571  | -0.0109275   |  0.00932683  | -0.541113  |  0.583639  | False        | 0.774441  | 1         | FAIL            |
| H2_mom13_q2_fwd21excess          | H2_momentum | 782 | -0.00302138  | -0.722691  | -6.86086e-05 | -0.00811415  | -0.0207339 | -0.83029   | True         | 0.46987   | 1         | FAIL            |
| H2_mom13_q2_fwd63excess          | H2_momentum | 782 | -0.00387517  | -0.547292  | -0.0093488   |  0.00590622  | -1.0278    |  0.530951  | False        | 0.584178  | 1         | FAIL            |
| H2_mom13_q3_fwd21excess          | H2_momentum | 782 | -0.00589814  | -1.70057   | -0.00612628  | -0.00539511  | -1.60198   | -0.750903  | True         | 0.0890238 | 1         | FAIL            |
| H2_mom13_q3_fwd63excess          | H2_momentum | 782 | -0.0117629   | -2.08812   | -0.00950585  | -0.0168864   | -1.5384    | -1.45144   | True         | 0.036787  | 0.919676  | PARTIAL         |
| H2_mom13_q4_fwd21excess          | H2_momentum | 776 |  0.000288053 |  0.0735507 |  7.08228e-05 |  0.000584757 |  0.0139306 |  0.0948788 | True         | 0.941368  | 1         | FAIL            |
| H2_mom13_q4_fwd63excess          | H2_momentum | 776 |  0.000624747 |  0.0953927 | -0.000769683 |  0.00252933  | -0.0903157 |  0.246302  | False        | 0.924003  | 1         | FAIL            |
| H2_mom13_q5_highest_fwd21excess  | H2_momentum | 780 |  0.00608251  |  1.33505   | -0.00202328  |  0.0100657   | -0.2378    |  1.9556    | False        | 0.181858  | 1         | FAIL            |
| H2_mom13_q5_highest_fwd63excess  | H2_momentum | 780 |  0.0113785   |  0.918351  |  0.0103392   |  0.0118892   |  0.652682  |  0.703182  | True         | 0.358435  | 1         | FAIL            |
| H3_vol_q5_highest_fwd21rv_excess | H3_vol      | 780 |  0.000115124 |  0.0113063 | -0.00813994  |  0.00417163  | -0.412457  |  0.361568  | False        | 0.990979  | 1         | FAIL            |
| H3_vol_q1_lowest_fwd21rv_excess  | H3_vol      | 780 | -0.000748373 | -0.0838587 | -0.0257517   |  0.00858385  | -2.0379    |  0.796963  | False        | 0.933169  | 1         | FAIL            |
| H4_cyclelowturn_fwd21excess      | H4_cyclelow | 289 | -0.00358344  | -0.431721  | -0.0045727   |  0.000273008 | -0.463623  |  0.0185271 | False        | 0.665944  | 1         | FAIL            |
| H4_cyclelowturn_fwd63excess      | H4_cyclelow | 289 | -0.00642859  | -0.545718  |  0.000253912 | -0.032479    |  0.0195258 | -3.2329    | False        | 0.58526   | 1         | FAIL            |
| H4_cyclelowturn_fwd21_rvexcess   | H4_cyclelow | 289 |  0.0250505   |  1.27246   |  0.0289054   |  0.0100228   |  1.19806   |  0.516678  | True         | 0.20321   | 1         | FAIL            |

## Post-hoc robustness check on mechanically-PASSing cells

- H1_level_q5_highest_fwd21excess: full NW t=+3.06. Excluding largest single-year cluster (2025, 30% of 779 obs) -> NW t=+3.85. Pre-2016 holdout (n=0) -> NW t=+nan. DOWNGRADED to not-credible (both checks must hold |t|>=2.0 same sign).


OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees, OR a cell that mechanically cleared Bonferroni was downgraded by the post-hoc robustness check (see above) - treat as noise. Not moved to backtest_strategy stage.
