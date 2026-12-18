# US Presidential Election Cycle (Hirsch) effect on SPX

n=3906 trading days 2011-05-03 to 2026-11-11 (SPX). Covers ~5 4-year election cycles (one partial, 2011 only from May). SKEPTICAL PRIOR pre-registered: heavily-mined calendar anomaly, explicitly underpowered at the cycle level (n~4 cycles) even with large daily-n per bucket.

Year-type day counts: Year1_Post=1005, Year2_Mid=971, Year3_Pre=923, Year4_Election=1007, FirstHalfTerm=1976, SecondHalfTerm=1930

Bonferroni m=12. Overall verdict: **PASS** mechanically (1 cell clears full discipline) -> **downgraded to PARTIAL/noise** after robustness check, see below.

| Hyp | Metric | n | mean | NW t | bonf_p | sign_agree | verdict |
|---|---|---|---|---|---|---|---|
| H1_Year1Post_ret_excess | ret_excess | 1005 | 0.000357 | 1.60 | 1.000 | True | FAIL |
| H1_Year1Post_vol_excess | vol_excess | 1005 | -0.000049 | -3.42 | 0.007 | True | PASS |
| H2_Year2Mid_ret_excess | ret_excess | 971 | -0.000507 | -1.49 | 1.000 | True | FAIL |
| H2_Year2Mid_vol_excess | vol_excess | 971 | 0.000003 | 0.24 | 1.000 | False | FAIL |
| H3_Year3Pre_ret_excess | ret_excess | 923 | -0.000026 | -0.08 | 1.000 | False | FAIL |
| H3_Year3Pre_vol_excess | vol_excess | 923 | -0.000003 | -0.21 | 1.000 | False | FAIL |
| H4_Year4Election_ret_excess | ret_excess | 1007 | 0.000157 | 0.44 | 1.000 | False | FAIL |
| H4_Year4Election_vol_excess | vol_excess | 1007 | 0.000049 | 1.12 | 1.000 | False | FAIL |
| H5_Year3PreVsYear1Post_ret | ret_diff | 923 | -0.000383 | -1.21 | 1.000 | True | FAIL |
| H5_Year3PreVsYear1Post_vol | vol_diff | 923 | 0.000046 | 3.10 | 0.023 | False | PARTIAL (half-split sign disagrees) |
| H6_SecondHalfVsFirstHalfTerm_ret | ret_diff | 1930 | 0.000137 | 0.57 | 1.000 | False | FAIL |
| H6_SecondHalfVsFirstHalfTerm_vol | vol_diff | 1930 | 0.000048 | 1.99 | 0.561 | True | FAIL |

Best cell by |NW t|: H1_Year1Post_vol_excess (vol_excess), NW t=-3.42, bonf_p=0.007, n=1005

Cells: 1 PASS, 1 PARTIAL, 10 FAIL (of 12 total).

## By-cycle exclusion robustness check (PASS cells only)

- H1_Year1Post_vol_excess: [{'excluded_group': 0 (excl. 2013), 'n_remaining': 753, 'nw_t_excl': -2.24}, {'excluded_group': 1 (excl. 2017), 'n_remaining': 754, 'nw_t_excl': -1.70}, {'excluded_group': 2 (excl. 2021), 'n_remaining': 753, 'nw_t_excl': -2.60}, {'excluded_group': 3 (excl. 2025), 'n_remaining': 755, 'nw_t_excl': -16.81}]

## Robustness verdict: DOWNGRADED to not credible

H1_Year1Post_vol_excess mechanically clears the pre-registered bar (bonf_p=0.007,
both halves negative) but fails the same fragility check that has downgraded
several prior "PASS" cells in this program (ads_business_conditions_surprise,
vvix_vol_of_vol_regime, insider_transactions_aggregate, dollar_regime_fx's
far-below cell):

1. **Half-split magnitude is wildly lopsided, not just same-signed**: per-half
   NW t = -21.76 (first half: post-election years 2013, 2017) vs -0.50 (second
   half: 2021, 2025) - the second half is not actually significant at all, it
   only shares a sign. The pre-registered "same sign in both halves" bar was
   satisfied literally but the spirit of the check (an effect that holds up
   out-of-sample within the data) was not.
2. **Per-year breakdown confirms it's concentrated in specific calm years,
   not a cycle effect**: vol excess by Year-1 occurrence: 2013 -6.8e-5, 2017
   -1.0e-4 (2017 was a famously, historically unusual record-low-VIX year),
   2021 -4.9e-5, 2025 +2.2e-5 (slightly ABOVE unconditional, driven by 2025's
   much higher variance - std 6.4e-4 vs 0.9-1.1e-4 for the other three years,
   consistent with 2025's tariff-shock volatility episodes).
3. **Single-cycle-exclusion check is unstable**: excluding 2025 alone swings
   the statistic from t=-3.42 to t=-16.8 (a 5x jump) - a result that moves
   that much from dropping one of four data points is a variance-reduction
   artifact (2025's single high-variance year inflates the full-sample SE far
   more than it affects the mean), not a stable structural signal.

Conclusion: this reads as "2013 and 2017 happened to be unusually calm
markets" (both are independently famous for it, 2017 especially) rather than
a genuine post-election-year-is-calmer cycle effect. Downgraded to
**not credible / effectively FAIL**, same treatment as every other fragile
mechanical-PASS in this program's history.

## Overall verdict (after robustness downgrade): PARTIAL (effectively noise)

0/12 cells are credible PASSes once H1 is downgraded. H5_Year3PreVsYear1Post_vol
remains a PARTIAL (fails half-split sign agreement outright, already excluded
by the pre-registered discipline). All other cells (same-day Year1-4 return
excess, Year3-vs-Year1 return, SecondHalf-vs-FirstHalf-of-term) are clean
FAILs. The Hirsch 4-year election cycle shows no credible, robust signal in
SPX over this program's 2011-2026 sample (~4-5 cycles, one partial at each
end) - consistent with the skeptical prior pre-registered up front and with
this program's broader finding that heavily-mined calendar anomalies
(Halloween/Sell-in-May) do not hold up to robustness checks even when a
cell mechanically clears Bonferroni. Closed - do not re-propose.
