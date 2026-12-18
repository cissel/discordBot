# MM bot kill decision: would the validated RL policy have helped? (real-data check)

Requested by James 2026-10-30, after questioning whether the MM bots were actually GPU/speed-constrained (they were not -- see chat) and whether the already-trained, never-deployed RL policy would have changed the kill outcome.

## Part 1: real observed baseline (ground truth, from mm_fills_log_SOXL.csv)

- n_fills: 6766
- n_matched_to_mid: 6765
- real_spread_capture_total: 996.3150000000007
- real_spread_capture_per_fill: 0.1472749445676276
- real_fifo_realized_pnl: -1957.780000000003
- real_fifo_pnl_per_fill: -0.28935560153709766
- n_trading_days: 19

**Real baseline P&L: $-1,957.78 over 6766 fills ($-0.2894/fill), 19 trading days.**

## Part 2: simulation calibration check

Replaying the EXACT baseline rule (quote at touch, zero skew) through mm_env.py's 'historical' mode (real mid/spread path, synthetic fill-probability model) on the same days gives a simulated spread-capture/fill of 0.1924 vs the REAL observed 0.1473 (ratio 1.31). Reasonably close - the simulation's fill model is in the right ballpark.

## Part 3: RL policy vs baseline, same real historical days

- RL policy win rate vs baseline (paired, 380 day-reps): 73.4%
- mean paired reward diff: +7.299 (t=8.55, p=0.0000)
- RL spread_capture/fill: 0.3768 vs baseline 0.1924 (simulated edge: +0.1844/fill)

## Bottom line

Naive extrapolation (real baseline $/fill + simulated RL edge/fill): $-0.1049/fill x 6766 fills = **$-709.86** vs the real $-1,957.78 loss that triggered the kill.

CAVEAT: this is a projection built on a synthetic fill-probability model that was never validated against real tick-level fill/queue data (explicitly flagged in mm_env.py's own docstring). It answers 'does the simulation consistently say the RL policy is better, on the actual days that mattered' (useful for a go/no-go decision on trying it live) -- it does NOT prove the RL policy would have actually turned the real $ loss into a profit.
