# Treasury TIC monthly net foreign purchases of US corporate equities vs SPX forward returns/vol

n=184 monthly observations, reference months 2011-03-31 to 2026-06-30, signal (release-date, 50-day publication-lag proxy) dates 2011-05-20 to 2026-08-19. Limited to 2011-05+ by spy_gex_daily.csv price history start plus the 36-month rolling-z warmup. See script docstring for pre-registered H1-H3. All features are trailing no-lookahead 36-month rolling z-scores of the raw dollar flow (never raw-dollar quintiles) to avoid a mechanical scale-growth confound (nominal US equity market cap grew >50x over the TIC series' full 1978-2026 history).

Result: 0 PASS, 1 PARTIAL, 23 FAIL out of 24 cells (24 had a computable NW t-stat, Bonferroni m=24).

Best cell by |NW t|: H2_flowmomz_q2_fwd3m (family H2_momentum), n=37, NW t=-2.18, bonf_p=0.699, sign_agree=True, verdict=PARTIAL.

| hyp                                   | family      |   n |         mean |       nw_t |      mean_H1 |     mean_H2 |        t_H1 |        t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:--------------------------------------|:------------|----:|-------------:|-----------:|-------------:|------------:|------------:|------------:|:-------------|----------:|---------:|:----------|
| H1_flowz_q1_heaviest_selling_fwd1m    | H1_level    |  37 | -0.0119266   | -1.49727   | -0.00365106  | -0.024064   | -0.456092   |  -1.6443    | True         | 0.134323  | 1        | FAIL      |
| H1_flowz_q1_heaviest_selling_fwd3m    | H1_level    |  37 | -0.0141878   | -1.1506    | -0.0063092   | -0.0257432  | -0.460926   |  -1.19682   | True         | 0.249895  | 1        | FAIL      |
| H1_flowz_q2_fwd1m                     | H1_level    |  37 |  0.0102009   |  1.51553   | -0.0019177   |  0.0244581  | -0.22603    |   2.69534   | False        | 0.129638  | 1        | FAIL      |
| H1_flowz_q2_fwd3m                     | H1_level    |  37 |  0.00667629  |  0.64726   | -0.00246362  |  0.0174291  | -0.172196   |   1.11038   | False        | 0.517464  | 1        | FAIL      |
| H1_flowz_q3_fwd1m                     | H1_level    |  36 | -0.000966308 | -0.133476  | -0.0113485   |  0.0106374  | -1.02068    |   1.42792   | False        | 0.893817  | 1        | FAIL      |
| H1_flowz_q3_fwd3m                     | H1_level    |  36 |  0.00185998  |  0.205689  |  0.00245888  |  0.00119061 |  0.310076   |   0.0700303 | True         | 0.837034  | 1        | FAIL      |
| H1_flowz_q4_fwd1m                     | H1_level    |  37 |  0.012755    |  1.76026   |  0.00461512  |  0.0213472  |  1.05124    |   1.56882   | True         | 0.0783631 | 1        | FAIL      |
| H1_flowz_q4_fwd3m                     | H1_level    |  37 | -0.000391563 | -0.0269896 | -0.0313947   |  0.032334   | -2.61616    |   1.59696   | False        | 0.978468  | 1        | FAIL      |
| H1_flowz_q5_heaviest_buying_fwd1m     | H1_level    |  37 | -0.0100892   | -1.16208   | -0.001326    | -0.0142955  | -0.38183    |  -1.13775   | True         | 0.245201  | 1        | FAIL      |
| H1_flowz_q5_heaviest_buying_fwd3m     | H1_level    |  37 |  0.0060934   |  0.844626  |  0.0125115   |  0.00301272 |  1.82432    |   0.299155  | True         | 0.39832   | 1        | FAIL      |
| H2_flowmomz_q1_selling_momentum_fwd1m | H2_momentum |  37 | -0.00347134  | -0.456994  | -0.00752747  |  0.00185232 | -0.811895   |   0.154015  | False        | 0.647675  | 1        | FAIL      |
| H2_flowmomz_q1_selling_momentum_fwd3m | H2_momentum |  37 | -0.00242755  | -0.187735  | -0.00739673  |  0.00409449 | -0.378936   |   0.303676  | False        | 0.851084  | 1        | FAIL      |
| H2_flowmomz_q2_fwd1m                  | H2_momentum |  37 | -0.00413897  | -0.768048  |  0.00106986  | -0.0126963  |  0.182135   |  -1.32189   | False        | 0.442459  | 1        | FAIL      |
| H2_flowmomz_q2_fwd3m                  | H2_momentum |  37 | -0.0224101   | -2.18202   | -0.0116048   | -0.0401616  | -1.1653     |  -2.16728   | True         | 0.0291084 | 0.698601 | PARTIAL   |
| H2_flowmomz_q3_fwd1m                  | H2_momentum |  36 |  0.00754411  |  1.7885    |  5.58528e-05 |  0.0159133  |  0.00929087 |   3.81501   | True         | 0.0736956 | 1        | FAIL      |
| H2_flowmomz_q3_fwd3m                  | H2_momentum |  36 | -0.00182326  | -0.146769  |  0.00540374  | -0.00990048 |  0.595465   |  -0.412416  | False        | 0.883314  | 1        | FAIL      |
| H2_flowmomz_q4_fwd1m                  | H2_momentum |  37 |  0.00140552  |  0.141567  | -0.00872753  |  0.00831442 | -0.925448   |   0.552351  | False        | 0.887422  | 1        | FAIL      |
| H2_flowmomz_q4_fwd3m                  | H2_momentum |  37 |  0.0235547   |  1.60461   | -0.0170914   |  0.0512678  | -0.874446   |   3.5875    | False        | 0.108579  | 1        | FAIL      |
| H2_flowmomz_q5_buying_momentum_fwd1m  | H2_momentum |  37 | -0.00113543  | -0.200255  |  5.69647e-05 | -0.00186123 |  0.0141953  |  -0.211753  | False        | 0.841281  | 1        | FAIL      |
| H2_flowmomz_q5_buying_momentum_fwd3m  | H2_momentum |  37 |  0.00305696  |  0.276039  | -0.000841233 |  0.00542978 | -0.0657473  |   0.341594  | False        | 0.782518  | 1        | FAIL      |
| H3_selling_shock_fwd3m_ret            | H3_extreme  |  19 | -0.0123777   | -0.75818   | -0.0136863   | -0.0101344  | -0.622549   | nan         | True         | 0.448343  | 1        | FAIL      |
| H3_selling_shock_fwd3m_rv             | H3_extreme  |  19 |  0.00666627  |  0.425396  | -0.00394078  |  0.0248498  | -0.273489   | nan         | False        | 0.670548  | 1        | FAIL      |
| H3_buying_shock_fwd3m_ret             | H3_extreme  |  21 |  0.00483987  |  0.442249  |  0.0184078   | -0.00749462 |  2.34255    |  -0.425379  | False        | 0.658309  | 1        | FAIL      |
| H3_buying_shock_fwd3m_rv              | H3_extreme  |  21 | -0.0196356   | -1.61192   | -0.0408447   | -0.00035461 | -2.85813    |  -0.0292171 | True         | 0.10698   | 1        | FAIL      |


OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - treat as noise until an independent holdout or additional data confirms it. Not moved to backtest_strategy stage.
