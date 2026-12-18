# MM bot RL paper-trial: pre-registered plan (2026-10-30)

Context: production baseline rule lost -$1,957.78 over 6,766 real SOXL
fills (-$0.29/fill) before being killed Oct 19 2026. A validated RL policy
(ppo_mm_mixed_1000000.zip, 73.4% paired win rate vs. the exact same baseline
on the 19 real historical days that led to the kill) was never deployed.
Simulation-based projection: real baseline $/fill + simulated RL edge/fill
-> ~-$0.10/fill (still a loss, not proven profitable) -- bounded by a
synthetic fill-probability model never validated against real tick data.
This trial exists to close that sim-to-real gap with real fills.

Simpler alternatives already ruled out before this trial:
- Widening spreads alone: tested on real historical days, net reward
  declines past k~1.5x, inventory exposure and its variance both rise
  with width -- not a fix (mm_spread_width_sweep_summary.md).
- Simple inventory-threshold stop: tested on real historical days, trades
  mean return for lower variance, doesn't recover the RL edge
  (mm_inventory_stop_test_summary.md).
- Directional mean-reversion overlay (buy dips/sell rips): tested on real
  SOXL/TQQQ 5-min bars 2020-2026, no signal survives robustness checks
  (economic magnitude smaller than the spread, driven by 2020 COVID vol,
  dead in 2024-2026 holdout) -- soxl_tqqq_intraday_reversal_summary.md.

## Deployment
- Symbol: SOXL only (most fills/history, only symbol with RL validation).
  TQQQ/GME NOT included in this trial.
- `marketMaker.py --symbol SOXL --execute --rl-policy python/rl/models/ppo_mm_mixed_1000000.zip
  --loop-interval-sec 15 --loop-total-sec 55`, fired every minute during
  market hours (matches the pre-kill cadence inferred from mm_cycle_log's
  ~17s median inter-cycle gap). Paper account only (APCA_PAPER_* keys).
- EOD flatten: `marketMaker.py --symbol SOXL --flatten` once at session
  close.
- Existing safety rail unchanged: MAX_DAILY_LOSS_PCT halts new quotes at
  -2% of equity intraday regardless of this trial's own stop rule.

## Pre-registered stop rule (fixed BEFORE the first live cycle, 2026-10-30)
Whichever comes first:
  1. 10 real trading days of RL-driven quoting, OR
  2. cumulative realized loss exceeds -$300, OR
  3. a single trading day's realized loss exceeds -$150 (circuit breaker
     for a bug/regime break, independent of the broker's own -2% halt).

## Pre-registered evaluation (decided BEFORE seeing any trial data)
At the stop point, compute real $/fill from the fills log for the trial
window only and compare to:
  - Old baseline (real, pre-kill): -$0.2894/fill
  - Simulated RL projection: ~-$0.10/fill
  - Breakeven: $0.00/fill
Decision:
  - If trial $/fill is clearly better than the old baseline (materially
    closer to breakeven, not just one lucky day) -> continue monitoring,
    consider widening to TQQQ/GME or increasing size.
  - If trial $/fill is statistically indistinguishable from the old
    baseline, or the stop-loss triggers first -> the RL policy does not
    bridge the sim-to-real gap enough in practice; close MM bots again,
    this time with a real-data answer instead of an untested assumption.
No goalpost-moving after the fact -- these are the only criteria that count.

## Daily monitoring
Automated daily post to #test-env (python/mmRlTrialMonitor.py, cron
~16:05 ET after flatten): trading day number, that day's real $/fill,
cumulative $/fill and $ total since trial start, days/$ remaining against
the stop rule above.
