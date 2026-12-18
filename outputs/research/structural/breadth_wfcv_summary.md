# Cross-sectional breadth features vs SPY direction model (2026-10-29)

Joined rows: 2566 (2016-04-06 - 2026-10-29), 5x252-day expanding WFCV (production geometry), logistic (C=0.1) + GBM (300 trees) unchanged.

```
   model     features  n_pooled  pooled_log_loss  pooled_auc  n_folds
logistic         base      1260           0.7657      0.5455        5
logistic base+breadth      1260           0.7646      0.5454        5
     gbm         base      1260           0.6983      0.5491        5
     gbm base+breadth      1260           0.7001      0.5421        5
```

## Verdict

  logistic: log_loss 0.7657 -> 0.7646 (-0.0011), AUC 0.5455 -> 0.5454 (-0.0001)  -> NO MEANINGFUL IMPROVEMENT
  gbm: log_loss 0.6983 -> 0.7001 (+0.0018), AUC 0.5491 -> 0.5421 (-0.0070)  -> NO MEANINGFUL IMPROVEMENT
