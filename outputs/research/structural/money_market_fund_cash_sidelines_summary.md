# FRED RMFSL (Retail Money Market Funds, "cash on the sidelines") vs SPX forward returns/vol

n=183 monthly observations, reference months 2011-05-01 to 2026-07-01, signal (1-month-lag publication proxy) dates 2011-06-01 to 2026-08-01. Limited to 2011-05+ by spy_gex_daily.csv price history start plus the 36-month rolling-z warmup. See script docstring for pre-registered H1-H3 and the RMFSL retail-only scope caveat. All features are trailing no-lookahead 36-month rolling z-scores (never raw-dollar-level quintiles) to avoid a mechanical scale-growth confound (RMFSL grew >3x nominal, $900B->$3085B, over the 2011-2026 study window).

Result: 0 PASS, 2 PARTIAL, 20 FAIL out of 22 cells (22 had a computable NW t-stat, Bonferroni m=22).

Best cell by |NW t|: H1_levelz_q2_fwd3m (family H1_level), n=36, NW t=-2.12, bonf_p=0.743, sign_agree=True, verdict=PARTIAL.

| hyp                                | family     |   n |         mean |       nw_t |     mean_H1 |       mean_H2 |       t_H1 |        t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:-----------------------------------|:-----------|----:|-------------:|-----------:|------------:|--------------:|-----------:|------------:|:-------------|----------:|---------:|:----------|
| H1_levelz_q1_lowest_fwd1m          | H1_level   |  37 | -0.00261672  | -0.38273   | -0.00261672 | nan           |  -0.38273  | nan         | False        | 0.70192   | 1        | FAIL      |
| H1_levelz_q1_lowest_fwd3m          | H1_level   |  37 | -0.00381552  | -0.297694  | -0.00381552 | nan           |  -0.297694 | nan         | False        | 0.765937  | 1        | FAIL      |
| H1_levelz_q2_fwd1m                 | H1_level   |  36 | -0.0091977   | -1.71325   | -0.00930443 |  -0.00904828  |  -1.36921  |  -1.03801   | True         | 0.0866672 | 1        | FAIL      |
| H1_levelz_q2_fwd3m                 | H1_level   |  36 | -0.0242358   | -2.1229    | -0.00929997 |  -0.0451459   |  -0.902137 |  -2.21011   | True         | 0.033762  | 0.742763 | PARTIAL   |
| H1_levelz_q3_fwd1m                 | H1_level   |  37 |  0.00483935  |  0.93237   |  0.00463636 |   0.00510577  |   1.36289  |   0.44688   | True         | 0.351145  | 1        | FAIL      |
| H1_levelz_q3_fwd3m                 | H1_level   |  37 |  0.0141899   |  1.83525   |  0.00584389 |   0.025144    |   0.868908 |   1.81866   | True         | 0.0664683 | 1        | FAIL      |
| H1_levelz_q4_fwd1m                 | H1_level   |  36 |  0.0047049   |  0.643846  |  0.0115042  |   0.00385499  | nan        |   0.471731  | True         | 0.519676  | 1        | FAIL      |
| H1_levelz_q4_fwd3m                 | H1_level   |  36 | -0.000252388 | -0.0158972 | -0.00906828 |   0.000849599 | nan        |   0.0499105 | False        | 0.987316  | 1        | FAIL      |
| H1_levelz_q5_record_cashpile_fwd1m | H1_level   |  37 |  0.00214875  |  0.337012  | -0.019334   |   0.00807501  | nan        |   1.17103   | False        | 0.736108  | 1        | FAIL      |
| H1_levelz_q5_record_cashpile_fwd3m | H1_level   |  37 |  0.013452    |  1.04547   | -0.0319276  |   0.0259705   | nan        |   2.06776   | False        | 0.295808  | 1        | FAIL      |
| H2_growthz_q1_shrinking_most_fwd1m | H2_growth  |  37 | -0.0017696   | -0.36274   | -0.00707084 |  -0.000307185 | nan        |  -0.0537889 | True         | 0.716799  | 1        | FAIL      |
| H2_growthz_q1_shrinking_most_fwd3m | H2_growth  |  37 | -0.0105176   | -0.899205  | -0.0242897  |  -0.00671841  | nan        |  -0.461681  | True         | 0.368543  | 1        | FAIL      |
| H2_growthz_q2_fwd1m                | H2_growth  |  36 | -0.00252334  | -0.394252  | -0.0038922  |  -0.000812271 |  -0.593197 |  -0.0695683 | True         | 0.693395  | 1        | FAIL      |
| H2_growthz_q2_fwd3m                | H2_growth  |  36 | -0.0108463   | -0.898593  | -0.00931706 |  -0.0127578   |  -1.16295  |  -0.522237  | True         | 0.368869  | 1        | FAIL      |
| H2_growthz_q3_fwd1m                | H2_growth  |  37 |  0.000309574 |  0.0428133 | -0.00587225 |   0.0195419   |  -0.695194 | nan         | False        | 0.96585   | 1        | FAIL      |
| H2_growthz_q3_fwd3m                | H2_growth  |  37 | -0.00412918  | -0.323419  | -0.0169583  |   0.0357838   |  -1.10008  | nan         | False        | 0.746378  | 1        | FAIL      |
| H2_growthz_q4_fwd1m                | H2_growth  |  36 | -0.00321083  | -0.403252  | -0.00325931 |  -0.00312507  |  -0.403366 |  -0.173869  | True         | 0.686763  | 1        | FAIL      |
| H2_growthz_q4_fwd3m                | H2_growth  |  36 |  0.00410745  |  0.354083  |  0.0107345  |  -0.00761736  |   1.00957  |  -0.31124   | False        | 0.723276  | 1        | FAIL      |
| H2_growthz_q5_growing_most_fwd1m   | H2_growth  |  37 |  0.00703922  |  1.32868   |  0.0058579  |   0.00760626  |   1.07037  |   1.02736   | True         | 0.183953  | 1        | FAIL      |
| H2_growthz_q5_growing_most_fwd3m   | H2_growth  |  37 |  0.0212035   |  2.08718   |  0.00859597 |   0.0272551   |   1.01699  |   1.92399   | True         | 0.0368722 | 0.811188 | PARTIAL   |
| H3_accumulation_shock_fwd3m_ret    | H3_extreme |  68 |  0.0101688   |  0.948301  | -0.0243079  |   0.0175567   |  -1.12104  |   1.51219   | False        | 0.342976  | 1        | FAIL      |
| H3_accumulation_shock_fwd3m_rv     | H3_extreme |  68 |  0.0119482   |  0.621141  | -0.00324539 |   0.0152039   |  -0.153766 |   0.664889  | False        | 0.534507  | 1        | FAIL      |


OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - treat as noise until an independent holdout or additional data confirms it. Not moved to backtest_strategy stage.
