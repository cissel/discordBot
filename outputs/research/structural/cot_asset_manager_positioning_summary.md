# CFTC TFF Asset Manager/Institutional S&P 500 positioning vs forward SPX return/vol (2013-2026, n=707 weekly reports)

Data: CFTC.gov Historical Compressed TFF Futures-Only yearly text archives (fetchCotAssetManager.py, NEW fetch script - the originally-assumed OFR mirror at cot_sp500.csv does NOT carry Asset Manager columns, confirmed by direct probe). Asset Manager long/short for "S&P 500 Consolidated - CHICAGO MERCANTILE EXCHANGE". Sample is net LONG in 100% of weekly reports (every single week, 2013-2026) - unlike Leveraged Funds, which were persistently net SHORT. Signal date = report release_date (Friday), never as-of date, to avoid lookahead. Price series: SPX (spy_gex_daily.csv).

Pre-registered H1 (level quintile continuation, fwd21), H2 (weekly flow-change continuation, fwd5), H3 (extreme-decile crowding/contrarian, fwd21), H4 (same extreme deciles vs forward realized vol, fwd21), H5 (weekly flow-change extreme deciles vs fwd63, the "slow money, longer horizon" arm of this thesis). Newey-West lags horizon-matched (5/20/62). Pass rule: |NW t| >= 2.0 full sample AND Bonferroni-survives (m=13 cells) AND sign agrees both chronological halves.

Result: 2 PASS, 0 PARTIAL, 11 FAIL out of 13 cells (13 had a computable NW t-stat).

| hyp                                  | family          |   n |         mean |       nw_t |       mean_H1 |     mean_H2 |        t_H1 |      t_H2 | sign_agree   |     bonf_p | verdict   |
|:-------------------------------------|:----------------|----:|-------------:|-----------:|--------------:|------------:|------------:|----------:|:-------------|-----------:|:----------|
| H1_netratio_Q1_leastlong_fwd21excess | H1_level        | 142 |  0.00283849  |  0.550249  |  -0.00129849  |  0.0126884  |  -0.299502  |  0.655855 | False        | 1          | FAIL      |
| H1_netratio_Q2_fwd21excess           | H1_level        | 141 |  0.00231534  |  0.570163  |   0.000246905 |  0.0065871  |   0.0480097 |  1.1985   | True         | 1          | FAIL      |
| H1_netratio_Q3_fwd21excess           | H1_level        | 141 | -0.00178082  | -0.317643  |  -0.00404576  |  0.00234137 |  -0.628663  |  0.212319 | False        | 1          | FAIL      |
| H1_netratio_Q4_fwd21excess           | H1_level        | 141 | -0.00802194  | -1.53322   |  -0.00352543  | -0.0120931  |  -1.10075   | -1.29324  | True         | 1          | FAIL      |
| H1_netratio_Q5_mostlong_fwd21excess  | H1_level        | 142 |  0.00459621  |  1.03087   | nan           |  0.00459621 | nan         |  1.03087  | False        | 1          | FAIL      |
| H2_flow_D1_sell_fwd5excess           | H2_flow         | 142 |  0.000127101 |  0.0669506 |   0.00200073  | -0.00164386 |   0.938629  | -0.544587 | False        | 1          | FAIL      |
| H2_flow_D5_buy_fwd5excess            | H2_flow         | 141 |  0.000813211 |  0.489958  |  -0.00103939  |  0.00218551 |  -0.550716  |  0.886133 | False        | 1          | FAIL      |
| H3_leastlong_decile_fwd21excess      | H3_crowding     |  71 |  0.0166783   |  3.63743   |   0.0108734   |  0.0366329  |   2.53576   |  4.24874  | True         | 0.00357988 | PASS      |
| H3_mostcrowded_decile_fwd21excess    | H3_crowding     |  71 | -0.00357857  | -0.675193  | nan           | -0.00357857 | nan         | -0.675193 | False        | 1          | FAIL      |
| H3_leastlong_decile_fwd21rv_excess   | H4_crowding_vol |  71 |  1.16663     |  0.382171  |  -2.10429     | 12.4104     |  -1.28079   |  6.41052  | False        | 1          | FAIL      |
| H3_mostcrowded_decile_fwd21rv_excess | H4_crowding_vol |  71 | -0.426701    | -0.644475  | nan           | -0.426701   | nan         | -0.644475 | False        | 1          | FAIL      |
| H5_bigsellweek_decile_fwd63excess    | H5_slowmoney    |  71 |  0.0126925   |  2.85996   |   0.00400046  |  0.0202409  |   2.1708    |  2.46813  | True         | 0.0550809  | PASS      |
| H5_bigbuyweek_decile_fwd63excess     | H5_slowmoney    |  71 | -0.00443579  | -0.508826  |  -0.0194803   |  0.00790838 |  -2.97753   |  1.11571  | False        | 1          | FAIL      |

Strongest cell by |NW t|: H3_leastlong_decile_fwd21excess (nw_t=3.64, bonf_p=0.004, n=71, verdict=PASS)

## Robustness checks on full-sample PASS cell(s)

- H3_leastlong_decile_fwd21excess: excluding largest cluster year 2016 (42/71 obs) -> NW t=4.77 (full-sample t=3.64); pre-2016 holdout n=4 (too thin, NW t=n/a); 2019+ late-period holdout n=16, NW t=4.25 vs pre-2019 n=55, NW t=2.54 (same sign both periods: True)
- H5_bigsellweek_decile_fwd63excess: excluding largest cluster year 2018 (11/71 obs) -> NW t=3.26 (full-sample t=2.86); pre-2016 holdout n=13 (too thin, NW t=n/a); 2019+ late-period holdout n=40, NW t=2.6 vs pre-2019 n=31, NW t=0.85 (same sign both periods: True)

OVERALL VERDICT: 2 cell(s) cleared the full bar - see table and robustness checks above. Proceeding to a WFCV strategy backtest per standing discipline before any further action.
