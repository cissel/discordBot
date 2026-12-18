# Copper/Gold ratio ("Dr. Copper"/Gold, CPER/GLD proxies) level/momentum regime vs SPX forward return/vol

n=2718 trading days, 2016-01-04 to 2026-10-23 (bounded by CPER Alpaca sip history start 2016-01-04, shorter than the repo's usual 2011+ SPX-only studies, but daily frequency). CPER/GLD merged onto the SPX calendar via fetchCopperGoldRatio.py (new fetch script). Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). H1 level uses a trailing 252d rolling z-score (not raw ratio quintiles) to avoid a mechanical scale-drift confound from gold's secular 2016-2026 bull market. See script docstring for H1-H3.

Result: 0 PASS, 1 PARTIAL, 23 FAIL out of 24 cells (24 had a computable NW t-stat, Bonferroni m=24).

Best cell by |NW t|: H1_levelz_q1_lowest_fwd21excess (family H1_level), n=519, NW t=+2.21, bonf_p=0.654, sign_agree=True, verdict=PARTIAL.

| hyp                              | family          |   n |        mean |      nw_t |      mean_H1 |      mean_H2 |        t_H1 |       t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:---------------------------------|:----------------|----:|------------:|----------:|-------------:|-------------:|------------:|-----------:|:-------------|----------:|---------:|:----------|
| H1_levelz_q1_lowest_fwd21excess  | H1_level        | 519 |  0.0133107  |  2.20776  |  0.0154478   |  0.0115697   |  1.51471    |  1.61596   | True         | 0.0272608 | 0.654258 | PARTIAL   |
| H1_levelz_q1_lowest_fwd63excess  | H1_level        | 519 |  0.01502    |  1.12081  |  0.0293563   |  0.00334037  |  1.16237    |  0.24087   | True         | 0.262369  | 1        | FAIL      |
| H1_levelz_q2_fwd21excess         | H1_level        | 518 | -0.0098234  | -1.17974  | -0.0256149   | -0.00105034  | -1.47064    | -0.135162  | True         | 0.238103  | 1        | FAIL      |
| H1_levelz_q2_fwd63excess         | H1_level        | 518 | -0.00296528 | -0.275118 | -0.0165316   |  0.00457156  | -1.15428    |  0.319834  | False        | 0.783226  | 1        | FAIL      |
| H1_levelz_q3_fwd21excess         | H1_level        | 518 | -0.00335636 | -0.604567 | -0.000941199 | -0.00507008  | -0.125233   | -0.648823  | True         | 0.545467  | 1        | FAIL      |
| H1_levelz_q3_fwd63excess         | H1_level        | 518 | -0.0124043  | -0.959145 | -0.0312487   |  0.000967175 | -1.30847    |  0.0809127 | False        | 0.337486  | 1        | FAIL      |
| H1_levelz_q4_fwd21excess         | H1_level        | 518 | -0.00743534 | -1.62163  |  0.000887805 | -0.0159536   |  0.183655   | -2.27352   | False        | 0.104883  | 1        | FAIL      |
| H1_levelz_q4_fwd63excess         | H1_level        | 518 | -0.0136273  | -0.987572 |  0.00887811  | -0.0369332   |  0.900296   | -1.83583   | False        | 0.323362  | 1        | FAIL      |
| H1_levelz_q5_highest_fwd21excess | H1_level        | 519 |  0.00526333 |  1.72209  |  0.00765895  |  0.000789737 |  2.15423    |  0.143326  | True         | 0.0850541 | 1        | FAIL      |
| H1_levelz_q5_highest_fwd63excess | H1_level        | 519 |  0.0105421  |  1.63088  |  0.0169542   | -0.00472035  |  2.20389    | -0.843159  | False        | 0.102915  | 1        | FAIL      |
| H2_mom21_q1_lowest_fwd21excess   | H2_momentum     | 540 |  0.0099106  |  1.11266  |  0.00265186  |  0.0168025   |  0.164024   |  2.21185   | True         | 0.265856  | 1        | FAIL      |
| H2_mom21_q1_lowest_fwd63excess   | H2_momentum     | 540 |  0.017447   |  1.72674  |  0.0139935   |  0.0208235   |  1.02459    |  1.36911   | True         | 0.084215  | 1        | FAIL      |
| H2_mom21_q2_fwd21excess          | H2_momentum     | 539 | -0.00353652 | -1.16358  | -0.00292274  | -0.00410426  | -0.70892    | -0.935172  | True         | 0.244592  | 1        | FAIL      |
| H2_mom21_q2_fwd63excess          | H2_momentum     | 539 | -0.0101883  | -1.37924  | -0.0134391   | -0.00714878  | -1.53862    | -0.60362   | True         | 0.16782   | 1        | FAIL      |
| H2_mom21_q3_fwd21excess          | H2_momentum     | 539 | -0.00722297 | -1.80865  | -0.00300174  | -0.0105108   | -0.597511   | -1.82665   | True         | 0.0705059 | 1        | FAIL      |
| H2_mom21_q3_fwd63excess          | H2_momentum     | 539 | -0.0121992  | -1.19022  |  0.0025896   | -0.0239506   |  0.28239    | -1.57429   | False        | 0.233962  | 1        | FAIL      |
| H2_mom21_q4_fwd21excess          | H2_momentum     | 539 | -0.00177428 | -0.39984  |  0.00480515  | -0.00852686  |  1.14307    | -1.14698   | False        | 0.689274  | 1        | FAIL      |
| H2_mom21_q4_fwd63excess          | H2_momentum     | 539 | -0.00247465 | -0.281366 |  0.00745838  | -0.0129446   |  0.713386   | -0.98309   | False        | 0.77843   | 1        | FAIL      |
| H2_mom21_q5_highest_fwd21excess  | H2_momentum     | 540 |  0.00307682 |  0.678956 |  0.00727002  | -0.00244813  |  1.76086    | -0.280345  | False        | 0.497166  | 1        | FAIL      |
| H2_mom21_q5_highest_fwd63excess  | H2_momentum     | 540 |  0.00580819 |  0.688057 |  0.0111754   | -0.00185572  |  0.944666   | -0.150895  | False        | 0.491417  | 1        | FAIL      |
| H3_riskon_fwd21excess            | H3_regime_shock | 270 |  0.00831263 |  1.70538  |  0.0143166   |  0.00328887  |  3.71841    |  0.416168  | True         | 0.0881227 | 1        | FAIL      |
| H3_riskon_fwd21_rvexcess         | H3_regime_shock | 270 | -0.00739563 | -0.702817 | -0.00825379  | -0.00667757  | -0.606799   | -0.426405  | True         | 0.48217   | 1        | FAIL      |
| H3_riskoff_fwd21excess           | H3_regime_shock | 304 |  0.0132256  |  1.034    |  0.000195721 |  0.0269598   |  0.00886223 |  2.79824   | True         | 0.301137  | 1        | FAIL      |
| H3_riskoff_fwd21_rvexcess        | H3_regime_shock | 304 |  0.0474066  |  1.34187  |  0.0896816   |  0.00284653  |  1.40186    |  0.217146  | True         | 0.179638  | 1        | FAIL      |

OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees, or a mechanically-PASSing cell was downgraded by the robustness check above -- treat as noise. Not moved to backtest_strategy stage.
