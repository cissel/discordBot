# FRED M2SL (M2 Money Stock) growth/level regime vs SPX forward returns/vol

n=184 monthly observations, reference months 2011-05-01 to 2026-08-01, signal (1-month-lag publication proxy) dates 2011-06-01 to 2026-09-01. Limited to 2011-05+ by spy_gex_daily.csv price history start plus the 36-month rolling-z warmup. See script docstring for pre-registered H1-H3 and the classic monetarist-decline skeptical prior. All features are trailing no-lookahead 36-month rolling z-scores (never raw-dollar-level quintiles) to avoid a mechanical scale-growth confound (M2SL grew from ~$8.8T to ~$22T over the 2011-2026 study window).

Result: 0 PASS, 0 PARTIAL, 24 FAIL out of 24 cells (24 had a computable NW t-stat, Bonferroni m=24).

Best cell by |NW t|: H2_growthz_q1_contracting_most_fwd1m (family H2_growth), n=37, NW t=-1.81, bonf_p=1, sign_agree=True, verdict=FAIL.

| hyp                                  | family     |   n |         mean |       nw_t |       mean_H1 |      mean_H2 |         t_H1 |        t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:-------------------------------------|:-----------|----:|-------------:|-----------:|--------------:|-------------:|-------------:|------------:|:-------------|----------:|---------:|:----------|
| H1_levelz_q1_lowest_fwd1m            | H1_level   |  37 | -0.00348545  | -0.512749  | nan           | -0.00348545  | nan          |  -0.512749  | False        | 0.608127  |        1 | FAIL      |
| H1_levelz_q1_lowest_fwd3m            | H1_level   |  37 | -0.00491325  | -0.330208  | nan           | -0.00491325  | nan          |  -0.330208  | False        | 0.741242  |        1 | FAIL      |
| H1_levelz_q2_fwd1m                   | H1_level   |  37 | -0.00392993  | -0.675484  |  -0.00481681  | -0.000128979 |  -0.755259   | nan         | True         | 0.499368  |        1 | FAIL      |
| H1_levelz_q2_fwd3m                   | H1_level   |  37 | -0.0089952   | -0.723938  |   0.000595385 | -0.0500977   |   0.0470358  | nan         | False        | 0.469104  |        1 | FAIL      |
| H1_levelz_q3_fwd1m                   | H1_level   |  36 |  0.00209433  |  0.434647  |   9.94606e-06 |  0.0107296   |   0.00212191 | nan         | True         | 0.663818  |        1 | FAIL      |
| H1_levelz_q3_fwd3m                   | H1_level   |  36 | -0.00793701  | -0.972618  |  -0.0148832   |  0.0208402   |  -1.75029    | nan         | False        | 0.330743  |        1 | FAIL      |
| H1_levelz_q4_fwd1m                   | H1_level   |  37 |  0.00189204  |  0.358662  |  -0.00417191  |  0.013087    |  -0.653505   |   1.71743   | False        | 0.719848  |        1 | FAIL      |
| H1_levelz_q4_fwd3m                   | H1_level   |  37 |  0.00556847  |  0.550842  |  -0.00610411  |  0.0271178   |  -0.460983   |   2.99487   | False        | 0.581742  |        1 | FAIL      |
| H1_levelz_q5_highest_fwd1m           | H1_level   |  37 |  0.0034856   |  0.41269   |   0.00108505  |  0.00425721  | nan          |   0.439277  | True         | 0.679834  |        1 | FAIL      |
| H1_levelz_q5_highest_fwd3m           | H1_level   |  37 |  0.0160625   |  0.978233  |   0.020954    |  0.0144902   | nan          |   0.721966  | True         | 0.327959  |        1 | FAIL      |
| H2_growthz_q1_contracting_most_fwd1m | H2_growth  |  37 | -0.0111612   | -1.80721   |  -0.012569    | -0.00884836  |  -1.67079    |  -0.797264  | True         | 0.0707298 |        1 | FAIL      |
| H2_growthz_q1_contracting_most_fwd3m | H2_growth  |  37 | -0.0176517   | -1.59909   |  -0.0249234   | -0.00570524  |  -1.74006    |  -0.351912  | True         | 0.109801  |        1 | FAIL      |
| H2_growthz_q2_fwd1m                  | H2_growth  |  37 |  0.00271951  |  0.522621  |   0.0036489   |  0.00135641  |   0.660332   |   0.13712   | True         | 0.601238  |        1 | FAIL      |
| H2_growthz_q2_fwd3m                  | H2_growth  |  37 | -0.00036758  | -0.0362522 |   0.000834055 | -0.00212998  |   0.153977   |  -0.0904333 | False        | 0.971081  |        1 | FAIL      |
| H2_growthz_q3_fwd1m                  | H2_growth  |  36 |  0.00369582  |  0.944028  |   0.00172248  |  0.0052745   |   0.359287   |   0.901288  | True         | 0.345156  |        1 | FAIL      |
| H2_growthz_q3_fwd3m                  | H2_growth  |  36 | -0.00470201  | -0.53051   |  -0.00400797  | -0.00525725  |  -0.421453   |  -0.376126  | True         | 0.595758  |        1 | FAIL      |
| H2_growthz_q4_fwd1m                  | H2_growth  |  37 | -0.00387211  | -0.673564  |  -0.00612663  | -0.00195577  |  -0.732649   |  -0.248018  | True         | 0.500588  |        1 | FAIL      |
| H2_growthz_q4_fwd3m                  | H2_growth  |  37 |  0.000525548 |  0.0431874 |   0.00362428  | -0.00210837  |   0.269852   |  -0.109883  | False        | 0.965552  |        1 | FAIL      |
| H2_growthz_q5_expanding_most_fwd1m   | H2_growth  |  37 |  0.00871787  |  1.14002   |   0.00363061  |  0.0118145   |   0.394543   |   1.08457   | True         | 0.254276  |        1 | FAIL      |
| H2_growthz_q5_expanding_most_fwd3m   | H2_growth  |  37 |  0.0220686   |  1.37163   |   0.0132671   |  0.0274261   |   0.703877   |   1.19759   | True         | 0.170179  |        1 | FAIL      |
| H3_contraction_shock_fwd3m_ret       | H3_extreme |  25 | -0.0136027   | -0.948855  |  -0.0339499   |  0.0225701   |  -1.96313    | nan         | False        | 0.342694  |        1 | FAIL      |
| H3_contraction_shock_fwd3m_rv        | H3_extreme |  25 |  0.00876754  |  0.599554  |   0.0101609   |  0.00629042  |   0.549114   | nan         | True         | 0.548803  |        1 | FAIL      |
| H3_expansion_shock_fwd3m_ret         | H3_extreme |  23 |  0.0213228   |  0.917826  |   0.00523703  |  0.0283603   | nan          |   0.872535  | True         | 0.35871   |        1 | FAIL      |
| H3_expansion_shock_fwd3m_rv          | H3_extreme |  23 |  0.0578429   |  1.1609    |  -0.0574328   |  0.108276    | nan          |   1.75418   | False        | 0.245682  |        1 | FAIL      |


OVERALL VERDICT: FAIL. No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves sign agreement). Neither the level z-score test, the YoY growth-rate z-score test (the program's primary pre-registered claim), nor the extreme expansion/contraction shock events show a stable forward-return or forward-vol signature in SPX 2011-2026 at monthly sampling. Confirms the pre-registered skeptical prior that simple M2-growth equity-timing models do not survive this repo's discipline, consistent with the program's broader pattern that monthly-frequency macro/flow variables are underpowered against the Bonferroni-corrected bar.
