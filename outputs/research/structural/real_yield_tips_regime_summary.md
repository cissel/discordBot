# 10-year TIPS real yield (FRED DFII10) level and momentum vs SPX forward return/vol

n=3881 trading days, 2011-05-02 to 2026-10-06 (bounded by spy_gex_daily.csv SPX series start ~2011-05; DFII10 itself available back to 2003). FRED DFII10 merged onto the SPX calendar via fetchRealYield.py (new fetch script). Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). See script docstring for H1-H4.

Result: 0 PASS, 0 PARTIAL, 24 FAIL out of 24 cells (24 had a computable NW t-stat, Bonferroni m=24).

Best cell by |NW t|: H1_level_q1_lowest_fwd21excess (family H1_level), n=779, NW t=+1.79, bonf_p=1, sign_agree=True, verdict=FAIL.

| hyp                              | family      |   n |         mean |        nw_t |       mean_H1 |      mean_H2 |        t_H1 |        t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:---------------------------------|:------------|----:|-------------:|------------:|--------------:|-------------:|------------:|------------:|:-------------|----------:|---------:|:----------|
| H1_level_q1_lowest_fwd21excess   | H1_level    | 779 |  0.00737982  |  1.79082    |   0.00702743  |  0.0075615   |   1.35402   |  1.35696    | True         | 0.0733223 |        1 | FAIL      |
| H1_level_q1_lowest_fwd63excess   | H1_level    | 779 |  0.0143413   |  1.01226    |   0.0182608   |  0.0123206   |   1.73824   |  0.592008   | True         | 0.311416  |        1 | FAIL      |
| H1_level_q2_fwd21excess          | H1_level    | 796 | -0.0060846   | -1.04664    |   0.0013796   | -0.023071    |   0.334214  | -1.49491    | False        | 0.295264  |        1 | FAIL      |
| H1_level_q2_fwd63excess          | H1_level    | 796 | -0.00962393  | -0.819041   |   0.000792664 | -0.0333292   |   0.0790705 | -1.18769    | False        | 0.412763  |        1 | FAIL      |
| H1_level_q3_fwd21excess          | H1_level    | 758 | -0.00136579  | -0.354013   |  -0.00119629  | -0.00270782  |  -0.311664  | -0.161515   | True         | 0.723329  |        1 | FAIL      |
| H1_level_q3_fwd63excess          | H1_level    | 758 | -0.00673248  | -0.989389   |  -0.00496082  | -0.0207599   |  -0.671196  | -1.47085    | True         | 0.322473  |        1 | FAIL      |
| H1_level_q4_fwd21excess          | H1_level    | 773 | -0.00473434  | -0.979841   |  -0.0137935   |  0.00781988  |  -2.20583   |  1.28535    | False        | 0.327165  |        1 | FAIL      |
| H1_level_q4_fwd63excess          | H1_level    | 773 | -0.0141382   | -1.2172     |  -0.029177    |  0.0067026   |  -1.78896   |  0.727859   | False        | 0.223527  |        1 | FAIL      |
| H1_level_q5_highest_fwd21excess  | H1_level    | 775 |  0.00488951  |  1.02546    | nan           |  0.00488951  | nan         |  1.02546    | False        | 0.305146  |        1 | FAIL      |
| H1_level_q5_highest_fwd63excess  | H1_level    | 775 |  0.0170816   |  1.46737    | nan           |  0.0170816   | nan         |  1.46737    | False        | 0.142276  |        1 | FAIL      |
| H2_chg21_q1_lowest_fwd21excess   | H2_momentum | 800 |  0.00118124  |  0.208559   |   0.00532256  | -0.0020892   |   0.892669  | -0.235106   | False        | 0.834793  |        1 | FAIL      |
| H2_chg21_q1_lowest_fwd63excess   | H2_momentum | 800 |  0.00828028  |  1.06007    |   0.00699709  |  0.00929363  |   1.63026   |  0.684398   | True         | 0.289115  |        1 | FAIL      |
| H2_chg21_q2_fwd21excess          | H2_momentum | 745 | -0.000431038 | -0.145871   |   0.00361468  | -0.00557452  |   1.2535    | -1.08387    | False        | 0.884023  |        1 | FAIL      |
| H2_chg21_q2_fwd63excess          | H2_momentum | 745 | -1.19822e-05 | -0.00188255 |   0.00268956  | -0.00348897  |   0.472575  | -0.285597   | False        | 0.998498  |        1 | FAIL      |
| H2_chg21_q3_fwd21excess          | H2_momentum | 783 | -0.000472296 | -0.161588   |  -0.00386134  |  0.00348942  |  -1.17624   |  0.710634   | False        | 0.87163   |        1 | FAIL      |
| H2_chg21_q3_fwd63excess          | H2_momentum | 783 | -0.000393283 | -0.065168   |  -0.00410753  |  0.00407228  |  -0.700384  |  0.367972   | False        | 0.94804   |        1 | FAIL      |
| H2_chg21_q4_fwd21excess          | H2_momentum | 761 |  0.00239896  |  0.702643   |  -0.00556945  |  0.0117068   |  -1.43098   |  2.48097    | False        | 0.482278  |        1 | FAIL      |
| H2_chg21_q4_fwd63excess          | H2_momentum | 761 |  0.00358551  |  0.41748    |  -0.00983345  |  0.0197197   |  -1.20673   |  1.3683     | False        | 0.676327  |        1 | FAIL      |
| H2_chg21_q5_highest_fwd21excess  | H2_momentum | 771 | -0.00133695  | -0.259678   |  -0.00882507  |  0.00389154  |  -1.86437   |  0.491237   | False        | 0.795112  |        1 | FAIL      |
| H2_chg21_q5_highest_fwd63excess  | H2_momentum | 771 | -0.0078036   | -0.796927   |  -0.0184863   | -3.66068e-05 |  -1.52867   | -0.00234705 | True         | 0.425493  |        1 | FAIL      |
| H3_vol_q5_highest_fwd21rv_excess | H3_vol      | 771 |  0.0105358   |  1.04506    |  -0.0158672   |  0.0289714   |  -1.50877   |  2.07421    | False        | 0.295997  |        1 | FAIL      |
| H3_vol_q1_lowest_fwd21rv_excess  | H3_vol      | 800 |  0.0138936   |  0.773745   |  -0.00197244  |  0.0264232   |  -0.100946  |  0.949554   | False        | 0.439082  |        1 | FAIL      |
| H4_shock_event_fwd21excess       | H4_shock    | 388 | -0.00177095  | -0.226295   |   0.00119627  | -0.00372373  |   0.206935  | -0.296836   | False        | 0.820972  |        1 | FAIL      |
| H4_shock_event_fwd63excess       | H4_shock    | 388 | -0.00576466  | -0.345971   |   0.00123082  | -0.0106393   |   0.164949  | -0.373244   | False        | 0.729365  |        1 | FAIL      |

OVERALL VERDICT: FAIL. No cell clears the pre-registered bar. The real-yield discount-rate channel does not show a usable near-term (21d/63d) SPX return or vol signal in this sample, at the level, momentum, vol-regime, or shock-event framings tested.
