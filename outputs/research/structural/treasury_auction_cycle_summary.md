# Treasury coupon-auction cycle effect on SPX (n=3891 trading days, 2011-05-03 to 2026-10-21)

Data: 571 Treasury auction events 2011-01-11 to 2026-10-08 (TreasuryDirect TA_WS API, 3Y/10Y/30Y incl. reopenings), 559 matched to an SPX trading day. Event date = competitiveAuctionCloseDate (bids close / results announced ~1pm ET).

Windows: AuctionDay_3Y / AuctionDay_10Y / AuctionDay_30Y (single-tenor auction days), AuctionDay_Any (union), PreAuctionDay_Any / PostAuctionDay_Any (trading day immediately before/after any auction day, excluding auction days themselves).

Pre-registered: 6 windows x 2 metrics (same-day return excess, same-day realized-vol/squared-return excess) = 12 cells. Pass rule: |NW t| >= 2.0 full sample AND Bonferroni-survives (m=12) AND sign agrees both chronological halves.

Result: 0 PASS, 0 PARTIAL, 12 FAIL out of 12 cells.

| hyp                           | window             | metric     |   n |         mean |       nw_t |      mean_H1 |      mean_H2 |       t_H1 |       t_H2 | sign_agree   |   bonf_p | verdict   |
|:------------------------------|:-------------------|:-----------|----:|-------------:|-----------:|-------------:|-------------:|-----------:|-----------:|:-------------|---------:|:----------|
| AuctionDay_3Y_ret_excess      | AuctionDay_3Y      | ret_excess | 186 |  0.000693752 |  0.840029  |  0.0004104   |  0.000977103 |  0.440648  |  0.7152    | True         |        1 | FAIL      |
| AuctionDay_3Y_vol_excess      | AuctionDay_3Y      | vol_excess | 186 |  2.15882e-06 |  0.0552089 | -2.37055e-05 |  2.80231e-05 | -0.940988  |  0.381803  | False        |        1 | FAIL      |
| AuctionDay_10Y_ret_excess     | AuctionDay_10Y     | ret_excess | 187 |  0.000110348 |  0.130677  | -0.00127581  |  0.00148176  | -1.35204   |  1.13313   | False        |        1 | FAIL      |
| AuctionDay_10Y_vol_excess     | AuctionDay_10Y     | vol_excess | 187 |  3.5796e-05  |  0.71379   | -1.46914e-05 |  8.57463e-05 | -0.471475  |  0.922092  | False        |        1 | FAIL      |
| AuctionDay_30Y_ret_excess     | AuctionDay_30Y     | ret_excess | 186 | -0.000389344 | -0.371222  |  0.000796435 | -0.00157512  |  0.746468  | -0.893455  | False        |        1 | FAIL      |
| AuctionDay_30Y_vol_excess     | AuctionDay_30Y     | vol_excess | 186 |  8.65412e-05 |  1.26228   | -8.72337e-06 |  0.000181806 | -0.338637  |  1.39885   | False        |        1 | FAIL      |
| AuctionDay_Any_ret_excess     | AuctionDay_Any     | ret_excess | 542 |  0.000110017 |  0.258198  |  4.60581e-05 |  0.000173505 |  0.0935886 |  0.249947  | True         |        1 | FAIL      |
| AuctionDay_Any_vol_excess     | AuctionDay_Any     | vol_excess | 542 |  4.32367e-05 |  1.09233   | -1.71852e-05 |  0.000103214 | -0.746095  |  1.38732   | False        |        1 | FAIL      |
| PreAuctionDay_Any_ret_excess  | PreAuctionDay_Any  | ret_excess | 196 | -0.000828443 | -1.09507   | -0.00160579  | -9.72739e-05 | -1.55829   | -0.0904906 | True         |        1 | FAIL      |
| PreAuctionDay_Any_vol_excess  | PreAuctionDay_Any  | vol_excess | 196 |  2.89121e-05 |  0.64578   |  1.96538e-05 |  3.76204e-05 |  0.303058  |  0.610536  | True         |        1 | FAIL      |
| PostAuctionDay_Any_ret_excess | PostAuctionDay_Any | ret_excess | 196 |  0.000614651 |  0.748066  | -0.000586284 |  0.00174424  | -0.712295  |  1.29581   | False        |        1 | FAIL      |
| PostAuctionDay_Any_vol_excess | PostAuctionDay_Any | vol_excess | 196 |  2.3174e-06  |  0.0518419 | -5.33899e-05 |  5.47153e-05 | -3.33787   |  0.656536  | False        |        1 | FAIL      |

Strongest cell by |NW t|: AuctionDay_30Y_vol_excess (nw_t=1.26, bonf_p=1.000, n=186, verdict=FAIL)

OVERALL VERDICT: FAIL. No window/metric cell clears the pre-registered bar (|NW t|>=2.0 + Bonferroni + both-halves sign agreement). The Treasury coupon-auction cycle (3Y/10Y/30Y auction day, the day before, or the day after) does not show a stable SPX return or realized-vol signature in this repo's sample once corrected for multiple testing. Closed - do not re-propose this family (a true intraday rates-vs-equities tick-level study, if a data source were available, would be a different and more precise test, not a re-run of this daily-close proxy).
