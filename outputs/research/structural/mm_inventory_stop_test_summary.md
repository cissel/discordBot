# Simple inventory-triggered stop vs. baseline (real-data test)

Step 2 of James's MM-bot next-steps plan (2026-10-30): test a simple, interpretable inventory stop (quote aggressively on the unwind side once |inventory| crosses a threshold) inspired by the RL policy's learned skew-vs-inventory behavior, before deciding whether to redeploy the full RL policy live. Same 19 real SOXL historical days, 30 repeats/day as the earlier RL-vs-baseline and spread-width checks.

|   threshold_frac |   n_episodes |   mean_total_reward |   std_total_reward |   mean_spread_capture |   mean_inventory_mark_pnl |   mean_n_fills |   mean_n_stop_triggers |   mean_abs_inventory |   mean_frac_nonzero_inv |   mean_max_abs_inventory |   frac_episodes_profitable |
|-----------------:|-------------:|--------------------:|-------------------:|----------------------:|--------------------------:|---------------:|-----------------------:|---------------------:|------------------------:|-------------------------:|---------------------------:|
|              1   |          570 |             50.9719 |            74.7944 |               50.8774 |                  1.38965  |        265.668 |                1.35614 |             8.41729  |               0.613179  |                 19.2281  |                   0.985965 |
|              0.9 |          570 |             50.9719 |            74.7944 |               50.8774 |                  1.38965  |        265.668 |                1.35614 |             8.41729  |               0.613179  |                 19.2281  |                   0.985965 |
|              0.7 |          570 |             50.9719 |            74.7944 |               50.8774 |                  1.38965  |        265.668 |                1.35614 |             8.41729  |               0.613179  |                 19.2281  |                   0.985965 |
|              0.5 |          570 |             50.6939 |            73.938  |               50.6367 |                  0.843509 |        264.565 |                2.73684 |             5.79011  |               0.559881  |                 15.9825  |                   0.996491 |
|              0.3 |          570 |             48.9659 |            71.4663 |               48.9978 |                 -0.165263 |        259.36  |                8.74386 |             0.657967 |               0.0656582 |                  9.94737 |                   1        |

## Comparison

Best threshold: 1.0 (fraction of inventory_cap=30.0). Paired vs. no-stop control: win rate 0.0%, mean diff +0.000 (t=nan, p=nan), over 570 day-reps.

Reference points from earlier checks (same days/repeats structure):
- k=1.0 baseline (established earlier): mean reward 51.46, 98.6% profitable, mean |inventory| 8.31
- Full RL policy on same days: mean reward 58.66, 73.4% paired win rate vs baseline
