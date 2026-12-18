# SPY IV-surface skew/term-structure vs har_struct scalars (2026-10-29)

Sub-sample rows: 584 (2024-02-01 .. 2026-09-08), walk-forward fold-years [2025, 2026] (only 2 OOS years available -- surface data starts Feb 2024, much thinner than the main study's 2018-2026).

Pooled metrics (log RV_fwd):

```
                      n    rmse     mae  oos_r2    bias  mz_slope
model                                                            
baseline            367  0.3612  0.2746  0.2787  0.0224    0.6940
vix_only            367  0.4929  0.4300 -0.3430  0.3306    0.9985
lookup_wf           367  0.4250  0.3094  0.0015  0.1091    0.5262
har_struct          367  0.4933  0.3368 -0.3450 -0.0137   -0.3171
har_struct_surface  367  0.5250  0.3742 -0.5237  0.0467   -0.4963
ridge_surface       367  0.4036  0.2648  0.0993 -0.0610    0.9250
ridge_surface_only  367  0.4059  0.2661  0.0892 -0.0608    0.7898
```

Economic sign test:

```
                    eligible_frac  n_elig  mean_pnl_volpts  hit_rate  monthly_sharpe  worst_month_volpts
model                                                                                                   
baseline                    0.256    94.0            4.102     0.968           1.694              -0.642
vix_only                      NaN     NaN              NaN       NaN             NaN                 NaN
lookup_wf                   0.548   201.0           -0.472     0.846          -0.273             -44.241
har_struct                  0.444   163.0           -0.688     0.847          -0.321             -44.241
har_struct_surface          0.401   147.0           -1.569     0.803          -0.451             -44.241
ridge_surface               0.866   318.0            1.551     0.890          -0.052             -44.241
ridge_surface_only          0.850   312.0            1.497     0.888          -0.045             -44.241
```

Per-year RMSE:

```
model  har_struct  har_struct_surface  ridge_surface  ridge_surface_only
year                                                                    
2025       0.5907              0.6315         0.4844              0.4868
2026       0.2683              0.2755         0.2159              0.2182
```

Best surface model: ridge_surface. RMSE 0.4036 vs har_struct 0.4933 (-18.2%), wins 2/2 years. Econ Sharpe -0.052 vs -0.321.

Condition 1 (RMSE): True. Condition 2 (econ): True. n=584 enough_data=True.

## VERDICT: PASS vs har_struct ONLY -- still loses to production baseline
