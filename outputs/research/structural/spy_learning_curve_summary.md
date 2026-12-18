# SPY sample-size learning curve (2026-10-29)

Pre-registered test: is the direction model's ceiling sample-size-bound (more data would help) or saturated (it would not)?

Always-UP baseline (pooled OOS, per-fold base rate): log_loss=0.6887, auc=0.4619

```
   model window  avg_n_train  pooled_log_loss  pooled_auc  n_folds_used  n_pooled
logistic    2yr          504         0.808030    0.556899             4      1008
logistic    3yr          756         0.766197    0.561575             4      1008
logistic    4yr         1008         0.754194    0.556148             4      1008
logistic    5yr         1260         0.747452    0.560529             4      1008
logistic    6yr         1512         0.740242    0.566497             4      1008
logistic    8yr         1850         0.722440    0.562473             4      1008
logistic    all         1936         0.725172    0.561463             4      1008
     gbm    2yr          504         0.718883    0.524169             4      1008
     gbm    3yr          756         0.708873    0.526364             4      1008
     gbm    4yr         1008         0.701106    0.535107             4      1008
     gbm    5yr         1260         0.693410    0.551591             4      1008
     gbm    6yr         1512         0.699169    0.540729             4      1008
     gbm    8yr         1850         0.690801    0.555237             4      1008
     gbm    all         1936         0.691566    0.554080             4      1008
```

**logistic**: best window = 8yr (log_loss=0.7224), best-at-longest-window=False, Spearman rho(n_train, log_loss)=-0.964 (p=0.000), beats always-UP=False  -> **SATURATED (flat/non-monotonic)**

**gbm**: best window = 8yr (log_loss=0.6908), best-at-longest-window=False, Spearman rho(n_train, log_loss)=-0.929 (p=0.003), beats always-UP=False  -> **SATURATED (flat/non-monotonic)**
