# WTI crude oil (FRED DCOILWTICO) momentum/shock regime vs SPX forward return/vol

n=3893 trading days, 2011-05-02 to 2026-10-22 (bounded by spy_gex_daily.csv SPX series start ~2011-05; DCOILWTICO itself available back to 1986). FRED DCOILWTICO merged onto the SPX calendar via fetchOilPrice.py (new fetch script). Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). Pre-registered skeptical prior re: literature's documented instability of the oil-equity relationship out of sample. See script docstring for H1-H3.

Result: 0 PASS, 2 PARTIAL, 19 FAIL out of 21 cells (21 had a computable NW t-stat, Bonferroni m=21).

Best cell by |NW t|: H2_rv21_q1_lowest_fwd21_rvexcess (family H2_volregime), n=770, NW t=-4.55, bonf_p=0.000113, sign_agree=True, verdict=FAIL (downgraded, confound+unstable).

## Robustness check on mechanically-PASSing cell(s)

ROBUSTNESS CHECK on H2_rv21_q1_lowest_fwd21_rvexcess (NW t=-4.55, bonf_p=0.000113): corr(wti_rv21, SPX own trailing-21d vol)=0.64 (high) -- residualizing wti_rv21 on SPX's own trailing vol drops corr with fwd21_rv from 0.27 to -0.06 (near zero). Excluding the biggest single-year cluster (2013, 213/770 events) shrinks t to -3.30. Pre-2016 holdout t=-6.42 vs post-2016 t=-1.39 -- effect collapses post-2016. Same confound pattern as the already-closed vvix_vol_of_vol_regime and chicago_fed_nfci findings: this is market-wide vol persistence (already captured live via the GEX/VIX-term gate), not an oil-specific signal, and is unstable across time. DOWNGRADED to FAIL/not credible.

| hyp                               | family       |   n |         mean |        nw_t |      mean_H1 |      mean_H2 |        t_H1 |        t_H2 | sign_agree   |       raw_p |      bonf_p | verdict                              |
|:----------------------------------|:-------------|----:|-------------:|------------:|-------------:|-------------:|------------:|------------:|:-------------|------------:|------------:|:-------------------------------------|
| H1_mom21_q1_lowest_fwd21excess    | H1_momentum  | 774 | -0.00170819  | -0.234002   | -0.00569977  |  0.00258303  | -0.813161   |  0.199567   | False        | 0.814983    | 1           | FAIL                                 |
| H1_mom21_q1_lowest_fwd63excess    | H1_momentum  | 774 |  0.00746975  |  0.652181   |  0.00175626  |  0.0136286   |  0.188175   |  0.637115   | True         | 0.514284    | 1           | FAIL                                 |
| H1_mom21_q2_fwd21excess           | H1_momentum  | 774 | -0.00162078  | -0.42201    | -0.00314617  | -1.44686e-05 | -0.682327   | -0.00233738 | True         | 0.673018    | 1           | FAIL                                 |
| H1_mom21_q2_fwd63excess           | H1_momentum  | 774 | -0.000723545 | -0.101789   | -0.00938837  |  0.00847414  | -1.01933    |  0.848106   | False        | 0.918924    | 1           | FAIL                                 |
| H1_mom21_q3_fwd21excess           | H1_momentum  | 774 |  0.00535538  |  2.15817    |  0.00433286  |  0.00658124  |  1.30536    |  1.76747    | True         | 0.0309147   | 0.649208    | PARTIAL                              |
| H1_mom21_q3_fwd63excess           | H1_momentum  | 774 |  0.000582163 |  0.120216   | -0.00244112  |  0.00429096  | -0.325283   |  0.840095   | False        | 0.904312    | 1           | FAIL                                 |
| H1_mom21_q4_fwd21excess           | H1_momentum  | 774 | -0.000853196 | -0.348759   | -0.0012252   | -0.000467482 | -0.351307   | -0.13279    | True         | 0.72727     | 1           | FAIL                                 |
| H1_mom21_q4_fwd63excess           | H1_momentum  | 774 | -0.00561937  | -0.975521   | -0.00727093  | -0.00387013  | -0.853071   | -0.480949   | True         | 0.329302    | 1           | FAIL                                 |
| H1_mom21_q5_highest_fwd21excess   | H1_momentum  | 774 |  6.94407e-05 |  0.0187895  | -0.00176436  |  0.00130121  | -0.466708   |  0.231625   | False        | 0.985009    | 1           | FAIL                                 |
| H1_mom21_q5_highest_fwd63excess   | H1_momentum  | 774 |  0.00203212  |  0.213607   | -0.00084391  |  0.00406034  | -0.156181   |  0.257183   | False        | 0.830854    | 1           | FAIL                                 |
| H2_rv21_q1_lowest_fwd21_rvexcess  | H2_volregime | 770 | -0.0276722   | -4.54955    | -0.0341353   | -0.00874458  | -5.44723    | -0.650816   | True         | 5.37597e-06 | 0.000112895 | FAIL (downgraded, confound+unstable) |
| H2_rv21_q2_fwd21_rvexcess         | H2_volregime | 770 | -0.00338959  | -0.288402   | -0.0159667   |  0.00842723  | -1.06691    |  0.481945   | False        | 0.773039    | 1           | FAIL                                 |
| H2_rv21_q3_fwd21_rvexcess         | H2_volregime | 770 | -0.00357269  | -0.326398   | -0.0131686   |  0.00648261  | -0.825089   |  0.444877   | False        | 0.744123    | 1           | FAIL                                 |
| H2_rv21_q4_fwd21_rvexcess         | H2_volregime | 770 |  0.00223679  |  0.232814   | -7.85495e-05 |  0.0035377   | -0.00466223 |  0.301992   | False        | 0.815906    | 1           | FAIL                                 |
| H2_rv21_q5_highest_fwd21_rvexcess | H2_volregime | 770 |  0.029692    |  2.16305    |  0.00237698  |  0.0478037   |  0.173037   |  2.39588    | True         | 0.0305372   | 0.641282    | PARTIAL                              |
| H3_upshock_fwd21excess            | H3_shock     | 397 |  0.00556819  |  1.25891    |  0.00583564  |  0.00537198  |  1.60215    |  0.74695    | True         | 0.208063    | 1           | FAIL                                 |
| H3_upshock_fwd63excess            | H3_shock     | 397 |  0.00957577  |  1.0778     | -0.000762811 |  0.0175798   | -0.135937   |  1.30382    | False        | 0.281122    | 1           | FAIL                                 |
| H3_upshock_fwd21_rvexcess         | H3_shock     | 397 | -3.96549e-05 | -0.00323049 | -0.0301818   |  0.0220734   | -4.22207    |  1.25098    | False        | 0.997422    | 1           | FAIL                                 |
| H3_downshock_fwd21excess          | H3_shock     | 412 |  0.00429662  |  0.747639   | -0.00711789  |  0.014356    | -1.14279    |  1.77584    | False        | 0.454678    | 1           | FAIL                                 |
| H3_downshock_fwd63excess          | H3_shock     | 412 |  0.00973189  |  0.903656   | -0.00272269  |  0.020912    | -0.437216   |  1.24589    | False        | 0.366178    | 1           | FAIL                                 |
| H3_downshock_fwd21_rvexcess       | H3_shock     | 412 |  0.0417841   |  1.65341    |  0.00832748  |  0.0712687   |  0.629487   |  1.61968    | True         | 0.0982477   | 1           | FAIL                                 |

OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - treat as noise. Not moved to backtest_strategy stage.
