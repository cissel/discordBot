# CFTC TFF Dealer/Intermediary S&P 500 positioning vs forward SPX return/vol (2013-2026, n=708 weekly reports)

Data: CFTC.gov Historical Compressed TFF Futures-Only yearly text archives (fetchCotDealerIntermediary.py, NEW fetch script, same source/pattern as fetchCotAssetManager.py). Dealer/Intermediary long/short for "S&P 500 Consolidated - CHICAGO MERCANTILE EXCHANGE". Sample is net SHORT in 85% of weekly reports (net LONG the other 15%) - unlike both prior closed TFF cuts (Leveraged Funds always net short, Asset Managers always net long), dealers actually flip sign, giving this study a genuine sign-regime hypothesis (H6) the other two could not test. Signal date = report release_date (Friday), never as-of date, to avoid lookahead. Price series: SPX (spy_gex_daily.csv). THIS IS THE THIRD AND LAST PLANNED CUT at the CFTC TFF S&P 500 futures dataset for this research program.

Pre-registered H1 (level quintile continuation, fwd21), H2 (weekly flow-change continuation, fwd5), H3 (extreme-decile crowding/contrarian, fwd21), H4 (same extreme deciles vs forward realized vol, fwd21), H5 (weekly flow-change extreme deciles vs fwd63), H6 (dealer net-long vs net-short sign REGIME vs fwd21 return AND vol - new vs the prior two TFF studies). Newey-West lags horizon-matched (5/20/62). Pass rule: |NW t| >= 2.0 full sample AND Bonferroni-survives (m=17 cells) AND sign agrees both chronological halves.

Result: 0 PASS, 0 PARTIAL, 17 FAIL out of 17 cells (17 had a computable NW t-stat).

| hyp                                     | family          |   n |         mean |        nw_t |      mean_H1 |      mean_H2 |      t_H1 |       t_H2 | sign_agree   |   bonf_p | verdict   |
|:----------------------------------------|:----------------|----:|-------------:|------------:|-------------:|-------------:|----------:|-----------:|:-------------|---------:|:----------|
| H1_netratio_Q1_mostshort_fwd21excess    | H1_level        | 142 |  0.000809968 |  0.174088   |  0.00085809  |  0.000787644 |  0.17511  |  0.131558  | True         | 1        | FAIL      |
| H1_netratio_Q2_fwd21excess              | H1_level        | 141 | -0.00513475  | -0.976684   |  0.000272793 | -0.0122266   |  0.077605 | -0.941456  | False        | 1        | FAIL      |
| H1_netratio_Q3_fwd21excess              | H1_level        | 142 |  0.00117195  |  0.381031   | -0.00402735  |  0.0101707   | -1.94716  |  1.94182   | False        | 1        | FAIL      |
| H1_netratio_Q4_fwd21excess              | H1_level        | 141 |  2.32941e-05 |  0.00403833 | -0.00462135  |  0.00460252  | -0.966394 |  0.481325  | False        | 1        | FAIL      |
| H1_netratio_Q5_leastshort_fwd21excess   | H1_level        | 142 |  0.00309354  |  0.491868   | -0.000862005 |  0.00683234  | -0.197307 |  0.623377  | False        | 1        | FAIL      |
| H2_flow_D1_moreshort_fwd5excess         | H2_flow         | 142 |  0.00036805  |  0.254822   |  0.000356299 |  0.000382373 |  0.247792 |  0.141487  | True         | 1        | FAIL      |
| H2_flow_D5_cover_fwd5excess             | H2_flow         | 142 | -0.0010961   | -0.524537   | -0.000377362 | -0.00213703  | -0.208414 | -0.486715  | True         | 1        | FAIL      |
| H3_mostshort_decile_fwd21excess         | H3_crowding     |  71 | -5.60761e-05 | -0.00921951 |  0.00760346  | -0.00396733  |  2.24493  | -0.476033  | False        | 1        | FAIL      |
| H3_leastshort_decile_fwd21excess        | H3_crowding     |  71 |  0.0128042   |  1.81035    |  0.015917    |  0.00994378  |  4.62334  |  0.770694  | True         | 1        | FAIL      |
| H3_mostshort_decile_fwd21rv_excess      | H4_crowding_vol |  71 |  0.487298    |  0.226228   | -4.37116     |  2.96821     | -9.39264  |  1.44249   | False        | 1        | FAIL      |
| H3_leastshort_decile_fwd21rv_excess     | H4_crowding_vol |  71 |  3.02834     |  1.82866    | -0.567913    |  6.333       | -0.447094 |  5.96174   | False        | 1        | FAIL      |
| H5_bigmoreshortweek_decile_fwd63excess  | H5_slowflow     |  71 | -0.00426475  | -0.839311   | -0.00926055  |  0.00297054  | -2.45465  |  0.604013  | False        | 1        | FAIL      |
| H5_bigcoverweek_decile_fwd63excess      | H5_slowflow     |  71 |  0.00848154  |  1.97625    |  0.00739589  |  0.0106076   |  3.31744  |  0.850405  | True         | 0.818153 | FAIL      |
| H6_dealerNetLong_regime_fwd21excess     | H6_signregime   | 109 |  0.00940973  |  1.63939    |  0.00654668  |  0.0124348   |  2.06339  |  1.11421   | True         | 1        | FAIL      |
| H6_dealerNetLong_regime_fwd21rv_excess  | H6_signregime   | 109 |  1.63795     |  0.950861   | -1.76207     |  5.23042     | -1.11713  |  2.9658    | False        | 1        | FAIL      |
| H6_dealerNetShort_regime_fwd21excess    | H6_signregime   | 599 | -0.00171229  | -0.595632   | -0.00352889  |  8.62111e-05 | -1.11773  |  0.0181364 | False        | 1        | FAIL      |
| H6_dealerNetShort_regime_fwd21rv_excess | H6_signregime   | 599 | -0.298057    | -0.260884   | -2.52741     |  1.90908     | -2.91027  |  0.988738  | False        | 1        | FAIL      |

Strongest cell by |NW t|: H5_bigcoverweek_decile_fwd63excess (nw_t=1.98, bonf_p=0.818, n=71, verdict=FAIL)

OVERALL VERDICT: FAIL/PARTIAL (see table). No cell with a credible robustness-checked PASS. Dealer/Intermediary positioning (level, flow, crowding, vol-regime, or the new sign-regime split) does not show a forward-return or forward-vol signature for SPX that survives multiple-testing correction and a chronological half-split. This closes the CFTC TFF-on-S&P-500-futures family entirely (Leveraged Funds, Asset Manager, and Dealer/Intermediary all now tested and closed) - do not re-propose any further TFF trader-category cut on this dataset.
