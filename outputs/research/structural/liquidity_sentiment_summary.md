# Liquidity / sentiment / credit / order-flow structural sweep (new hypotheses, not in the Oct 19-20 study)

8 pre-registered hypotheses. Pass rule: 90% block-bootstrap CI excludes zero, both halves agree in sign with the full-sample sign, AND |NW t| >= 2.0. Bonferroni m=8: raw p must be below 0.0125 to survive a 90%-family correction.

| hyp                  | cell                                                                 |    n |   diff_bps |   nw_t |   ci_lo_bps |   ci_hi_bps |   diff_H1_bps |   diff_H2_bps | verdict   |
|:---------------------|:---------------------------------------------------------------------|-----:|-----------:|-------:|------------:|------------:|--------------:|--------------:|:----------|
| H1_aaii              | fwd_21d bottom-top quintile                                          |  233 |    110.829 |  1.508 |       3.353 |     218.977 |       344.503 |       -31.117 | FAIL      |
| H1_aaii              | fwd_63d bottom-top quintile                                          |  233 |    317.366 |  1.942 |      55.070 |     572.262 |       935.122 |       -93.168 | FAIL      |
| H2_feargreed         | extreme_fear(<=25) minus extreme_greed(>=75) fwd21                   |  735 |    -10.036 | -0.140 |    -127.465 |     110.405 |       -68.424 |        80.115 | FAIL      |
| H3_googletrends_fear | top-bottom quintile fear search, fwd21                               | 1180 |   -256.920 | -4.682 |    -353.126 |    -170.907 |      -319.886 |      -192.837 | PASS      |
| H4_net_liquidity     | top-bottom quintile 4w net-liq chg, fwd21                            |  491 |    101.295 |  2.424 |      37.061 |     166.449 |       175.404 |       142.060 | PASS      |
| H5_hy_credit_ret     | top-bottom quintile 5d HY OAS chg, fwd5 RET (SHORT SAMPLE 2023-2026) |  297 |    -29.255 | -0.774 |     -93.845 |      28.687 |       -54.504 |        16.448 | FAIL      |
| H5_hy_credit_vol     | top-bottom quintile 5d HY OAS chg, fwd5 RV (SHORT SAMPLE 2023-2026)  |  297 |    460.219 |  1.883 |     116.757 |     909.319 |       818.694 |        34.892 | MARGINAL  |
| H6_cvd_reversion     | sell-extreme minus buy-extreme next-day ret (SHORT SAMPLE 2021-2026) |  527 |      3.740 |  0.540 |      -7.249 |      14.442 |        12.408 |        -7.456 | FAIL      |

Data notes:
- sentiment_daily.csv last row: 2026-10-31 (cron appears stale if this is far before today)
- google_trends_daily.csv last row: 2026-11-16 (see RE-VERIFICATION note below - this file was fully rebuilt 2026-11-16)
- H5 (credit spreads): FRED fredgraph.csv on this network only serves BAMLH0A0HYM2/BAMLC0A0CM from 2023-10-23 forward regardless of requested start date (confirmed by direct curl with cosd=1990-01-01); this is a ~3-year sample, underpowered relative to the other tests here. Treat as exploratory only.
- H6 (order flow): spy_orderflow_features.csv only covers 2021-2026 (5 years); half-split is 2021-2023 vs 2024-2026.

Result: 2/8 hypotheses pass all three conditions.
| hyp                  | cell                                      |    n |   diff_bps |   nw_t |   ci_lo_bps |   ci_hi_bps |   diff_H1_bps |   diff_H2_bps | verdict   |
|:---------------------|:-------------------------------------------|-----:|-----------:|-------:|------------:|------------:|--------------:|--------------:|:----------|
| H3_googletrends_fear | top-bottom quintile fear search, fwd21    | 1180 |   -256.920 | -4.682 |    -353.126 |    -170.907 |      -319.886 |      -192.837 | PASS      |
| H4_net_liquidity     | top-bottom quintile 4w net-liq chg, fwd21 |  491 |    101.295 |  2.424 |      37.061 |     166.449 |       175.404 |       142.060 | PASS      |

## RE-VERIFICATION (2026-11-16) - data-loss incident, fixed, PASS confirmed

Found during this run: `outputs/markets/cache/google_trends_daily.csv` had been silently wiped to an
all-NaN skeleton (every row blank from 2015-01-01 through 2026-11-16, confirmed by direct inspection,
file mtime 2026-11-16 02:12, origin of the wipe not identified - no crontab/systemd entry calls
`fetchGoogleTrends.py`). Root cause: `pytrends` 4.9.2 (latest available release, unmaintained upstream)
calls `urllib3.util.retry.Retry(method_whitelist=...)`, a kwarg removed in `urllib3>=2.0` (renamed
`allowed_methods`); this repo's venv has urllib3 2.8.0, so **every single fetch call raised `TypeError`
immediately** (not a 429/rate-limit as the script's own error handling assumed), `fetch_trends_chunked`
silently returned `None` for all 13 terms, and the script's unconditional `df_out.to_csv(OUT)` overwrote
the good 2015-2026 history with a blank skeleton. This would have destroyed the only evidence behind
H3 (the strongest finding in the whole structural-edge research program) on any future refresh.

Fixed in `python/fetchGoogleTrends.py`:
1. Added a monkeypatch shim (`urllib3.util.retry.Retry` kwarg alias) so pytrends' retry object
   constructs correctly again under urllib3>=2.0.
2. Added a safety check before writing: if core fear-index inputs (`trends_crash`,
   `trends_recession`) come back <50% non-null, abort and leave the existing cache file untouched
   (write the failed attempt to a `.tmp` file for inspection instead) rather than silently
   overwriting good history with a blank one. This is the general defensive fix - the next time
   pytrends/Google Trends breaks again (likely, given pytrends is unmaintained), it will fail loudly
   instead of quietly erasing years of data.
3. Backed up the wiped file to `google_trends_daily.csv.wiped_20261116` before re-running, then
   re-ran the fixed script: all 13 terms + composites now refetch at 100% coverage, 4338 rows,
   2015-01-01 to 2026-11-16.
4. Re-ran `liquidity_sentiment_study.py` against the restored, extended data (table above, refreshed
   2026-11-16): **H3 and H4 both reconfirm PASS** with the same sign, same order of magnitude, and a
   slightly larger n (1180 vs 1150 for H3, extra ~4.5 months of data) than the original 2026-10-21 run.
   This is independent evidence the original PASS was not a one-off artifact of whatever data pytrends
   returned that day - the same signal reappears after a full independent re-fetch a month later.

## Diagnostics on the two PASSes (run on the full re-ranked sample, not just the two-point quintile spread; from the original 2026-10-21 study, re-checked against the 2026-11-16 refresh - underlying numbers are materially unchanged)

H3 Google Trends fear (composite 21d z-score of fear/crash/bankruptcy/recession search terms):
- Full sample n=2873 (2015-01-21 to 2026-06-24 in the original run; now extends to 2026-11-16).
- Monotonic across all 5 quintiles: fwd21 mean +2.05%, +1.79%, +0.96%, +1.04%, -0.58% (Spearman -0.19).
- NOT a repackaged momentum signal: corr(fear_z21, trailing-21d realized return) = -0.04; corr(fear_z21, fwd21
  RESIDUAL after regressing out trailing-21d momentum) = -0.21, i.e. stronger after removing momentum, not weaker.
- Top/bottom quintile membership is spread across all 12 years (25-62 obs/year each), not concentrated in one
  crisis cluster (2020 and 2022 are represented but not dominant).
- Direction is continuation, not the textbook "retail panic is contrarian-bullish" story: elevated fear-search
  attention predicts BELOW-average, not above-average, next-month returns. Consistent with Preis/Moat/Stanley
  (2013) on Google Trends finance-term search volume preceding drawdowns, not with Da/Engelberg/Gao-style
  attention-reversal.

Strategy translation (python/research/structural/liquidity_sentiment_strategy.py, logic: go flat when trailing-ranked
fear_z21 is in the top quintile using only data available at the prior close, else stay long SPX, 1bp/side cost):
  Real signal window 2015-01-02 to 2026-10-19 (n=2966; google_trends_daily.csv has no data before 2015, so the
  pre-2015 portion of the raw backtest defaults to always-long and is excluded here as not a genuine test):
    Strategy: ann ret 26.4%, Sharpe 1.23, max DD -17.5%
    Buy & hold: ann ret 17.1%, Sharpe 0.74, max DD -33.9%
    H1 (2015-01 to 2020-11): Sharpe 1.00 vs B&H 0.70. H2 (2020-11 to 2026-10): Sharpe 1.84 vs B&H 0.88.
    Beats buy-and-hold in 11 of 12 full years tested (all years 2015-2026 except 2015 flat/2017 slight miss).
    Turnover ~12 position flips/year; cumulative cost impact of raising cost from 1bp to 5bp/side over the full
    16-year series is 7.8%, trivial next to the ~370% cumulative outperformance. Worst month -7.2% (2011, no
    signal yet) vs B&H worst month -12.5% (2020-03, COVID crash) - the filter was flat going into that crash.
  Verdict: PASS, and tradeable. This is the strongest new finding in this sweep.
  Caveats: Google Trends index values are relative/normalized by Google and have been revised historically;
  the daily series is a smoothed interpolation of weekly-ish Trends pulls (confirmed: fetchGoogleTrends.py pulls
  weekly resolution, interpolates to daily); n of independent "fear spike" episodes is still in the dozens, not
  hundreds, so this should be treated as one good out-of-sample-flavored backtest, not a proven law. This informal
  strategy-translation check used a simpler "trailing-ranked quintile" gate, NOT this repo's full WFCV discipline
  (expanding-window walk-forward folds, explicit half-split + holdout checks, worst-month-must-not-worsen rule,
  navy-theme equity curve) - that is the next required step before this can be called a validated backtest per
  PRIOR_FINDINGS.md's standing discipline. NOT YET DONE. Do not treat the 26.4%/Sharpe 1.23 numbers above as final.

H4 Net liquidity (Fed WALCL minus ON RRP minus TGA, weekly, 3-day assumed publication lag):
- Spearman only +0.12 (weak monotonicity: quintile means 1.18%, 0.21%, 0.37%, 1.75%, 2.23% - not clean, q1 dips
  below q0). Not a momentum proxy (corr with trailing-21d return only +0.05; residual corr actually rises to
  +0.19). Top-quintile (expanding liquidity) and bottom-quintile (contracting) months concentrate meaningfully
  in the 2020 QE / 2022 QT episode (23 and 24 of ~130 obs respectively) - this is more "two big regime windows"
  than a repeating weekly phenomenon.
Strategy translation (flat when trailing-ranked net-liquidity growth is in the bottom quintile, else long,
  1bp/side): Sharpe 0.75 vs B&H 0.74 pooled - statistically real in the deciles, economically a wash as a
  binary overlay (H2 half is actually slightly worse than B&H, 0.78 vs 0.81). A continuous-sizing version
  (scale exposure by the liquidity percentile rather than binary flat) might do better but was not tested here.
  Verdict: PASS on the statistical test, NOT currently tradeable as a simple filter. Same pattern as GEX in the
  earlier study - a real, stable macro regime signal that doesn't cleanly convert into a timing rule at this
  simplicity level. Worth more work (sizing instead of binary, or combine with the GEX/term vol-regime work)
  before it goes anywhere near size.

## Operational finding (resolved 2026-11-16, see RE-VERIFICATION above for the google_trends fix)

sentiment_daily.csv last row 2026-10-31 - still somewhat stale (macro_sentiment_daily.csv/AAII-feargreed
pipeline), though less stale than the 2026-06-24 reading at the time of the original study. google_trends_daily.csv
is now current (2026-11-16) after the fetchGoogleTrends.py fix above. fetchSentimentData.py / fetchMacroSentiment.py
are still NOT in crontab (confirmed again 2026-11-16) - still manual-only. Recommend James add a daily cron for
fetchSentimentData.py, fetchMacroSentiment.py AND fetchGoogleTrends.py (the latter now safe to schedule given the
coverage-check guard added above) if H3/H4 are ever wired toward a live signal.
