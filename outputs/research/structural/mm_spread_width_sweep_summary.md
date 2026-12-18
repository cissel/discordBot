# Does widening MM spreads help profitability, or just change inventory risk? (real-data sweep)

James's question (2026-10-30): would widening spreads increase probability of profitability, or does it just increase probability of holding inventory through adverse directional moves instead? Tested with a fixed half-spread multiplier k (half_spread_bps = k x market_half_spread_bps, zero skew, otherwise identical to the real production baseline rule) on the SAME 19 real SOXL historical trading days (mm_env.py 'historical' mode) that led to the Oct 19 2026 kill, 30 repeats per day (fill randomness only -- price/spread path is real and fixed).

|    k |   n_episodes |   mean_total_reward |   std_total_reward |   mean_spread_capture |   mean_inventory_mark_pnl |   std_inventory_mark_pnl |   mean_n_fills |   mean_abs_inventory |   mean_frac_nonzero_inv |   mean_max_abs_inventory |   frac_episodes_profitable |   spread_capture_per_fill |   reward_sharpe |
|-----:|-------------:|--------------------:|-------------------:|----------------------:|--------------------------:|-------------------------:|---------------:|---------------------:|------------------------:|-------------------------:|---------------------------:|--------------------------:|----------------:|
| 1    |          570 |             51.4643 |            75.0559 |               51.1336 |                   2.945   |                  62.3363 |       265.811  |              8.30725 |                0.602488 |                  19.5088 |                   0.985965 |                  0.192369 |        0.685679 |
| 1.25 |          570 |             52.6825 |            75.755  |               51.9499 |                   5.81386 |                  84.0228 |       226.418  |             12.1551  |                0.782806 |                  28.2632 |                   0.977193 |                  0.229443 |        0.695433 |
| 1.5  |          570 |             51.3345 |            73.3684 |               51.2481 |                   1.57518 |                  83.304  |       194.711  |             13.1564  |                0.805576 |                  29.5088 |                   0.982456 |                  0.263202 |        0.699681 |
| 2    |          570 |             48.5071 |            67.5369 |               48.0321 |                   4.20868 |                  91.1017 |       148.067  |             13.6608  |                0.802742 |                  29.6491 |                   0.97193  |                  0.324395 |        0.71823  |
| 3    |          570 |             38.6325 |            54.4136 |               39.375  |                  -3.87649 |                  97.6023 |        92.9474 |             14.0296  |                0.791921 |                  29.6667 |                   0.933333 |                  0.423627 |        0.709978 |
| 4    |          570 |             30.5271 |            43.1751 |               31.1409 |                  -2.98781 |                  88.1777 |        62.2298 |             14.0516  |                0.77984  |                  29.2105 |                   0.9      |                  0.500417 |        0.707052 |

## Answer

At k=1.0 (current baseline): mean total reward 51.464, 98.6% of episodes profitable, mean |inventory| 8.31 shares, 60.2% of the day holding a nonzero position.

At k=4.0 (widest tested): mean total reward 30.527, 90.0% profitable, mean |inventory| 14.05 shares, 78.0% time-at-risk.

Best mean total reward: k=1.25 (52.683).

