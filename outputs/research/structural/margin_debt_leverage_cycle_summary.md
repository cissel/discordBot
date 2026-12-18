# FINRA aggregate margin debt (Minsky leverage cycle) vs SPX forward returns/vol

n=354 monthly observations, reference months 1997-01-01 to 2026-06-01, signal (publication) dates 1997-02-18 to 2026-07-18. Limited to 2011-05+ by spy_gex_daily.csv price history start. See script docstring for pre-registered H1-H4 and the leverage-ratio price-normalization design rationale.

Result: 0 PASS, 0 PARTIAL, 22 FAIL out of 22 cells (22 had a computable NW t-stat, Bonferroni m=22).

Best cell by |NW t|: H1_debtYoY_q2_fwd3m (family H1_raw_growth), n=68, NW t=+1.35, bonf_p=1, sign_agree=False, verdict=FAIL.

| hyp                         | family             |   n |         mean |       nw_t |     mean_H1 |     mean_H2 |           t_H1 |      t_H2 | sign_agree   |    raw_p |   bonf_p | verdict   |
|:----------------------------|:-------------------|----:|-------------:|-----------:|------------:|------------:|---------------:|----------:|:-------------|---------:|---------:|:----------|
| H1_debtYoY_q1_lowest_fwd1m  | H1_raw_growth      |  69 | -0.0026212   | -0.486433  | -0.0248697  |  0.0319876  |   -1.65231e+16 |  4.63261  | False        | 0.62666  |        1 | FAIL      |
| H1_debtYoY_q1_lowest_fwd3m  | H1_raw_growth      |  69 | -0.00787551  | -0.720217  | -0.0462986  |  0.0518938  |  nan           |  4.06069  | False        | 0.471391 |        1 | FAIL      |
| H1_debtYoY_q2_fwd1m         | H1_raw_growth      |  68 |  0.00770402  |  1.19716   | -0.00614454 |  0.0130739  |   -0.579803    |  1.68155  | False        | 0.231246 |        1 | FAIL      |
| H1_debtYoY_q2_fwd3m         | H1_raw_growth      |  68 |  0.0170175   |  1.35003   | -0.00968509 |  0.0273716  |   -0.442764    |  1.86047  | False        | 0.177007 |        1 | FAIL      |
| H1_debtYoY_q3_fwd1m         | H1_raw_growth      |  68 |  0.00223059  |  0.41197   | -0.0233214  |  0.0309765  |  -15.2819      |  5.46871  | False        | 0.680362 |        1 | FAIL      |
| H1_debtYoY_q3_fwd3m         | H1_raw_growth      |  68 |  0.000206669 |  0.0183485 | -0.044175   |  0.0501361  |  -21.1195      |  4.30013  | False        | 0.985361 |        1 | FAIL      |
| H1_debtYoY_q4_fwd1m         | H1_raw_growth      |  68 | -0.00344775  | -0.815707  | -0.0227105  |  0.015815   |   -9.29609     |  3.57005  | False        | 0.414667 |        1 | FAIL      |
| H1_debtYoY_q4_fwd3m         | H1_raw_growth      |  68 | -0.00165603  | -0.1719    | -0.0435859  |  0.0402738  |  -12.7353      |  6.00589  | False        | 0.863516 |        1 | FAIL      |
| H1_debtYoY_q5_highest_fwd1m | H1_raw_growth      |  69 | -0.00377164  | -0.840163  | -0.0242887  |  0.0245277  |  -15.4675      |  5.06012  | False        | 0.400817 |        1 | FAIL      |
| H1_debtYoY_q5_highest_fwd3m | H1_raw_growth      |  69 | -0.007467    | -0.749844  | -0.0460116  |  0.045698   | -180.341       |  4.98567  | False        | 0.453349 |        1 | FAIL      |
| H2_levYoY_q1_lowest_fwd1m   | H2_leverage_growth |  34 |  0.00261514  |  0.249308  | -0.00273998 |  0.00454298 |  nan           |  0.332769 | False        | 0.803123 |        1 | FAIL      |
| H2_levYoY_q1_lowest_fwd3m   | H2_leverage_growth |  34 | -0.000177732 | -0.010102  |  0.0222966  | -0.00826849 |  nan           | -0.360254 | False        | 0.99194  |        1 | FAIL      |
| H2_levYoY_q2_fwd1m          | H2_leverage_growth |  34 | -0.000859009 | -0.150992  |  0.00699453 | -0.0108068  |    1.25911     | -1.0863   | False        | 0.879982 |        1 | FAIL      |
| H2_levYoY_q2_fwd3m          | H2_leverage_growth |  34 | -0.00640714  | -0.614894  | -0.00844353 | -0.00382772 |   -1.22735     | -0.17486  | True         | 0.538625 |        1 | FAIL      |
| H2_levYoY_q3_fwd1m          | H2_leverage_growth |  33 | -0.000351209 | -0.061872  | -0.00669198 |  0.0107451  |   -1.59721     |  0.845783 | False        | 0.950665 |        1 | FAIL      |
| H2_levYoY_q3_fwd3m          | H2_leverage_growth |  33 | -0.000147775 | -0.0153588 | -0.00882697 |  0.0150408  |   -0.724606    |  0.799583 | False        | 0.987746 |        1 | FAIL      |
| H2_levYoY_q4_fwd1m          | H2_leverage_growth |  34 | -0.0010951   | -0.191971  | -0.00882424 |  0.0150658  |   -1.60661     |  1.40171  | False        | 0.847765 |        1 | FAIL      |
| H2_levYoY_q4_fwd3m          | H2_leverage_growth |  34 |  0.00188399  |  0.151498  | -0.0193738  |  0.0463321  |   -1.62348     |  4.01381  | False        | 0.879583 |        1 | FAIL      |
| H2_levYoY_q5_highest_fwd1m  | H2_leverage_growth |  34 | -0.000320148 | -0.0566386 | -0.00372584 |  0.0015375  |   -0.36913     |  0.224799 | False        | 0.954833 |        1 | FAIL      |
| H2_levYoY_q5_highest_fwd3m  | H2_leverage_growth |  34 |  0.00484431  |  0.658337  |  0.00714526 |  0.00358925 |    0.665906    |  0.357401 | True         | 0.510321 |        1 | FAIL      |
| H3_delever_fwd3m_ret        | H3_extreme         |  36 | -0.000594337 | -0.0349409 | -0.00193467 |  0.00245186 |   -0.0794789   |  0.133478 | False        | 0.972127 |        1 | FAIL      |
| H3_delever_fwd3m_rv         | H3_extreme         |  36 |  0.0422976   |  1.24754   |  0.0508785  |  0.0227954  |    1.09239     |  0.784226 | True         | 0.212201 |        1 | FAIL      |


OVERALL VERDICT: FAIL. No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves sign agreement). Neither raw margin-debt growth (mechanically correlated with price momentum) nor the price-normalized leverage-ratio growth, nor extreme leverage z-score events, nor the Minsky rollover signature show a stable forward-return or forward-vol signature in SPX 2011-2026 at monthly sampling. Consistent with this repo's broader finding that macro/positioning-level regime variables (COT, dollar regime, implied correlation) rarely translate into a clean forward-return edge even when a plausible mechanism exists.
