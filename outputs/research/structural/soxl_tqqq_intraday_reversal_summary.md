# SOXL/TQQQ intraday short-horizon reversal premise test

James asked (2026-10-30) whether the MM bot should accumulate on downswings and distribute on upswings to negate adverse directional drift - testing the underlying empirical premise (real short-horizon reversal in these symbols) directly on real data before touching the RL training environment, since the synthetic simulator has zero real autocorrelation by construction and already produced one spurious version of this exact idea during training (see mm_env.py docstring).

Data: 5-min sip bars, regular session only, same-day windows only (no overnight gaps). Bonferroni m=10.

| symbol   |   L |   H |      n |        beta |     t_cov |    mean_fwd |     beta_h1 |      beta_h2 | sign_agree   |      raw_p |    bonf_p | verdict         |
|:---------|----:|----:|-------:|------------:|----------:|------------:|------------:|-------------:|:-------------|-----------:|----------:|:----------------|
| SOXL     |   1 |   1 | 130318 | -0.0116863  | -1.96975  | 1.11429e-05 | -0.0164269  | -0.00656808  | True         | 0.0488667  | 0.488667  | FAIL            |
| SOXL     |   3 |   3 | 123454 |  0.00425582 |  0.513758 | 3.01163e-05 |  0.00778151 |  0.000569117 | True         | 0.607421   | 1         | FAIL            |
| SOXL     |   6 |   6 | 113158 |  0.00540997 |  0.490007 | 2.90487e-05 |  0.00827775 |  0.00237314  | True         | 0.624129   | 1         | FAIL            |
| SOXL     |   1 |   3 | 126886 | -0.0210985  | -2.09478  | 3.06859e-05 | -0.0293112  | -0.0123197   | True         | 0.0361904  | 0.361904  | PARTIAL         |
| SOXL     |   3 |   6 | 118306 |  0.00300433 |  0.231064 | 4.74241e-05 |  0.0181207  | -0.0128057   | False        | 0.817265   | 1         | FAIL            |
| TQQQ     |   1 |   1 | 130392 | -0.0132916  | -1.74634  | 1.22528e-05 | -0.0160995  | -0.00741479  | True         | 0.0807523  | 0.807523  | FAIL            |
| TQQQ     |   3 |   3 | 123528 | -0.00714477 | -0.780882 | 2.96201e-05 | -0.00910584 | -0.0032807   | True         | 0.434872   | 1         | FAIL            |
| TQQQ     |   6 |   6 | 113232 | -0.00320646 | -0.276821 | 4.04745e-05 | -0.00872282 |  0.00745259  | False        | 0.781918   | 1         | FAIL            |
| TQQQ     |   1 |   3 | 126960 | -0.0350593  | -2.87926  | 3.63662e-05 | -0.0430422  | -0.0185793   | True         | 0.00398605 | 0.0398605 | PASS (reversal) |
| TQQQ     |   3 |   6 | 118380 | -0.00972068 | -0.709247 | 5.60378e-05 | -0.00824448 | -0.0126639   | True         | 0.478171   | 1         | FAIL            |

## Verdict: REVERSAL CONFIRMED (mechanically) -- DOES NOT SURVIVE ROBUSTNESS, DO NOT ACT ON IT

At least one cell confirms genuine reversal - worth building a simple rule and testing via the real-day backtest harness before considering RL retraining.

**UPDATE (same-day follow-up, 2026-10-30): robustness checks kill this.**
The only cell to mechanically clear the bar (TQQQ, L=1, H=3, bonf_p=0.040)
fails on both economic materiality and temporal robustness:
- Economic magnitude: on an average-sized 5-min move (25.6bps), the implied
  reversal edge is only **0.90bps** - smaller than the ~1.5bps half-spread
  this exact bot was already quoting at. Even taken at face value, the
  effect is too small to clear transaction costs, let alone add profit on
  top of existing quoting.
- Robustness to excluding 2020 (COVID-crash extreme volatility): beta drops
  from -0.035 to -0.018, t-stat drops from -2.88 to -1.41 (no longer
  significant even before Bonferroni correction). The "significant" result
  was substantially an artifact of 2020's extreme volatility, not a
  persistent structural effect.
- 2024-2026-only holdout (the period that actually matters for a live
  decision now): beta=-0.021, t=-0.79 - indistinguishable from noise.

**Final verdict: NO SIGNAL that survives scrutiny.** James's intuition
(accumulate on downswings / distribute on upswings) does not have real
empirical legs for SOXL/TQQQ at 5-30 minute intraday horizons. Do not build
a reversal-based rule or retrain the RL policy with a momentum/reversal
feature. The RL policy's validated edge comes from inventory-LEVEL skew
management (robust, already tested), not from directional price action
(tested here, does not hold up) - these are genuinely different mechanisms,
and only the first one has real legs.
