# SPY/SPX own-asset lag-3 directional partial-adjustment reversal

n=3897 trading days, 2011-05-02 to 2026-10-28 (outputs/markets/cache/spy_gex_daily.csv, SPX price). See script docstring for pre-registered H1-H5. Each cell is a reversal-BET return series (bet = -sign(ret lagged by `lag`) * forward h-day return), tested via Newey-West (horizon-matched lags for h>1) mean-vs-zero, not a bucket mean-excess.

Result: 0 PASS, 0 PARTIAL, 12 FAIL out of 12 cells (Bonferroni m=12).

Best cell by |NW t|: H2_main_lag3_fwd3 (family H2_main), n=3890, NW t=+1.55, bonf_p=1, sign_agree=True, verdict=FAIL.

| hyp                   | family         |    n |         mean |      nw_t |      mean_H1 |      mean_H2 |        t_H1 |      t_H2 | sign_agree   |    raw_p |   bonf_p | verdict   |
|:----------------------|:---------------|-----:|-------------:|----------:|-------------:|-------------:|------------:|----------:|:-------------|---------:|---------:|:----------|
| H1_control_lag1_fwd1  | H1_control     | 3894 |  2.26949e-05 |  0.142001 |  1.18694e-05 |  3.35205e-05 |  0.057276   |  0.137758 | True         | 0.887079 |        1 | FAIL      |
| H2_main_lag3_fwd1     | H2_main        | 3892 |  0.000191009 |  1.1267   | -2.04728e-06 |  0.000384065 | -0.00912084 |  1.51344  | False        | 0.259868 |        1 | FAIL      |
| H2_main_lag3_fwd2     | H2_main        | 3891 |  0.000224855 |  1.01901  |  0.00033596  |  0.000113808 |  1.07729    |  0.364536 | True         | 0.308196 |        1 | FAIL      |
| H2_main_lag3_fwd3     | H2_main        | 3890 |  0.000423895 |  1.55036  |  0.000347724 |  0.000500066 |  0.914443   |  1.27254  | True         | 0.121056 |        1 | FAIL      |
| H2_main_lag3_fwd5     | H2_main        | 3888 |  0.000234782 |  0.709202 |  4.37081e-05 |  0.000425856 |  0.0940621  |  0.905133 | True         | 0.478199 |        1 | FAIL      |
| H3_lag2_fwd1          | H3_lag_control | 3893 |  0.00015029  |  0.939089 |  0.000116508 |  0.000184056 |  0.592375   |  0.729009 | True         | 0.347685 |        1 | FAIL      |
| H3_lag4_fwd1          | H3_lag_control | 3891 |  3.86735e-05 |  0.226942 |  0.000334499 | -0.000257    |  1.57011    | -0.969359 | False        | 0.820469 |        1 | FAIL      |
| H3_lag5_fwd1          | H3_lag_control | 3890 |  0.00019555  |  1.09602  |  1.24562e-05 |  0.000378643 |  0.0576775  |  1.33453  | True         | 0.27307  |        1 | FAIL      |
| H4_weekly_lag3_fwd1wk | H4_weekly      |  804 |  0.000274883 |  0.322027 |  0.000275985 |  0.00027378  |  0.253287   |  0.208195 | True         | 0.747432 |        1 | FAIL      |
| H5_low_mag_lag3_fwd1  | H5_magnitude   | 1298 | -0.000175438 | -0.762847 | -0.000453607 |  0.00010273  | -1.83199    |  0.266651 | False        | 0.445554 |        1 | FAIL      |
| H5_mid_mag_lag3_fwd1  | H5_magnitude   | 1296 |  0.00032702  |  1.21538  |  0.000213364 |  0.000440676 |  0.632596   |  1.05167  | True         | 0.22422  |        1 | FAIL      |
| H5_high_mag_lag3_fwd1 | H5_magnitude   | 1298 |  0.000421654 |  1.12853  | -3.44583e-05 |  0.000877767 | -0.0661361  |  1.59304  | False        | 0.259098 |        1 | FAIL      |

## Holdout check (pre-2016, H2 main cells only)

| hyp               |   holdout_n |   holdout_mean |   holdout_nw_t |
|:------------------|------------:|---------------:|---------------:|
| H2_main_lag3_fwd1 |        1171 |    8.2578e-05  |       0.269543 |
| H2_main_lag3_fwd2 |        1170 |    0.000795377 |       1.78615  |
| H2_main_lag3_fwd3 |        1169 |    0.000922589 |       1.66896  |
| H2_main_lag3_fwd5 |        1167 |    0.000437416 |       0.649141 |

## Comparison to the source paper's own claimed H1 control null

H1 (lag-1 reversal bet) NW t=+0.14, verdict=FAIL - consistent with the paper's own claim that lag-1 carries no tradeable direction signal.


OVERALL VERDICT: FAIL. No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves sign agreement). The lag-3 directional partial-adjustment reversal claimed in arXiv 2606.29591 does not replicate against this repo's SPX series/discipline - consistent with most other own-asset/cross-sectional serial-correlation mechanisms already closed (intraday momentum, overnight/intraday decomposition, cross-sectional short-term reversal) in this program. Closed, do not re-propose this specific lag/horizon combination.
