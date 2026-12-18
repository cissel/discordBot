# Buyback-blackout / earnings-season seasonality on SPX (n=3891 trading days, 2011-05-03 to 2026-10-21)

Data: SPX price level (spy_gex_daily.csv). Windows are a fixed, mechanical proxy built purely from the public quarter-end trading-day calendar (no per-company earnings-date feed): BlackoutRamp = last 10 trading days of each calendar quarter; EarningsSeasonEarly = trading days +1..+15 after quarter end; EarningsSeasonLate = +16..+35; OpenWindow = complement of all three; AnyBlackoutRelated = BlackoutRamp | EarningsSeasonEarly.

Pre-registered: 5 windows x 2 metrics (same-day return excess, same-day realized-vol/squared-return excess) = 10 cells. Pass rule: |NW t| >= 2.0 full sample AND Bonferroni-survives (m=10) AND sign agrees both chronological halves.

Result: 0 PASS, 0 PARTIAL, 10 FAIL out of 10 cells.

| hyp                            | window              | metric     |    n |         mean |       nw_t |      mean_H1 |      mean_H2 |       t_H1 |      t_H2 | sign_agree   |   bonf_p | verdict   |
|:-------------------------------|:--------------------|:-----------|-----:|-------------:|-----------:|-------------:|-------------:|-----------:|----------:|:-------------|---------:|:----------|
| BlackoutRamp_ret_excess        | BlackoutRamp        | ret_excess |  630 | -0.000467204 | -1.3818    | -0.000640344 | -0.000299475 | -1.46617   | -0.583868 | True         | 1        | FAIL      |
| BlackoutRamp_vol_excess        | BlackoutRamp        | vol_excess |  630 |  4.49635e-06 |  0.153566  | -2.15676e-05 |  2.97458e-05 | -1.19894   |  0.54507  | False        | 1        | FAIL      |
| EarningsSeasonEarly_ret_excess | EarningsSeasonEarly | ret_excess |  930 |  0.000554079 |  1.89616   |  0.000472512 |  0.000635647 |  1.22453   |  1.45605  | True         | 0.579395 | FAIL      |
| EarningsSeasonEarly_vol_excess | EarningsSeasonEarly | vol_excess |  930 | -9.82121e-06 | -0.466451  | -4.00685e-05 |  2.0426e-05  | -3.45532   |  0.514992 | False        | 1        | FAIL      |
| EarningsSeasonLate_ret_excess  | EarningsSeasonLate  | ret_excess | 1220 | -1.12752e-05 | -0.0453454 | -0.000434823 |  0.000399956 | -1.25223   |  1.16987  | False        | 1        | FAIL      |
| EarningsSeasonLate_vol_excess  | EarningsSeasonLate  | vol_excess | 1220 | -1.60018e-05 | -1.01126   | -2.22409e-05 | -9.94421e-06 | -0.787795  | -0.674557 | True         | 1        | FAIL      |
| OpenWindow_ret_excess          | OpenWindow          | ret_excess | 1121 | -0.000194298 | -0.629356  |  5.46337e-06 | -0.000400212 |  0.0161455 | -0.768961 | False        | 1        | FAIL      |
| OpenWindow_vol_excess          | OpenWindow          | vol_excess | 1121 |  2.23181e-05 |  0.634797  | -3.84115e-05 |  8.49179e-05 | -3.36185   |  1.21627  | False        | 1        | FAIL      |
| AnyBlackoutRelated_ret_excess  | AnyBlackoutRelated  | ret_excess | 1550 |  0.000149396 |  0.612827  |  2.73696e-05 |  0.000271423 |  0.086083  |  0.734778 | True         | 1        | FAIL      |
| AnyBlackoutRelated_vol_excess  | AnyBlackoutRelated  | vol_excess | 1550 | -3.54604e-06 | -0.230696  | -3.26681e-05 |  2.5576e-05  | -3.63895   |  0.876601 | False        | 1        | FAIL      |

Strongest cell by |NW t|: EarningsSeasonEarly_ret_excess (nw_t=1.90, bonf_p=0.579, n=930, verdict=FAIL)

OVERALL VERDICT: FAIL. No window/metric cell clears the pre-registered bar (|NW t|>=2.0 + Bonferroni + both-halves sign agreement). The buyback-blackout / earnings-season calendar proxy does not show a stable return or realized-vol signature in this repo's sample once corrected for multiple testing - consistent with calendar_effects.py's broader finding that fixed calendar/event flags mostly wash out against SPX's own noise. Closed - do not re-propose this family (a true per-company blackout-intensity index, if ever available, would be a different and more precise test, not a re-run of this proxy).
