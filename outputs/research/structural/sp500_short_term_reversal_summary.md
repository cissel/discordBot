# S&P 500 short-term cross-sectional reversal (Jegadeesh/Lehmann) - new mechanism class

First cross-sectional, market-neutral equity strategy tested in this research program
(every prior test was SPX-level macro/vol/calendar timing). Long bottom-decile trailing-return
losers, short top-decile winners, equal weight, non-overlapping k-day rebalance, both raw and
sector-neutral (demean trailing return by sector before ranking) variants, k in {1,5,21}.

Bonferroni m=6, alpha=0.05 -> |t| critical = 2.638. PASS requires |NW t|>=2.0 AND
clears Bonferroni AND both chronological halves agree in sign.

CAVEAT (pre-registered): sp500_panel_bars.csv is CURRENT constituents only, no point-in-time
membership / no delisted names. Real survivorship bias risk - literature suggests this typically
modestly INFLATES measured reversal profit (excludes losers that delisted and never reversed),
it does not manufacture a large-cap effect from nothing, but treat any PASS as directionally
suggestive pending a point-in-time dataset, not a final clean verdict.

## Results

| cell                |   horizon_days | sector_neutral   |   n_rebalances |   mean_ls_ret_bps |   nw_t |   nw_lag |   h1_mean_bps |   h2_mean_bps | same_sign_both_halves   | date_start   | date_end   | verdict   |   bonferroni_t_crit |
|:--------------------|---------------:|:-----------------|---------------:|------------------:|-------:|---------:|--------------:|--------------:|:------------------------|:-------------|:-----------|:----------|--------------------:|
| fwd1_raw            |              1 | False            |           2716 |              2.94 |  1.142 |        5 |          3.13 |          2.75 | True                    | 2016-01-11   | 2026-10-28 | FAIL      |               2.638 |
| fwd1_sectorneutral  |              1 | True             |           2716 |              2.82 |  1.399 |        5 |          2.94 |          2.7  | True                    | 2016-01-11   | 2026-10-28 | FAIL      |               2.638 |
| fwd5_raw            |              5 | False            |            543 |             14.95 |  1.161 |        5 |         13.84 |         16.05 | True                    | 2016-01-11   | 2026-10-21 | FAIL      |               2.638 |
| fwd5_sectorneutral  |              5 | True             |            543 |             17.06 |  1.571 |        5 |         20.63 |         13.5  | True                    | 2016-01-11   | 2026-10-21 | FAIL      |               2.638 |
| fwd21_raw           |             21 | False            |            128 |             65.41 |  1.795 |       20 |        122.13 |          8.7  | True                    | 2016-02-03   | 2026-09-14 | FAIL      |               2.638 |
| fwd21_sectorneutral |             21 | True             |            128 |             63.4  |  1.972 |       20 |        114.83 |         11.97 | True                    | 2016-02-03   | 2026-09-14 | FAIL      |               2.638 |

## Verdict: 0 PASS, 0 PARTIAL, 6 FAIL/NO_DATA out of 6 cells

No cell survives the full discipline. Closing this candidate - short-term reversal, at least
in this simple decile-sort form on current S&P 500 constituents, is not a usable live-tradeable
edge for this program.