# FINRA Reg SHO daily SPY off-exchange short-sale-volume pressure vs SPX forward return/vol

n=2079 trading days, 2018-08-01 to 2026-11-06 (bounded by FINRA CNMS daily short-volume files, reliably available 2018-08-01+; SPX forward return/vol target from spy_gex_daily.csv). short_pct = SPY off-exchange (TRF/ADF) short volume / total off-exchange volume, via fetchShortVolumeDaily.py. Horizon-matched NW lags applied (1 for fwd1, 4 for fwd5, 20 for fwd21/fwd21_rv). See script docstring for H1-H4.

Result: 0 PASS, 0 PARTIAL, 34 FAIL out of 34 cells (34 had a computable NW t-stat, Bonferroni m=34).

Best cell by |NW t|: H1_level_q2_fwd5excess (family H1_level), n=416, NW t=+1.77, bonf_p=1, sign_agree=True, verdict=FAIL.

| hyp                              | family      |   n |         mean |        nw_t |      mean_H1 |      mean_H2 |        t_H1 |       t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:---------------------------------|:------------|----:|-------------:|------------:|-------------:|-------------:|------------:|-----------:|:-------------|----------:|---------:|:----------|
| H1_level_q1_lowest_fwd1excess    | H1_level    | 416 |  0.000302473 |  0.557067   |  9.04391e-05 |  0.000475619 |  0.112569   |  0.645811  | True         | 0.577482  |        1 | FAIL      |
| H1_level_q1_lowest_fwd5excess    | H1_level    | 416 |  0.000496153 |  0.352077   | -0.00294855  |  0.00333386  | -1.3031     |  2.02294   | False        | 0.724781  |        1 | FAIL      |
| H1_level_q1_lowest_fwd21excess   | H1_level    | 416 | -0.00293815  | -0.569138   | -0.0112533   |  0.00397262  | -1.21127    |  0.820954  | False        | 0.569262  |        1 | FAIL      |
| H1_level_q2_fwd1excess           | H1_level    | 416 | -2.31826e-05 | -0.0436983  | -1.45213e-06 | -3.99197e-05 | -0.00156622 | -0.0652262 | True         | 0.965145  |        1 | FAIL      |
| H1_level_q2_fwd5excess           | H1_level    | 416 |  0.00197548  |  1.77305    |  0.00225386  |  0.00176108  |  1.17403    |  1.35397   | True         | 0.0762198 |        1 | FAIL      |
| H1_level_q2_fwd21excess          | H1_level    | 416 | -0.00349322  | -0.838078   | -0.00986685  |  0.00147932  | -1.26416    |  0.360047  | False        | 0.401987  |        1 | FAIL      |
| H1_level_q3_fwd1excess           | H1_level    | 415 |  0.000386605 |  0.629301   | -0.000136985 |  0.000846226 | -0.137617   |  1.12282   | False        | 0.529152  |        1 | FAIL      |
| H1_level_q3_fwd5excess           | H1_level    | 415 |  0.000411662 |  0.233434   |  0.000165721 |  0.000628537 |  0.0594684  |  0.281199  | True         | 0.815424  |        1 | FAIL      |
| H1_level_q3_fwd21excess          | H1_level    | 415 |  0.00427676  |  1.00276    | -0.000592615 |  0.00869106  | -0.097043   |  1.48103   | False        | 0.315978  |        1 | FAIL      |
| H1_level_q4_fwd1excess           | H1_level    | 416 | -0.00110205  | -1.72238    | -0.00175727  | -0.000407894 | -1.6229     | -0.638235  | True         | 0.085001  |        1 | FAIL      |
| H1_level_q4_fwd5excess           | H1_level    | 416 | -0.00146449  | -0.864127   | -0.00264958  | -0.000202758 | -0.976739   | -0.105961  | True         | 0.387518  |        1 | FAIL      |
| H1_level_q4_fwd21excess          | H1_level    | 416 |  0.000918192 |  0.223224   | -0.00241513  |  0.00450277  | -0.32926    |  1.23591   | False        | 0.823361  |        1 | FAIL      |
| H1_level_q5_highest_fwd1excess   | H1_level    | 416 |  0.000437079 |  0.721519   |  0.000908914 | -0.000373984 |  1.01189    | -0.662992  | False        | 0.47059   |        1 | FAIL      |
| H1_level_q5_highest_fwd5excess   | H1_level    | 416 | -0.00141796  | -0.813161   | -0.000443531 | -0.00309296  | -0.18091    | -1.53977   | True         | 0.416126  |        1 | FAIL      |
| H1_level_q5_highest_fwd21excess  | H1_level    | 416 |  0.00128108  |  0.257191   |  0.000475507 |  0.00269352  |  0.064854   |  0.548145  | True         | 0.797031  |        1 | FAIL      |
| H2_chg5_q1_lowest_fwd1excess     | H2_momentum | 415 |  0.000567594 |  1.16029    |  0.000282258 |  0.000987105 |  0.406672   |  1.5385    | True         | 0.245932  |        1 | FAIL      |
| H2_chg5_q1_lowest_fwd5excess     | H2_momentum | 415 |  0.00218389  |  1.63342    |  0.00178125  |  0.002783    |  0.919596   |  1.66451   | True         | 0.102381  |        1 | FAIL      |
| H2_chg5_q1_lowest_fwd21excess    | H2_momentum | 415 | -0.000121974 | -0.0315486  | -0.00136843  |  0.00176683  | -0.228955   |  0.495899  | False        | 0.974832  |        1 | FAIL      |
| H2_chg5_q2_fwd1excess            | H2_momentum | 415 |  0.000214286 |  0.314611   | -0.00074064  |  0.000917495 | -0.557115   |  1.39725   | False        | 0.753057  |        1 | FAIL      |
| H2_chg5_q2_fwd5excess            | H2_momentum | 415 |  0.00044508  |  0.297261   | -0.000786098 |  0.00135553  | -0.297924   |  0.783809  | False        | 0.766267  |        1 | FAIL      |
| H2_chg5_q2_fwd21excess           | H2_momentum | 415 |  3.75894e-05 |  0.00926833 | -0.00648564  |  0.00486149  | -0.812649   |  1.33863   | False        | 0.992605  |        1 | FAIL      |
| H2_chg5_q3_fwd1excess            | H2_momentum | 414 | -0.000662525 | -0.989163   | -0.00133876  | -0.000177097 | -1.14236    | -0.226945  | True         | 0.322584  |        1 | FAIL      |
| H2_chg5_q3_fwd5excess            | H2_momentum | 414 | -0.000350522 | -0.192945   | -0.00291017  |  0.00149456  | -0.908012   |  0.72977   | False        | 0.847002  |        1 | FAIL      |
| H2_chg5_q3_fwd21excess           | H2_momentum | 414 |  0.00094573  |  0.209326   | -0.00842178  |  0.00778362  | -1.17919    |  1.48308   | False        | 0.834194  |        1 | FAIL      |
| H2_chg5_q4_fwd1excess            | H2_momentum | 415 | -0.000651798 | -1.01221    |  7.55267e-05 | -0.00132188  |  0.066471   | -2.03697   | False        | 0.311435  |        1 | FAIL      |
| H2_chg5_q4_fwd5excess            | H2_momentum | 415 | -0.000280781 | -0.174367   | -0.000990754 |  0.000373315 | -0.33953    |  0.244926  | False        | 0.861577  |        1 | FAIL      |
| H2_chg5_q4_fwd21excess           | H2_momentum | 415 |  0.00275306  |  0.701454   |  0.000546282 |  0.00487455  |  0.0750696  |  1.40903   | True         | 0.48302   |        1 | FAIL      |
| H2_chg5_q5_highest_fwd1excess    | H2_momentum | 415 |  0.000499741 |  1.00643    |  0.000491062 |  0.000511528 |  0.669622   |  0.830478  | True         | 0.314209  |        1 | FAIL      |
| H2_chg5_q5_highest_fwd5excess    | H2_momentum | 415 | -0.00196958  | -1.20996    | -0.00162507  | -0.00243741  | -0.641208   | -1.47962   | True         | 0.226295  |        1 | FAIL      |
| H2_chg5_q5_highest_fwd21excess   | H2_momentum | 415 | -0.0036483   | -0.735721   | -0.00673065  |  0.000561313 | -0.824225   |  0.134994  | False        | 0.4619    |        1 | FAIL      |
| H3_vol_q5_highest_fwd21rv_excess | H3_vol      | 416 | -0.00159824  | -0.0976752  |  0.0141893   | -0.029279    |  0.623881   | -2.0894    | False        | 0.92219   |        1 | FAIL      |
| H3_vol_q1_lowest_fwd21rv_excess  | H3_vol      | 416 | -0.00502961  | -0.353208   |  0.0154224   | -0.0220275   |  0.616951   | -1.65885   | False        | 0.723933  |        1 | FAIL      |
| H4_shock_event_fwd5excess        | H4_shock    | 183 |  0.00236663  |  1.01466    |  0.00620516  | -0.00168755  |  1.74063    | -0.702575  | False        | 0.310269  |        1 | FAIL      |
| H4_shock_event_fwd21excess       | H4_shock    | 183 |  0.00954602  |  1.46603    |  0.0138058   |  0.00499578  |  1.2804     |  0.74538   | True         | 0.142641  |        1 | FAIL      |

OVERALL VERDICT: FAIL. No cell clears the pre-registered bar. Neither the level, 5-day-momentum, vol-regime, nor extreme-shock-event framing of off-exchange short-sale pressure shows a usable near-term SPX return or vol signal in this sample.
