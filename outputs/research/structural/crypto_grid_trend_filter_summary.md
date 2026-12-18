# Crypto grid + trend filter (SMA gate): does pausing the grid below its own trailing SMA fix the Oct 2026 FAIL verdict?

Follow-up to crypto_grid_study.py (baseline: ALL FAIL -- BTC -$182, ETH -$565, SOL -$14, BOOK -$762, 12mo 1-min window, live halt policy). Diagnosed mechanism: the grid sells the upside early and buys the downside until the kill switch realizes the loss -- a long-only mean-reversion overlay fighting a down year.

Fix tested: gate the SAME grid engine (identical build_grid/fill/re-arm/breakout logic) with a trend filter -- init/stay live only while close[D-1] > SMA_N(close)[D-1] (completed daily bars, no lookahead, same pattern as the live ATR calc). If trend flips down while the grid is live, force-flatten immediately (taker fee) and stay flat until price recovers above the SMA. Tested N=50 and N=100 for sensitivity. This is NOT a literal 'fade the grid' (sell dips/buy rips momentum bet) -- that idea has no supporting evidence in this research program (SPY intraday momentum FAILED outright) and is not tested here.

Same pre-registered pass rule as the baseline study: PASS if net P&L>0, Sharpe>vol-matched B&H Sharpe, MDD<vol-matched B&H MDD, all three in both halves. PARTIAL if P&L>0 but a benchmark condition fails. FAIL otherwise.

## Verdicts
  SMA50 BTC/USD: FAIL  (net P&L -181.36, Sharpe -1.83 vs B&H vol-matched -0.82, MDD 209 vs 78; H1 P&L -94.79 Sharpe -2.78 vs -1.75; H2 P&L -86.57 Sharpe -1.41 vs 0.49)
  SMA50 ETH/USD: FAIL  (net P&L -66.75, Sharpe -0.41 vs B&H vol-matched -1.01, MDD 115 vs 146; H1 P&L -15.70 Sharpe -0.30 vs -1.80; H2 P&L -51.05 Sharpe -0.50 vs 0.24)
  SMA50 SOL/USD: FAIL  (net P&L -315.39, Sharpe -2.75 vs B&H vol-matched -1.17, MDD 326 vs 73; H1 P&L -157.17 Sharpe -3.85 vs -2.42; H2 P&L -158.22 Sharpe -2.25 vs 0.88)
  SMA50 BOOK: FAIL  (net P&L -563.49, Sharpe -1.70 vs B&H vol-matched -1.04, MDD 616 vs 294; H1 P&L -267.65 Sharpe -2.45 vs -2.00; H2 P&L -295.84 Sharpe -1.43 vs 0.51)
  SMA100 BTC/USD: FAIL  (net P&L -139.27, Sharpe -1.39 vs B&H vol-matched -0.82, MDD 166 vs 68; H1 P&L -9.57 Sharpe -1.62 vs -1.75; H2 P&L -129.69 Sharpe -1.84 vs 0.49)
  SMA100 ETH/USD: FAIL  (net P&L -148.07, Sharpe -1.07 vs B&H vol-matched -1.01, MDD 167 vs 96; H1 P&L -37.73 Sharpe -2.01 vs -1.80; H2 P&L -110.34 Sharpe -1.15 vs 0.24)
  SMA100 SOL/USD: FAIL  (net P&L -107.59, Sharpe -1.10 vs B&H vol-matched -1.17, MDD 153 vs 57; H1 P&L +0.00 Sharpe nan vs nan; H2 P&L -107.59 Sharpe -1.56 vs 0.88)
  SMA100 BOOK: FAIL  (net P&L -394.92, Sharpe -1.32 vs B&H vol-matched -1.03, MDD 456 vs 218; H1 P&L -47.31 Sharpe -1.95 vs -2.01; H2 P&L -347.62 Sharpe -1.65 vs 0.53)

## Full results table
 sma_window  symbol  budget  days  days_in_market  pct_time_in_market  round_trips  halts  trend_halts  breakout_halts  rt_income_gross    fees  halt_loss_gross  unrealized_end  total_pnl_net  total_pnl_pct  sharpe  mdd_usd   nw_t  bh_vm_pnl  bh_vm_sharpe  bh_vm_mdd   h1_pnl  h1_sharpe   h2_pnl  h2_sharpe verdict
         50 BTC/USD  2500.0   366           159.0              43.443        383.0   18.0          8.0            10.0          352.796 320.978          218.582           5.406       -181.358         -7.254  -1.827  209.279 -1.752    -38.912        -0.822     78.287  -94.787     -2.779  -86.572     -1.409    FAIL
         50 ETH/USD  2000.0   366           156.0              42.623        689.0   11.0          2.0             9.0          406.255 337.050          135.952           0.000        -66.746         -3.337  -0.410  115.444 -0.462    -86.260        -1.014    146.072  -15.697     -0.298  -51.050     -0.497    FAIL
         50 SOL/USD  1500.0   366           128.0              34.973        576.0   25.0         12.0            13.0          256.085 215.704          355.766           0.000       -315.386        -21.026  -2.748  326.025 -2.651    -43.769        -1.171     73.126 -157.166     -3.849 -158.220     -2.252    FAIL
         50    BOOK  6000.0   366             NaN                 NaN          NaN    NaN          NaN             NaN              NaN     NaN              NaN             NaN       -563.490         -9.392  -1.703  615.802    NaN   -168.941        -1.035    294.051 -267.649     -2.448 -295.841     -1.428    FAIL
        100 BTC/USD  2500.0   366           100.0              27.322        259.0    9.0          2.0             7.0          250.740 224.183          171.229           5.406       -139.266         -5.571  -1.390  165.670 -1.279    -33.625        -0.822     67.651   -9.575     -1.621 -129.691     -1.839    FAIL
        100 ETH/USD  2000.0   366            99.0              27.049        395.0   11.0          6.0             5.0          231.402 209.771          169.652          -0.050       -148.071         -7.404  -1.068  166.626 -1.129    -56.932        -1.014     96.408  -37.731     -2.013 -110.341     -1.146    FAIL
        100 SOL/USD  1500.0   366            70.0              19.126        394.0   13.0          3.0            10.0          176.128 144.731          137.205          -1.777       -107.585         -7.172  -1.099  153.088 -1.161    -33.825        -1.171     56.511    0.000        NaN -107.585     -1.555    FAIL
        100    BOOK  6000.0   366             NaN                 NaN          NaN    NaN          NaN             NaN              NaN     NaN              NaN             NaN       -394.923         -6.582  -1.320  455.567    NaN   -124.381        -1.029    217.643  -47.305     -1.946 -347.618     -1.654    FAIL

## Baseline (no trend filter, same window/policy, from crypto_grid_summary.md)
  BTC/USD: -182.37 (Sharpe -0.97 vs bh_vm -0.82)   ETH/USD: -565.06 (Sharpe -2.12 vs bh_vm -1.01)   SOL/USD: -14.50 (Sharpe -0.06 vs bh_vm -1.17)   BOOK: -761.93 (Sharpe -1.20 vs bh_vm -1.07)
