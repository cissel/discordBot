# Semiconductor sector leadership (SOXX/SPY relative strength) vs SPX forward return/vol

n=2722 trading days, 2016-01-04 to 2026-10-29 (bounded by SOXX Alpaca sip history start 2016-01-04, same pattern as RSP/CPER). SOXX/SPY merged onto the SPX calendar via fetchSoxxSpyLeadership.py (new fetch script). Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). H1 level uses a trailing 252d rolling z-score (not raw ratio quintiles) to avoid a mechanical scale-drift confound from the 2016-2026 secular semis-outperformance uptrend in the ratio. See script docstring for H1-H4.

Result: 1 PASS, 0 PARTIAL, 33 FAIL out of 34 cells (34 had a computable NW t-stat, Bonferroni m=34).

Best cell by |NW t|: H4_new_low_fwd21_rvexcess (family H4_divergence_extreme), n=36, NW t=+3.56, bonf_p=0.0128, sign_agree=True, verdict=PASS.

## Robustness check on mechanically-PASSing cell(s)

ROBUSTNESS CHECK on H4_new_low_fwd21_rvexcess (NW t=+3.56, bonf_p=0.0128): event-year distribution = {2018: 6, 2022: 13, 2024: 6, 2025: 11} (largest single-year cluster 2022, 36% of 36 events spread across 4 distinct years -- not a single-episode artifact), excluding the largest year gives t=+2.33. Early-era (first half of 2016-2026 sample, n=6 events) t=+nan vs late-era (n=30 events) t=+3.10 (no genuine pre-2016 holdout available -- SOXX sip history starts 2016-01-04, same pattern as RSP/CPER, so this is the closest available recency check; treat the early-era read with caution given the small n). VOL-PERSISTENCE CONFOUND CHECK (same diagnostic that killed oil_price_shock_regime, vvix_vol_of_vol_regime, chicago_fed_nfci): residualizing fwd21_rv on trail21_rv (trailing 21d realized vol at signal time) and re-testing the event-day excess gives NW t=+2.69 (vs +3.56 raw). Event-day trail21_rv mean=0.200 vs non-event 0.147 (event days already have visibly higher trailing vol, as expected for a sector-crash extreme) -- but unlike the oil/VVIX/NFCI cases, the effect does NOT collapse to noise after removing the vol-persistence component, suggesting this is not purely restating the already-live GEX/VIX-term vol-regime gate.

| hyp                              | family                |   n |         mean |       nw_t |      mean_H1 |      mean_H2 |        t_H1 |       t_H2 | sign_agree   |       raw_p |    bonf_p | verdict   |
|:---------------------------------|:----------------------|----:|-------------:|-----------:|-------------:|-------------:|------------:|-----------:|:-------------|------------:|----------:|:----------|
| H1_levelz_q1_lowest_fwd21excess  | H1_level              | 520 | -0.00925616  | -1.03261   | -0.0152624   | -0.00749315  |  -0.845258  | -0.736188  | True         | 0.301788    | 1         | FAIL      |
| H1_levelz_q1_lowest_fwd63excess  | H1_level              | 520 | -0.0216327   | -1.24182   | -0.0303608   | -0.0190707   |  -0.688156  | -0.993432  | True         | 0.214304    | 1         | FAIL      |
| H1_levelz_q2_fwd21excess         | H1_level              | 519 |  0.0066224   |  1.7321    |  0.0149996   |  0.0024338   |   5.31219   |  0.459703  | True         | 0.0832564   | 1         | FAIL      |
| H1_levelz_q2_fwd63excess         | H1_level              | 519 |  0.00352798  |  0.260513  | -0.000396762 |  0.00563009  |  -0.0362765 |  0.284484  | False        | 0.794468    | 1         | FAIL      |
| H1_levelz_q3_fwd21excess         | H1_level              | 519 | -0.00147546  | -0.261073  | -0.0010369   | -0.00225409  |  -0.132295  | -0.31232   | True         | 0.794036    | 1         | FAIL      |
| H1_levelz_q3_fwd63excess         | H1_level              | 519 |  0.00492393  |  0.606034  |  0.00605976  |  0.00267931  |   0.544359  |  0.225737  | True         | 0.544492    | 1         | FAIL      |
| H1_levelz_q4_fwd21excess         | H1_level              | 519 |  0.00197965  |  0.386155  |  0.00115942  |  0.003551    |   0.168019  |  0.503767  | True         | 0.699382    | 1         | FAIL      |
| H1_levelz_q4_fwd63excess         | H1_level              | 519 |  0.0119252   |  1.45459   |  0.0175983   |  0.00105696  |   1.55514   |  0.0925531 | True         | 0.145784    | 1         | FAIL      |
| H1_levelz_q5_highest_fwd21excess | H1_level              | 519 |  0.000121366 |  0.0321592 |  0.00287407  | -0.00288663  |   0.509917  | -0.60282   | False        | 0.974345    | 1         | FAIL      |
| H1_levelz_q5_highest_fwd63excess | H1_level              | 519 | -0.00249131  | -0.28226   |  0.00364449  | -0.00919615  |   0.23339   | -0.871995  | False        | 0.777744    | 1         | FAIL      |
| H2_mom21_q1_lowest_fwd21excess   | H2_momentum21         | 541 |  0.00248386  |  0.400575  |  0.0104682   | -0.00176841  |   1.53327   | -0.205556  | False        | 0.688733    | 1         | FAIL      |
| H2_mom21_q1_lowest_fwd63excess   | H2_momentum21         | 541 | -0.00597254  | -0.433973  | -0.00270435  | -0.00779036  |  -0.169099  | -0.390011  | True         | 0.664308    | 1         | FAIL      |
| H2_mom21_q2_fwd21excess          | H2_momentum21         | 540 | -0.00573258  | -1.1446    | -0.00574806  | -0.00571953  |  -0.690531  | -0.955044  | True         | 0.252377    | 1         | FAIL      |
| H2_mom21_q2_fwd63excess          | H2_momentum21         | 540 | -0.00494367  | -0.444463  | -0.00514866  | -0.00476663  |  -0.358141  | -0.285801  | True         | 0.656708    | 1         | FAIL      |
| H2_mom21_q3_fwd21excess          | H2_momentum21         | 540 |  0.00081821  |  0.174225  |  0.00158174  | -0.000801533 |   0.247968  | -0.142251  | False        | 0.861689    | 1         | FAIL      |
| H2_mom21_q3_fwd63excess          | H2_momentum21         | 540 | -0.000531442 | -0.0628176 |  0.00545085  | -0.0134462   |   0.493144  | -1.26847   | False        | 0.949912    | 1         | FAIL      |
| H2_mom21_q4_fwd21excess          | H2_momentum21         | 540 |  0.0044098   |  1.34362   |  0.00655754  |  0.00118819  |   1.54804   |  0.235414  | True         | 0.179073    | 1         | FAIL      |
| H2_mom21_q4_fwd63excess          | H2_momentum21         | 540 |  0.00738926  |  1.13946   |  0.0144215   | -0.00335812  |   2.08756   | -0.324456  | False        | 0.254513    | 1         | FAIL      |
| H2_mom21_q5_highest_fwd21excess  | H2_momentum21         | 540 | -0.00151099  | -0.358053  | -0.00150724  | -0.00151345  |  -0.240241  | -0.268147  | True         | 0.720304    | 1         | FAIL      |
| H2_mom21_q5_highest_fwd63excess  | H2_momentum21         | 540 |  0.00214888  |  0.284229  |  0.00761014  | -0.00158502  |   0.693189  | -0.138566  | False        | 0.776235    | 1         | FAIL      |
| H3_mom63_q1_lowest_fwd21excess   | H3_momentum63         | 532 | -0.00801319  | -1.15003   | -0.0161274   | -0.00503034  |  -1.69635   | -0.576746  | True         | 0.25013     | 1         | FAIL      |
| H3_mom63_q1_lowest_fwd63excess   | H3_momentum63         | 532 | -0.0213661   | -1.20441   | -0.0305977   | -0.0176683   |  -1.1426    | -0.778699  | True         | 0.228431    | 1         | FAIL      |
| H3_mom63_q2_fwd21excess          | H3_momentum63         | 532 |  0.000445934 |  0.0895459 |  0.005627    | -0.00454395  |   0.835261  | -0.644378  | False        | 0.928648    | 1         | FAIL      |
| H3_mom63_q2_fwd63excess          | H3_momentum63         | 532 |  0.00217178  |  0.22051   |  0.00657644  | -0.0021994   |   0.658125  | -0.13377   | False        | 0.825474    | 1         | FAIL      |
| H3_mom63_q3_fwd21excess          | H3_momentum63         | 531 |  0.00171789  |  0.237771  |  0.000185788 |  0.0048082   |   0.0175294 |  1.22015   | True         | 0.812059    | 1         | FAIL      |
| H3_mom63_q3_fwd63excess          | H3_momentum63         | 531 |  0.00930601  |  0.942819  |  0.0137577   |  0.000223507 |   1.01074   |  0.0191721 | True         | 0.345773    | 1         | FAIL      |
| H3_mom63_q4_fwd21excess          | H3_momentum63         | 532 |  0.00423289  |  1.4547    |  0.00762877  | -0.00213668  |   2.52562   | -0.386007  | False        | 0.145753    | 1         | FAIL      |
| H3_mom63_q4_fwd63excess          | H3_momentum63         | 532 | -0.000177906 | -0.0198368 |  0.00354285  | -0.00715683  |   0.270009  | -0.583676  | False        | 0.984174    | 1         | FAIL      |
| H3_mom63_q5_highest_fwd21excess  | H3_momentum63         | 532 | -0.000228185 | -0.0542003 | -0.000954038 |  0.000181708 |  -0.157089  |  0.0323174 | False        | 0.956776    | 1         | FAIL      |
| H3_mom63_q5_highest_fwd63excess  | H3_momentum63         | 532 |  0.00570665  |  0.880364  |  0.0122659   |  0.0020026   |   1.16343   |  0.205776  | True         | 0.378662    | 1         | FAIL      |
| H4_new_low_fwd21excess           | H4_divergence_extreme |  36 |  0.000606029 |  0.06041   | -0.0357626   |  0.00787976  | nan         |  0.976549  | False        | 0.951829    | 1         | FAIL      |
| H4_new_low_fwd21_rvexcess        | H4_divergence_extreme |  36 |  0.110402    |  3.55679   |  0.0719018   |  0.118102    | nan         |  3.2215    | True         | 0.000375413 | 0.0127641 | PASS      |
| H4_new_high_fwd21excess          | H4_divergence_extreme | 179 |  0.00833673  |  1.96947   |  0.0125806   |  0.0029648   |   2.4147    |  0.483485  | True         | 0.0488992   | 1         | FAIL      |
| H4_new_high_fwd21_rvexcess       | H4_divergence_extreme | 179 | -0.0248732   | -1.86167   | -0.0246421   | -0.0251657   |  -1.06105   | -4.72548   | True         | 0.0626502   | 1         | FAIL      |

OVERALL VERDICT: PASS. At least one cell clears the full bar after robustness checks. Flag for backtest_strategy stage before any further action.
