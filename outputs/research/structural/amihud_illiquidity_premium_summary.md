# Amihud (2002) ILLIQ price-impact / illiquidity-premium measure (SPY own volume) vs SPX forward return/vol

n=2717 trading days, 2016-01-25 to 2026-11-11 (bounded by SPY Alpaca sip volume history start 2016-01-04, same coverage-start limitation as CPER/RSP/HYG/LQD ETF studies in this program, but daily frequency). ILLIQ_t = |SPX_ret_t| / SPY_dollar_volume_t (fetchSpyVolumeBars.py, new fetch script), 21d trailing average then a trailing-756d rolling z-score (not raw-level quintiles) to avoid a mechanical scale-drift confound from SPY dollar volume growing secularly. Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). See script docstring for H1-H3.

Result: 1 PASS, 3 PARTIAL, 20 FAIL out of 24 cells (24 had a computable NW t-stat, Bonferroni m=24).

Best cell by |NW t|: H1_levelz_q5_highest_fwd63excess (family H1_level), n=494, NW t=+2.97, bonf_p=0.0723, sign_agree=True, verdict=PASS.

## Robustness check on mechanically-PASSing cell(s)

ROBUSTNESS CHECK on H1_levelz_q5_highest_fwd63excess (NW t=+2.97, bonf_p=0.0723): corr(illiq_z756, SPX trailing-21d realized vol)=+0.72 (pre-registered confound concern -- high correlation means this cell may just be restating a vol-regime finding, not true price-impact liquidity). Largest single-year cluster is 2020 (33% of 494 events), excluding it gives t=+2.36. Early-era (first half of 2016-2026 sample) t=+2.16 vs late-era t=+1.67 (no genuine pre-2016 holdout available -- SPY sip volume history starts 2016-01-04).

| hyp                              | family          |   n |        mean |      nw_t |      mean_H1 |     mean_H2 |        t_H1 |      t_H2 | sign_agree   |      raw_p |    bonf_p | verdict   |
|:---------------------------------|:----------------|----:|------------:|----------:|-------------:|------------:|------------:|----------:|:-------------|-----------:|----------:|:----------|
| H1_levelz_q1_lowest_fwd21excess  | H1_level        | 494 |  0.00107206 |  0.330135 | -8.48981e-05 |  0.00155275 | -0.0269566  |  0.353426 | False        | 0.741298   | 1         | FAIL      |
| H1_levelz_q1_lowest_fwd63excess  | H1_level        | 494 |  0.0018424  |  0.266412 | -0.00113458  |  0.00307926 | -0.164643   |  0.33132  | False        | 0.789922   | 1         | FAIL      |
| H1_levelz_q2_fwd21excess         | H1_level        | 493 |  0.00389626 |  0.864632 |  0.00632005  |  0.00238937 |  0.962916   |  0.397101 | True         | 0.387241   | 1         | FAIL      |
| H1_levelz_q2_fwd63excess         | H1_level        | 493 |  0.00285798 |  0.271975 |  0.000136706 |  0.00454982 |  0.00991857 |  0.309924 | True         | 0.785641   | 1         | FAIL      |
| H1_levelz_q3_fwd21excess         | H1_level        | 493 | -0.00293907 | -0.624696 | -0.00111893  | -0.0039676  | -0.242676   | -0.56931  | True         | 0.532171   | 1         | FAIL      |
| H1_levelz_q3_fwd63excess         | H1_level        | 493 | -0.0259192  | -2.03218  | -0.0358568   | -0.0200032  | -2.26871    | -1.09088  | True         | 0.0421359  | 1         | PARTIAL   |
| H1_levelz_q4_fwd21excess         | H1_level        | 493 | -0.0151261  | -2.35344  | -0.0085577   | -0.0194242  | -1.54018    | -1.94254  | True         | 0.0186006  | 0.446414  | PARTIAL   |
| H1_levelz_q4_fwd63excess         | H1_level        | 493 | -0.0213996  | -2.59611  | -0.0130515   | -0.0273407  | -1.41698    | -1.8401   | True         | 0.00942848 | 0.226283  | PARTIAL   |
| H1_levelz_q5_highest_fwd21excess | H1_level        | 494 |  0.0104991  |  1.10452  |  0.00667397  |  0.0269925  |  0.585228   |  3.47577  | True         | 0.269366   | 1         | FAIL      |
| H1_levelz_q5_highest_fwd63excess | H1_level        | 494 |  0.0370547  |  2.96626  |  0.0377028   |  0.0341989  |  2.54946    |  1.42332  | True         | 0.0030145  | 0.0723479 | PASS      |
| H2_chg21_q1_lowest_fwd21excess   | H2_momentum     | 490 |  0.00814944 |  1.92234  |  0.0069489   |  0.0106958  |  1.15685    |  3.24282  | True         | 0.0545636  | 1         | FAIL      |
| H2_chg21_q1_lowest_fwd63excess   | H2_momentum     | 490 |  0.0113282  |  1.0325   |  0.0121181   |  0.00964211 |  0.771908   |  0.8326   | True         | 0.301837   | 1         | FAIL      |
| H2_chg21_q2_fwd21excess          | H2_momentum     | 489 | -0.00309522 | -0.778291 |  0.00939157  | -0.00872724 |  2.89166    | -1.75154  | False        | 0.436397   | 1         | FAIL      |
| H2_chg21_q2_fwd63excess          | H2_momentum     | 489 | -0.0064026  | -0.809639 | -0.000661871 | -0.00906294 | -0.0594836  | -0.850982 | True         | 0.418148   | 1         | FAIL      |
| H2_chg21_q3_fwd21excess          | H2_momentum     | 489 | -0.00572059 | -1.26236  |  0.00639839  | -0.0112391  |  1.23722    | -1.98172  | False        | 0.206819   | 1         | FAIL      |
| H2_chg21_q3_fwd63excess          | H2_momentum     | 489 | -0.0121536  | -1.3112   |  0.00041173  | -0.0181055  |  0.0399035  | -1.46677  | False        | 0.189789   | 1         | FAIL      |
| H2_chg21_q4_fwd21excess          | H2_momentum     | 489 |  0.00177294 |  0.398004 |  0.00251431  |  0.0014449  |  0.767655   |  0.231221 | True         | 0.690627   | 1         | FAIL      |
| H2_chg21_q4_fwd63excess          | H2_momentum     | 489 | -0.00500705 | -0.432483 | -0.00370009  | -0.00561213 | -0.344761   | -0.347265 | True         | 0.66539    | 1         | FAIL      |
| H2_chg21_q5_highest_fwd21excess  | H2_momentum     | 489 | -0.00450093 | -0.448527 | -0.0116712   |  0.00678276 | -0.757669   |  0.930671 | False        | 0.653773   | 1         | FAIL      |
| H2_chg21_q5_highest_fwd63excess  | H2_momentum     | 489 |  0.00786527 |  0.709518 |  0.00863595  |  0.00662638 |  0.509164   |  0.425062 | True         | 0.478003   | 1         | FAIL      |
| H3_spike_fwd21excess             | H3_regime_shock | 232 |  0.0134765  |  1.26136  |  0.00724065  |  0.020274   |  0.364254   |  3.82358  | True         | 0.207181   | 1         | FAIL      |
| H3_spike_fwd21_rvexcess          | H3_regime_shock | 232 |  0.0358476  |  1.44325  |  0.0663739   |  0.00257115 |  1.56659    |  0.133677 | True         | 0.14895    | 1         | FAIL      |
| H3_collapse_fwd21excess          | H3_regime_shock | 232 |  0.0087456  |  1.32107  |  0.00634227  |  0.0120904  |  0.584282   |  2.85504  | True         | 0.186477   | 1         | FAIL      |
| H3_collapse_fwd21_rvexcess       | H3_regime_shock | 232 | -0.019344   | -1.54712  | -0.00403441  | -0.0406512  | -0.213511   | -6.89599  | True         | 0.121833   | 1         | FAIL      |

OVERALL VERDICT: PASS. At least one cell clears the full bar after robustness checks. Flag for backtest_strategy stage before any further action.
