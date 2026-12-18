# Trade Policy Uncertainty (TPU) index vs SPX forward returns/vol

n=2967 trading days, 2015-01-15 to 2026-11-02 (bounded by TPU daily history start 2015-01-01, shorter than this repo's usual 2011+ sample). Caldara-Iacoviello-Molligo-Prestipino-Raffo daily TPU index (matteoiacoviello.com/tpu.htm), 21d-smoothed, merged onto the SPX calendar. Horizon-matched NW lags applied (20 for fwd21, 62 for fwd63). See script docstring for pre-registered H1-H4.

Result: 0 PASS, 0 PARTIAL, 21 FAIL out of 21 cells (21 had a computable NW t-stat, Bonferroni m=21).

Best cell by |NW t|: H1_tpuLevel_q3_fwd63excess (family H1_level), n=593, NW t=+1.20, bonf_p=1, sign_agree=False, verdict=FAIL.

| hyp                                | family    |   n |         mean |      nw_t |      mean_H1 |      mean_H2 |       t_H1 |      t_H2 | sign_agree   |    raw_p |   bonf_p | verdict   |
|:-----------------------------------|:----------|----:|-------------:|----------:|-------------:|-------------:|-----------:|----------:|:-------------|---------:|---------:|:----------|
| H1_tpuLevel_q1_lowest_fwd21excess  | H1_level  | 594 | -0.00340307  | -0.569571 | -0.00448571  | -0.00200275  | -0.568538  | -0.220823 | True         | 0.568969 |        1 | FAIL      |
| H1_tpuLevel_q1_lowest_fwd63excess  | H1_level  | 594 | -0.00149192  | -0.125014 | -0.00524034  |  0.00335641  | -0.439901  |  0.156803 | False        | 0.900513 |        1 | FAIL      |
| H1_tpuLevel_q2_fwd21excess         | H1_level  | 593 |  0.00357769  |  0.823518 |  0.00510901  |  0.00197772  |  0.994431  |  0.28083  | True         | 0.410214 |        1 | FAIL      |
| H1_tpuLevel_q2_fwd63excess         | H1_level  | 593 | -0.00671445  | -0.501484 | -0.00212926  | -0.0115052   | -0.132676  | -0.561416 | True         | 0.61603  |        1 | FAIL      |
| H1_tpuLevel_q3_fwd21excess         | H1_level  | 593 |  0.00277528  |  0.482934 |  0.0096161   | -0.00338584  |  1.19224   | -0.434443 | False        | 0.629142 |        1 | FAIL      |
| H1_tpuLevel_q3_fwd63excess         | H1_level  | 593 |  0.0147669   |  1.20058  |  0.0335388   | -0.00213993  |  1.93806   | -0.171415 | False        | 0.229916 |        1 | FAIL      |
| H1_tpuLevel_q4_fwd21excess         | H1_level  | 593 | -0.00449255  | -0.589777 | -0.0116496   |  0.0114164   | -1.08476   |  3.60632  | False        | 0.55534  |        1 | FAIL      |
| H1_tpuLevel_q4_fwd63excess         | H1_level  | 593 | -0.00824473  | -0.545857 | -0.0193833   |  0.0165144   | -0.917842  |  1.48931  | False        | 0.585164 |        1 | FAIL      |
| H1_tpuLevel_q5_highest_fwd21excess | H1_level  | 594 |  0.00154578  |  0.279081 |  0.00812043  | -0.000775562 |  2.31034   | -0.105978 | False        | 0.780183 |        1 | FAIL      |
| H1_tpuLevel_q5_highest_fwd63excess | H1_level  | 594 |  0.00181205  |  0.125679 | -0.0109804   |  0.00680658  | -0.781008  |  0.358524 | False        | 0.899986 |        1 | FAIL      |
| H2_tpuChg_q1_lowest_fwd21excess    | H2_change | 590 | -0.00400026  | -0.617332 | -0.0148157   |  0.00666948  | -1.40507   |  1.05333  | False        | 0.537016 |        1 | FAIL      |
| H2_tpuChg_q1_lowest_fwd63excess    | H2_change | 590 |  0.0046512   |  0.403949 | -0.00641227  |  0.0162283   | -0.350141  |  1.87366  | False        | 0.686251 |        1 | FAIL      |
| H2_tpuChg_q2_fwd21excess           | H2_change | 589 |  0.0004294   |  0.10039  |  0.00423159  | -0.0038825   |  0.940224  | -0.527691 | False        | 0.920034 |        1 | FAIL      |
| H2_tpuChg_q2_fwd63excess           | H2_change | 589 | -0.0019132   | -0.20683  |  0.00577726  | -0.0106983   |  0.835102  | -0.640882 | False        | 0.836143 |        1 | FAIL      |
| H2_tpuChg_q3_fwd21excess           | H2_change | 589 |  0.00159914  |  0.42366  |  0.00451812  | -0.00127071  |  1.03944   | -0.21019  | False        | 0.671814 |        1 | FAIL      |
| H2_tpuChg_q3_fwd63excess           | H2_change | 589 | -0.00444353  | -0.398018 |  0.00175131  | -0.0105962   |  0.158763  | -0.576197 | False        | 0.690617 |        1 | FAIL      |
| H2_tpuChg_q4_fwd21excess           | H2_change | 589 |  0.000824196 |  0.231708 | -0.00242613  |  0.00415271  | -0.472545  |  0.905527 | False        | 0.816765 |        1 | FAIL      |
| H2_tpuChg_q4_fwd63excess           | H2_change | 589 | -0.000711747 | -0.071778 |  0.000828828 | -0.0023003   |  0.0606606 | -0.17967  | False        | 0.942779 |        1 | FAIL      |
| H2_tpuChg_q5_highest_fwd21excess   | H2_change | 589 |  0.00067406  |  0.14224  |  0.0051832   | -0.00303935  |  1.14138   | -0.397796 | False        | 0.886891 |        1 | FAIL      |
| H2_tpuChg_q5_highest_fwd63excess   | H2_change | 589 |  0.00261033  |  0.26131  | -0.0123421   |  0.0156508   | -1.11205   |  1.09642  | False        | 0.793854 |        1 | FAIL      |
| H4_highestTPU_fwd21rv_excess       | H4_vol    | 594 | -0.0104367   | -0.792343 | -0.0447335   |  0.00167268  | -3.82626   |  0.10114  | False        | 0.42816  |        1 | FAIL      |

OVERALL VERDICT: FAIL. No cell clears the pre-registered bar. TPU level, change, extreme spikes, and the vol-regime split do not show a stable forward-return or forward-vol signature in SPX over this sample, consistent with the already-closed general EPU index.
