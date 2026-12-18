# Buffett Indicator (total US corporate equity market value / nominal GDP) vs SPX forward returns/vol

n=60 quarterly observations, signal dates (quarter_end + 90-day publication-lag proxy) 2011-06-29 to 2026-03-31. Limited to 2011-05+ by spy_gex_daily.csv SPX price history start, same binding constraint as every other monthly/quarterly macro study in this program. **Pre-registered power caveat: quarterly frequency gives only n=60, near gdpnow_growth_nowcast's n=60 (the thinnest regular-frequency sample in the program before this one).** Buffett ratio z-scored vs its own 40-quarter (10y) trailing mean/std to guard against the secular-uptrend scale confound (queue thesis's own pre-registered discipline). See script docstring for pre-registered H1-H3.

Result: 0 PASS, 2 PARTIAL, 20 FAIL out of 22 cells (22 had a computable NW t-stat, Bonferroni m=22).

Best cell by |NW t|: H1_zlevel_q1_fwd126ret (family H1_level), n=12, NW t=+2.70, bonf_p=0.15, sign_agree=True, verdict=PARTIAL.

| hyp                              | family      |   n |       nw_t |   bonf_p |      mean_H1 |      mean_H2 | sign_agree   | verdict   |
|:---------------------------------|:------------|----:|-----------:|---------:|-------------:|-------------:|:-------------|:----------|
| H1_zlevel_q1_fwd63ret            | H1_level    |  12 |  1.84746   | 1        |  0.0131405   |  0.0239815   | True         | FAIL      |
| H1_zlevel_q1_fwd126ret           | H1_level    |  12 |  2.7047    | 0.150406 |  0.0244613   |  0.0545527   | True         | PARTIAL   |
| H1_zlevel_q2_fwd63ret            | H1_level    |  12 | -1.12596   | 1        | -0.0231976   | -0.0170192   | True         | FAIL      |
| H1_zlevel_q2_fwd126ret           | H1_level    |  12 |  0.238442  | 1        | -0.0118265   |  0.0250301   | False        | FAIL      |
| H1_zlevel_q3_fwd63ret            | H1_level    |  12 | -0.146588  | 1        | -0.0081588   |  0.00906713  | False        | FAIL      |
| H1_zlevel_q3_fwd126ret           | H1_level    |  12 | -1.262     | 1        | -0.0168136   | -0.0540804   | True         | FAIL      |
| H1_zlevel_q4_fwd63ret            | H1_level    |  12 |  0.639611  | 1        | -0.0113233   |  0.0264256   | False        | FAIL      |
| H1_zlevel_q4_fwd126ret           | H1_level    |  12 |  1.88018   | 1        |  0.00728117  |  0.0483642   | True         | FAIL      |
| H1_zlevel_q5_fwd63ret            | H1_level    |  12 | -0.433804  | 1        | -0.0118844   | -0.00756299  | True         | FAIL      |
| H1_zlevel_q5_fwd126ret           | H1_level    |  12 | -1.12168   | 1        | -0.0527089   | -0.0454445   | True         | FAIL      |
| H2_qoqchg_q1_fwd63ret            | H2_momentum |  12 |  0.77774   | 1        |  0.0152047   |  0.00834594  | True         | FAIL      |
| H2_qoqchg_q1_fwd126ret           | H2_momentum |  12 | -0.564774  | 1        | -0.0452924   | -0.000962915 | True         | FAIL      |
| H2_qoqchg_q2_fwd63ret            | H2_momentum |  12 | -0.412945  | 1        |  0.00631346  | -0.0829871   | False        | FAIL      |
| H2_qoqchg_q2_fwd126ret           | H2_momentum |  12 | -0.43316   | 1        |  0.00955104  | -0.111155    | False        | FAIL      |
| H2_qoqchg_q3_fwd63ret            | H2_momentum |  12 |  0.0446915 | 1        | -0.0356191   |  0.0521732   | False        | FAIL      |
| H2_qoqchg_q3_fwd126ret           | H2_momentum |  12 | -0.379282  | 1        | -0.0400459   |  0.0380695   | False        | FAIL      |
| H2_qoqchg_q4_fwd63ret            | H2_momentum |  12 | -0.992218  | 1        | -0.0170757   | -0.0440609   | True         | FAIL      |
| H2_qoqchg_q4_fwd126ret           | H2_momentum |  12 | -0.431718  | 1        | -0.000503001 | -0.0321384   | True         | FAIL      |
| H2_qoqchg_q5_fwd63ret            | H2_momentum |  12 |  1.40656   | 1        |  0.00845989  |  0.0243736   | True         | FAIL      |
| H2_qoqchg_q5_fwd126ret           | H2_momentum |  12 |  2.12472   | 0.739417 |  0.065058    |  0.043015    | True         | PARTIAL   |
| H3_extreme_overvalued_fwd126_ret | H3_extreme  |  24 | -0.22251   | 1        | -0.0260467   |  0.00458677  | False        | FAIL      |
| H3_extreme_overvalued_fwd126_rv  | H3_extreme  |  24 |  0.442334  | 1        | -0.0228423   |  0.0237446   | False        | FAIL      |


OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - treat as noise given the severe quarterly power ceiling. Not moved to backtest_strategy stage.
