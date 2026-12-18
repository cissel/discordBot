# Factor/style rotation (size + value/growth) vs SPX forward returns/vol

n=2700 trading days, 2016-01-04 to 2026-09-29 (Alpaca feed=sip IWM/VTV/VUG, sample limited to 2016+ since that is this ETF-set's sip history start, shorter than most other studies in this program). See script docstring for H1-H5.

Result: 1 PASS, 1 PARTIAL, 30 FAIL out of 32 cells (32 had a computable NW t-stat, Bonferroni m=32).

Best cell by |NW t|: H3_styleLevel_q4_fwd63excess (family H3_style_level), n=540, NW t=+4.59, bonf_p=0.000144, sign_agree=True, verdict=PASS.

| hyp                                  | family         |   n |         mean |       nw_t |       mean_H1 |       mean_H2 |       t_H1 |        t_H2 | sign_agree   |       raw_p |      bonf_p | verdict   |
|:-------------------------------------|:---------------|----:|-------------:|-----------:|--------------:|--------------:|-----------:|------------:|:-------------|------------:|------------:|:----------|
| H1_sizeLevel_q1_lowest_fwd21excess   | H1_size_level  | 540 |  0.00559548  |  0.945907  | nan           |   0.00559548  | nan        |   0.945907  | False        | 0.344196    | 1           | FAIL      |
| H1_sizeLevel_q1_lowest_fwd63excess   | H1_size_level  | 540 |  0.0154697   |  1.09947   | nan           |   0.0154697   | nan        |   1.09947   | False        | 0.271563    | 1           | FAIL      |
| H1_sizeLevel_q2_fwd21excess          | H1_size_level  | 540 |  0.00622622  |  0.880092  |   0.0416232   |  -0.00410497  |   2.82579  |  -0.621704  | False        | 0.378809    | 1           | FAIL      |
| H1_sizeLevel_q2_fwd63excess          | H1_size_level  | 540 |  0.0157551   |  0.965643  |   0.0842244   |  -0.00528581  |   2.98384  |  -0.373323  | False        | 0.334223    | 1           | FAIL      |
| H1_sizeLevel_q3_fwd21excess          | H1_size_level  | 540 | -0.0118661   | -1.19414   |  -0.00913836  |  -0.0139207   |  -0.471866 |  -1.47567   | True         | 0.232423    | 1           | FAIL      |
| H1_sizeLevel_q3_fwd63excess          | H1_size_level  | 540 | -0.0178851   | -1.08114   |   0.01094     |  -0.0395975   |   0.530674 |  -2.03202   | False        | 0.279635    | 1           | FAIL      |
| H1_sizeLevel_q4_fwd21excess          | H1_size_level  | 540 | -0.000381371 | -0.0840162 |  -0.00203145  |   0.0103441   |  -0.403275 |   1.56944   | False        | 0.933044    | 1           | FAIL      |
| H1_sizeLevel_q4_fwd63excess          | H1_size_level  | 540 | -0.006653    | -0.779877  |  -0.00695498  |  -0.00469016  |  -0.728565 |  -0.398867  | True         | 0.435463    | 1           | FAIL      |
| H1_sizeLevel_q5_highest_fwd21excess  | H1_size_level  | 540 |  0.000425755 |  0.11221   |   5.87958e-05 |   0.0165719   |   0.015233 |  32.5776    | True         | 0.910657    | 1           | FAIL      |
| H1_sizeLevel_q5_highest_fwd63excess  | H1_size_level  | 540 | -0.00547246  | -0.444363  |  -0.00610814  |   0.0224975   |  -0.490225 |  10.3815    | False        | 0.65678     | 1           | FAIL      |
| H2_sizeMom_q1_lowest_fwd21excess     | H2_size_mom    | 528 |  0.000825938 |  0.105725  |   0.0093038   |  -0.00348566  |   0.575909 |  -0.42352   | False        | 0.915801    | 1           | FAIL      |
| H2_sizeMom_q2_fwd21excess            | H2_size_mom    | 527 | -0.0129085   | -1.68788   |  -0.0237675   |  -0.000119929 |  -2.05962  |  -0.0146786 | True         | 0.0914347   | 1           | FAIL      |
| H2_sizeMom_q3_fwd21excess            | H2_size_mom    | 527 |  3.489e-05   |  0.0101161 |   0.00270131  |  -0.00229941  |   0.602782 |  -0.459866  | False        | 0.991929    | 1           | FAIL      |
| H2_sizeMom_q4_fwd21excess            | H2_size_mom    | 527 |  0.00571806  |  1.75515   |   0.00905668  |   0.00294746  |   2.44615  |   0.598126  | True         | 0.0792329   | 1           | FAIL      |
| H2_sizeMom_q5_highest_fwd21excess    | H2_size_mom    | 528 |  0.00450443  |  1.13331   |   0.00994197  |  -0.00524862  |   2.75962  |  -0.617123  | False        | 0.257082    | 1           | FAIL      |
| H3_styleLevel_q1_lowest_fwd21excess  | H3_style_level | 540 |  0.00072919  |  0.182987  |   0.00072919  | nan           |   0.182987 | nan         | False        | 0.854808    | 1           | FAIL      |
| H3_styleLevel_q1_lowest_fwd63excess  | H3_style_level | 540 |  0.00494671  |  0.751122  |   0.00494671  | nan           |   0.751122 | nan         | False        | 0.452579    | 1           | FAIL      |
| H3_styleLevel_q2_fwd21excess         | H3_style_level | 540 | -0.000889243 | -0.195437  |  -0.00140192  |   0.00261036  |  -0.291476 |   0.193965  | False        | 0.845051    | 1           | FAIL      |
| H3_styleLevel_q2_fwd63excess         | H3_style_level | 540 | -0.0192336   | -1.44295   |  -0.0220809   |   0.000201851 |  -1.39573  |   0.0377235 | False        | 0.149034    | 1           | FAIL      |
| H3_styleLevel_q3_fwd21excess         | H3_style_level | 540 | -0.0094186   | -0.841197  |  -0.00791248  |  -0.00986754  |  -0.208038 |  -1.08747   | True         | 0.400238    | 1           | FAIL      |
| H3_styleLevel_q3_fwd63excess         | H3_style_level | 540 | -0.00823957  | -0.383302  |   0.0385233   |  -0.0221785   |   0.868322 |  -1.07199   | False        | 0.701496    | 1           | FAIL      |
| H3_styleLevel_q4_fwd21excess         | H3_style_level | 540 |  0.0121409   |  2.56771   |   0.02008     |   0.00977437  |   3.70692  |   1.67769   | True         | 0.0102373   | 0.327594    | PARTIAL   |
| H3_styleLevel_q4_fwd63excess         | H3_style_level | 540 |  0.0317648   |  4.58694   |   0.0407106   |   0.0290191   |   7.61064  |   3.37895   | True         | 4.49793e-06 | 0.000143934 | PASS      |
| H3_styleLevel_q5_highest_fwd21excess | H3_style_level | 540 | -0.0025622   | -0.659805  |   0.0087476   |  -0.00485438  |   0.867766 |  -1.20319   | False        | 0.509379    | 1           | FAIL      |
| H3_styleLevel_q5_highest_fwd63excess | H3_style_level | 540 | -0.00903433  | -0.645505  |   0.0465637   |  -0.0211093   |   5.91982  |  -1.58548   | False        | 0.5186      | 1           | FAIL      |
| H4_styleMom_q1_lowest_fwd21excess    | H4_style_mom   | 528 | -0.000530046 | -0.0678105 |   0.00574438  |  -0.00304314  |   0.500834 |  -0.307837  | False        | 0.945936    | 1           | FAIL      |
| H4_styleMom_q2_fwd21excess           | H4_style_mom   | 527 |  0.00605287  |  1.59498   |   0.00459836  |   0.00888062  |   0.896947 |   1.73426   | True         | 0.110718    | 1           | FAIL      |
| H4_styleMom_q3_fwd21excess           | H4_style_mom   | 527 | -0.0027032   | -0.755859  |  -0.00354448  |  -0.00131658  |  -0.871727 |  -0.197021  | True         | 0.449734    | 1           | FAIL      |
| H4_styleMom_q4_fwd21excess           | H4_style_mom   | 527 | -0.000924075 | -0.264467  |   0.00112496  |  -0.0029346   |   0.281965 |  -0.527144  | False        | 0.79142     | 1           | FAIL      |
| H4_styleMom_q5_highest_fwd21excess   | H4_style_mom   | 528 | -0.00370257  | -0.363372  |  -0.00259766  |  -0.00437089  |  -0.105368 |  -0.654613  | True         | 0.716327    | 1           | FAIL      |
| H5_lowestSizeRatio_fwd21rv_excess    | H5_vol         | 540 | -0.00847757  | -0.624343  | nan           |  -0.00847757  | nan        |  -0.624343  | False        | 0.532403    | 1           | FAIL      |
| H5_highestStyleRatio_fwd21rv_excess  | H5_vol         | 540 | -0.0117298   | -1.80399   |   0.0356234   |  -0.021327    |   3.05974  |  -3.79944   | False        | 0.071233    | 1           | FAIL      |

## Post-hoc robustness checks (disclosed, not pre-registered)

**H3_styleLevel_q4_fwd63excess**: event-days by year = {2020: 76, 2021: 113, 2022: 10, 2023: 34, 2024: 188, 2025: 45, 2026: 74}. Biggest single year = 2024 (35% of event-days). Excluding that year: n=352, NW t=+3.95. Late-period (last 20%) holdout: n=194, NW t=+2.97. Robust to both checks.



OVERALL VERDICT: PASS. At least one cell clears the full bar and survives post-hoc robustness checks. Flag for backtest_strategy stage before any further action.
