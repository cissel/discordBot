# Actual S&P 500 aggregate buyback dollar volume vs SPX forward returns/vol

n=37 quarterly observations, reference quarters 2016-09-30 to 2025-09-30, signal (release) dates 2016-12-19 to 2025-12-18. **Hard data ceiling (not a fetch failure): the source xlsx is WAF-blocked to every fetcher tried, so this is a Wayback-snapshot reconstruction (2016-2024) plus 4 final quarters from press releases; S&P DJI discontinued the whole report after Q3 2025 (analyst retirement) so there is no later data to add.** Quintiles are not viable at n=37; this study pre-registers MEDIAN SPLITS instead. See script docstring for full H1-H4 pre-registration and the explicit power caveat.

Result: 0 PASS, 1 PARTIAL, 11 FAIL out of 12 cells (12 had a computable NW t-stat, Bonferroni m=12).

Best cell by |NW t|: H3_yieldLevel_low_fwd63ret (family H3_yield_level), n=19, NW t=+2.17, bonf_p=0.358, sign_agree=True, verdict=PARTIAL.

| hyp                          | family         |   n |        mean |      nw_t |      mean_H1 |     mean_H2 |        t_H1 |       t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:-----------------------------|:---------------|----:|------------:|----------:|-------------:|------------:|------------:|-----------:|:-------------|----------:|---------:|:----------|
| H1_qoqGrowth_low_fwd63ret    | H1_qoq_growth  |  18 |  0.0189553  |  0.893008 |  0.0319981   |  0.00852105 | nan         |   0.750782 | True         | 0.371853  | 1        | FAIL      |
| H1_qoqGrowth_low_fwd63rv     | H1_qoq_growth  |  18 | -0.00758632 | -0.398475 | -0.000289585 | -0.0134237  | nan         |  -0.703372 | True         | 0.69028   | 1        | FAIL      |
| H1_qoqGrowth_high_fwd63ret   | H1_qoq_growth  |  18 | -0.0189553  | -0.843678 | -0.0178275   | -0.020365   |  -0.51477   | nan        | True         | 0.398849  | 1        | FAIL      |
| H1_qoqGrowth_high_fwd63rv    | H1_qoq_growth  |  18 |  0.00758632 |  0.337503 |  0.00353461  |  0.012651   |   0.0987227 | nan        | True         | 0.735738  | 1        | FAIL      |
| H2_yoyGrowth_low_fwd63ret    | H2_yoy_growth  |  17 |  0.0172628  |  0.818776 |  0.0142428   |  0.021577   |   0.403908  | nan        | True         | 0.412914  | 1        | FAIL      |
| H2_yoyGrowth_low_fwd126ret   | H2_yoy_growth  |  17 |  0.0373646  |  1.46413  |  0.0425118   |  0.0300115  |   1.01985   | nan        | True         | 0.143158  | 1        | FAIL      |
| H2_yoyGrowth_high_fwd63ret   | H2_yoy_growth  |  16 | -0.0183417  | -1.17857  | -0.00857905  | -0.0241993  | nan         |  -1.15465  | True         | 0.23857   | 1        | FAIL      |
| H2_yoyGrowth_high_fwd126ret  | H2_yoy_growth  |  16 | -0.0396999  | -1.38737  | -0.0381441   | -0.0406334  | nan         |  -0.937456 | True         | 0.16533   | 1        | FAIL      |
| H3_yieldLevel_low_fwd63ret   | H3_yield_level |  19 |  0.0162742  |  2.17285  |  0.0223627   |  0.0127227  | nan         |   1.28947  | True         | 0.0297918 | 0.357502 | PARTIAL   |
| H3_yieldLevel_low_fwd126ret  | H3_yield_level |  19 |  0.0199242  |  1.99038  |  0.0252446   |  0.0168206  | nan         |   1.47354  | True         | 0.0465491 | 0.558589 | FAIL      |
| H3_yieldLevel_high_fwd63ret  | H3_yield_level |  18 | -0.0171784  | -0.751506 | -0.00688318  | -0.0333565  |  -0.210575  | nan        | True         | 0.452348  | 1        | FAIL      |
| H3_yieldLevel_high_fwd126ret | H3_yield_level |  18 | -0.0210311  | -0.750426 |  0.00487293  | -0.0617374  |   0.12475   | nan        | False        | 0.452998  | 1        | FAIL      |


OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - treat as noise given the severe power limitation here. Not moved to backtest_strategy stage.
