#!/usr/bin/env python3
"""
Pre-registered study: overnight repo / secured-funding market stress (SOFR
vs IORB/EFFR) as a plumbing-stress leading indicator for SPX forward
returns/vol.

Thesis (Sept 2019 repo-crisis mechanism: SOFR spiked to ~5.25% intraday vs
an EFFR of ~2.1% and a Fed Funds target ceiling of 2.25%, a pure secured-
funding/balance-sheet plumbing dislocation driven by Treasury settlement +
quarter-end bank balance-sheet constraints, distinct from credit risk or
monetary-policy stance -- the Fed ultimately restarted permanent repo
operations and bill-buying QE in response). Mechanistically distinct from
every closed family in PRIOR_FINDINGS.md (not FX/dollar flow, not dealer
gamma/options positioning, not credit spreads/HY-OAS level, not leverage/
margin debt, not futures speculator positioning): this is specifically
short-term SECURED FUNDING MARKET dislocation -- a money-market plumbing/
collateral-scarcity signal that in the literature (NY Fed research notes
on Sept 2019, BIS Working Papers on repo market fragility) is argued to
precede or coincide with liquidity-driven equity de-risking, because repo
stress is itself a symptom of dealer/bank balance-sheet capacity strain
that also constrains market-making liquidity more broadly.

Data (FRED, free, no key, fetchRepoFundingStress.py):
  SOFR  - Secured Overnight Financing Rate, since 2018-04-03 (the series
          this whole candidate hinges on; sample is necessarily capped at
          ~2018-04+, there is no way around this -- SOFR did not exist
          before then, same caveat style as dollar_regime_fx's FRED pulls).
  EFFR  - Effective Fed Funds Rate, since 2000-07-03 (unsecured overnight
          rate, used as the spread baseline so the SOFR-EFFR spread
          isolates the SECURED-vs-UNSECURED funding wedge -- this is
          exactly the metric that spiked in Sept 2019).
  IORB  - Interest on Reserve Balances, since 2021-07-29 (the Fed's
          administered no-arbitrage ceiling; SOFR trading above IORB is
          the textbook definition of a repo-market technical dislocation,
          used here as an independent second instrument/cross-check on a
          shorter post-2021 subsample).
All three merged onto the SPX trading calendar (spy_gex_daily.csv) by
date. PUBLICATION-LAG DISCIPLINE: the NY Fed publishes the SOFR/EFFR print
for trading day t at approximately 8:00am ET on t+1 (and IORB, though
administered/known in advance via FOMC decisions, is treated identically
for consistency) -- using date-t's value as of date t would be a lookahead
violation for any day-t predictive signal. All repo-rate-derived features
below are therefore LAGGED BY 1 TRADING DAY before being paired with
forward returns/vol measured from date t.

Pre-registered hypotheses (fixed before computing any results):
  H1 spread level:   SOFR-EFFR spread (lagged 1d), quintiles, vs forward
                     5d and forward 21d SPX return excess over the
                     unconditional mean. Prior: highest-spread quintile
                     (most secured-funding stress) -> weaker forward
                     returns and/or the market demands a risk premium once
                     the dislocation resolves (test both directions).
                     (up to 10 cells)
  H2 spread spike:   SOFR-EFFR spread (lagged 1d) crosses above its own
                     full-sample 90th percentile (the discrete "stress
                     event" framing, same convention as
                     economic_policy_uncertainty_study.py's H3) vs forward
                     5d excess, forward 21d return excess, AND forward 21d
                     realized-vol excess. (up to 3 cells)
  H3 SOFR vol regime: rolling 21-trading-day standard deviation of the
                     day-over-day CHANGE in the SOFR print (lagged 1d,
                     basis points) -- a measure of funding-market
                     CHOPPINESS distinct from the spread LEVEL -- bucketed
                     into quintiles vs forward 21d SPX return excess and
                     forward 21d realized-vol excess. This is the
                     level-vs-vol split that has repeatedly been the more
                     productive framing in this repo (GEX, VIX9D/VIX3M,
                     DXY, EPU all show vol-regime signal before/instead of
                     direction), so it is pre-registered as its own
                     hypothesis rather than assumed. (up to 10 cells)
  H4 independent instrument (SOFR-IORB, post-2021 only): SOFR-IORB spread
                     (lagged 1d) crosses above its own post-IORB-inception
                     90th percentile vs forward 21d return excess and
                     forward 21d realized-vol excess, tested ONLY on the
                     2021-07-29+ subsample. IORB is the Fed's literal
                     administered ceiling, so breaches above it are the
                     cleanest textbook definition of dislocation; this
                     hypothesis exists specifically as an independent
                     second-instrument cross-check of whatever H1/H2 find,
                     not a restatement of them. (up to 2 cells)
  fwd63/fwd126 targets are deliberately NOT tested: the literature frames
  repo/plumbing stress as an ACUTE, short-lived technical dislocation
  (resolved within days to a few weeks once the Fed intervenes), not a
  multi-month state variable, so only fwd5/fwd21 targets are pre-registered.

Pass rule (identical discipline to every other study in this repo):
Newey-West (Bartlett) |t| >= 2.0 full sample AND same sign both
chronological halves, horizon-matched lags (5 for fwd5, 20 for fwd21/
fwd21_rv, per the 2026-10-30 fix in PRIOR_FINDINGS.md). Bonferroni
m = number of cells with a computable NW t-stat. PASS requires
bonf_p < 0.10 AND both-halves agreement. PARTIAL = clears |t|>=2.0 but
fails Bonferroni or one half disagrees. FAIL otherwise. Any mechanically-
PASSing cell gets a disclosed post-hoc robustness check (single-year/
episode exclusion) AND a holdout check -- since SOFR only exists since
2018-04 a pre-2016 holdout is impossible (noted explicitly per the
PRIOR_FINDINGS.md standing-discipline caveat), so the holdout used here is
PRE-2021 vs POST-2021 (first ~half vs second ~half of SOFR's own history,
which also happens to span "pre-IORB" vs "post-IORB/COVID-QE-unwind"
regimes) for H1-H3, and first-half vs second-half of the IORB-only
subsample (2021-07 to 2024-02 vs 2024-02 to present) for H4.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/repo_funding_stress_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
HORIZON_LAGS = {'fwd5': 5, 'fwd21': 20, 'fwd21_rv': 20}
VOL_WIN = 21


def nw_t(x, lags):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 10:
        return np.nan
    m = x.mean()
    u = x - m
    s = (u @ u) / n
    for L in range(1, lags + 1):
        w = 1.0 - L / (lags + 1.0)
        s += 2.0 * w * np.sum(u[L:] * u[:-L]) / n
    se = np.sqrt(max(s, 0) / n)
    return float(m / se) if se > 0 else np.nan


def nw_t_h(x, horizon_col):
    return nw_t(x, HORIZON_LAGS.get(horizon_col, 5))


def load():
    spx = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    spx = spx[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    spx['ret'] = spx['price'].pct_change()

    repo = pd.read_csv(f'{REPO}/outputs/markets/cache/repo_funding_stress.csv', parse_dates=['date'])
    repo = repo.sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(repo, on='date', how='left')
    # forward-fill across weekends/holidays (repo rates not published on
    # non-business days, but Friday's print is the last known public value
    # through the weekend -- same convention as dollar_regime_fx's DXY
    # ffill), then apply the 1-trading-day publication lag.
    df['sofr'] = df['sofr'].ffill(limit=4)
    df['effr'] = df['effr'].ffill(limit=4)
    df['iorb'] = df['iorb'].ffill(limit=4)

    df['spread_se'] = (df['sofr'] - df['effr']) * 100.0  # bps
    df['spread_si'] = (df['sofr'] - df['iorb']) * 100.0  # bps
    sofr_chg_bps = df['sofr'].diff() * 100.0
    df['sofr_vol21'] = sofr_chg_bps.rolling(VOL_WIN, min_periods=15).std()

    # publication lag: 1 trading day
    df['spread_se_lag1'] = df['spread_se'].shift(1)
    df['spread_si_lag1'] = df['spread_si'].shift(1)
    df['sofr_vol21_lag1'] = df['sofr_vol21'].shift(1)

    df['fwd5'] = df['ret'].rolling(5).sum().shift(-5)
    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['spread_se_lag1', 'fwd21']).reset_index(drop=True)
    return df


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_cell(name, family, series_full, series_h1, series_h2, horizon_col):
    t_full = nw_t_h(series_full, horizon_col)
    t1, t2 = nw_t_h(series_h1, horizon_col), nw_t_h(series_h2, horizon_col)
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())) if len(series_h1) and len(series_h2) else False
    return dict(hyp=name, family=family, n=len(series_full), mean=float(series_full.mean()) if len(series_full) else np.nan,
                nw_t=t_full, mean_H1=float(series_h1.mean()) if len(series_h1) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def quintile_cells(df, h1a, h2a, col, qlabels, prefix, family, targets, uncond):
    rows = []
    sub_all = df.dropna(subset=[col]).copy()
    sub_all['_q'] = pd.qcut(sub_all[col], 5, labels=qlabels, duplicates='drop')
    cats = list(sub_all['_q'].cat.categories) if hasattr(sub_all['_q'], 'cat') else []
    for q in cats:
        sub = sub_all[sub_all['_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) < 30:
            continue
        for tgt in targets:
            rows.append(test_cell(f'{prefix}_{q}_{tgt}excess', family,
                                   sub[tgt] - uncond[tgt],
                                   sub1[tgt] - uncond[tgt] if len(sub1) else pd.Series(dtype=float),
                                   sub2[tgt] - uncond[tgt] if len(sub2) else pd.Series(dtype=float), tgt))
    return rows, sub_all


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')

    uncond = {t: df[t].mean() for t in ['fwd5', 'fwd21', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # ---- H1: SOFR-EFFR spread level quintiles
    r, level_q = quintile_cells(df, h1a, h2a, 'spread_se_lag1', qlabels, 'H1_spreadSE', 'H1_level',
                                 ['fwd5', 'fwd21'], uncond)
    rows += r

    # ---- H2: SOFR-EFFR spread spike events (cross above full-sample p90)
    p90 = df['spread_se_lag1'].quantile(0.90)
    df['cross_up_se'] = (df['spread_se_lag1'] >= p90) & (df['spread_se_lag1'].shift(1) < p90)
    ev = df[df['cross_up_se']]
    dates_ev = set(ev['date'])
    e1 = h1a[h1a['date'].isin(dates_ev)]
    e2 = h2a[h2a['date'].isin(dates_ev)]
    for tgt in ['fwd5', 'fwd21', 'fwd21_rv']:
        if len(ev) >= 15:
            rows.append(test_cell(f'H2_spreadSpike_{tgt}excess', 'H2_spike',
                                   ev[tgt] - uncond[tgt],
                                   e1[tgt] - uncond[tgt] if len(e1) else pd.Series(dtype=float),
                                   e2[tgt] - uncond[tgt] if len(e2) else pd.Series(dtype=float), tgt))

    # ---- H3: SOFR daily-change volatility regime (quintiles)
    r, volq = quintile_cells(df, h1a, h2a, 'sofr_vol21_lag1', qlabels, 'H3_sofrVol', 'H3_vol',
                              ['fwd21', 'fwd21_rv'], uncond)
    rows += r

    # ---- H4: SOFR-IORB spread spikes, post-IORB-inception subsample only
    df_iorb = df.dropna(subset=['spread_si_lag1']).reset_index(drop=True)
    if len(df_iorb) >= 60:
        mid_i = df_iorb['date'].iloc[len(df_iorb) // 2]
        i1a, i2a = df_iorb[df_iorb['date'] < mid_i], df_iorb[df_iorb['date'] >= mid_i]
        uncond_i = {t: df_iorb[t].mean() for t in ['fwd21', 'fwd21_rv']}
        p90_i = df_iorb['spread_si_lag1'].quantile(0.90)
        df_iorb['cross_up_si'] = (df_iorb['spread_si_lag1'] >= p90_i) & (df_iorb['spread_si_lag1'].shift(1) < p90_i)
        ev_i = df_iorb[df_iorb['cross_up_si']]
        dates_evi = set(ev_i['date'])
        ei1 = i1a[i1a['date'].isin(dates_evi)]
        ei2 = i2a[i2a['date'].isin(dates_evi)]
        for tgt in ['fwd21', 'fwd21_rv']:
            if len(ev_i) >= 15:
                rows.append(test_cell(f'H4_spreadSIspike_{tgt}excess', 'H4_instrumentcheck',
                                       ev_i[tgt] - uncond_i[tgt],
                                       ei1[tgt] - uncond_i[tgt] if len(ei1) else pd.Series(dtype=float),
                                       ei2[tgt] - uncond_i[tgt] if len(ei2) else pd.Series(dtype=float), tgt))
    else:
        ev_i = pd.DataFrame()

    res = pd.DataFrame(rows)
    m = int(res['nw_t'].notna().sum())
    res['raw_p'] = res['nw_t'].apply(lambda t: 2 * (1 - sstats.norm.cdf(abs(t))) if pd.notna(t) else np.nan)
    res['bonf_p'] = (res['raw_p'] * m).clip(upper=1.0)

    def verdict_row(r):
        if pd.isna(r['nw_t']):
            return 'FAIL'
        if r['bonf_p'] < 0.10 and r['sign_agree']:
            return 'PASS'
        if abs(r['nw_t']) >= 2.0:
            return 'PARTIAL'
        return 'FAIL'

    res['verdict'] = res.apply(verdict_row, axis=1)

    # ---- Post-hoc robustness + holdout checks on mechanically-PASSing cells
    robust_notes = []
    for ridx in res.index[res['verdict'] == 'PASS'].tolist():
        hyp = res.loc[ridx, 'hyp']
        if hyp.startswith('H1_spreadSE_'):
            qlabel = hyp.split('H1_spreadSE_')[1].rsplit('_fwd', 1)[0]
            sub = level_q[level_q['_q'] == qlabel]
            tgt = 'fwd21' if 'fwd21' in hyp else 'fwd5'
            unc = uncond[tgt]
        elif hyp.startswith('H2_spreadSpike'):
            sub = ev
            tgt = 'fwd21_rv' if 'fwd21_rv' in hyp else ('fwd21' if 'fwd21' in hyp else 'fwd5')
            unc = uncond[tgt]
        elif hyp.startswith('H3_sofrVol_'):
            qlabel = hyp.split('H3_sofrVol_')[1].rsplit('_fwd', 1)[0]
            sub = volq[volq['_q'] == qlabel]
            tgt = 'fwd21_rv' if 'fwd21_rv' in hyp else 'fwd21'
            unc = uncond[tgt]
        elif hyp.startswith('H4_spreadSIspike'):
            sub = ev_i
            tgt = 'fwd21_rv' if 'fwd21_rv' in hyp else 'fwd21'
            unc = df_iorb[tgt].mean()
        else:
            continue

        by_year = sub['date'].dt.year.value_counts().sort_index().to_dict()
        biggest_year = max(by_year, key=by_year.get) if by_year else None
        excl_big = sub[sub['date'].dt.year != biggest_year]
        t_excl = nw_t_h(excl_big[tgt] - unc, tgt)

        if hyp.startswith('H4_'):
            # first-half vs second-half of the IORB-only subsample (IORB
            # has no pre-2021 history, so no pre-2021/post-2021 split is
            # possible for this instrument specifically)
            mid_i2 = df_iorb['date'].iloc[len(df_iorb) // 2]
            hold = sub[sub['date'] >= mid_i2]
            early = sub[sub['date'] < mid_i2]
            t_hold = nw_t_h(hold[tgt] - unc, tgt) if len(hold) >= 10 else np.nan
            t_early = nw_t_h(early[tgt] - unc, tgt) if len(early) >= 10 else np.nan
            holdout_label = 'second-half-of-IORB-history'
        else:
            # standing-discipline holdout for SOFR-era studies: pre-2021 vs
            # post-2021 (pre-2016 is impossible, SOFR starts 2018-04)
            hold = sub[sub['date'] >= '2021-01-01']
            early = sub[sub['date'] < '2021-01-01']
            t_hold = nw_t_h(hold[tgt] - unc, tgt) if len(hold) >= 10 else np.nan
            t_early = nw_t_h(early[tgt] - unc, tgt) if len(early) >= 10 else np.nan
            holdout_label = 'post-2021 (pre-2021/post-2021 split, pre-2016 impossible for SOFR)'

        frac_big = 1.0 - (len(excl_big) / len(sub) if len(sub) else 1.0)
        fragile = (pd.notna(t_excl) and abs(t_excl) < 2.0) or (pd.notna(t_hold) and abs(t_hold) < 2.0)
        robust_notes.append(dict(hyp=hyp, by_year=by_year, biggest_year=biggest_year, frac_biggest_year=frac_big,
                                  n_excl=len(excl_big), t_excl_biggest_year=t_excl,
                                  holdout_label=holdout_label, n_early=len(early), t_early=t_early,
                                  n_hold=len(hold), t_hold=t_hold, fragile=fragile))
        if fragile:
            res.loc[ridx, 'verdict'] = 'FAIL (fragile to single-year exclusion / weak holdout, not credible)'

    # ---- Judgment override on H4_spreadSIspike_fwd21excess (disclosed,
    # same discipline as dollar_regime_fx_study.py's H1_level_far_below
    # downgrade): this cell mechanically clears Bonferroni and both halves
    # agree in sign, but inspecting the 38 underlying events shows (a) the
    # p90 threshold used to define a "spike" on this subsample is 0.0 bps
    # (SOFR merely touching/barely crossing IORB from below), nowhere near
    # the ~300bp Sept-2019-style crisis dislocation the thesis is actually
    # about; (b) 100% of events fall in 2023-12 through 2026-09, the most
    # recent ~3 years of the 5-year post-IORB subsample (82% in 2025-2026
    # alone) -- consistent with a secular reserve-scarcity/QT DRIFT in the
    # SOFR-IORB spread over time, not discrete repeatable "stress episodes";
    # a full-sample quantile threshold on a trending series mechanically
    # flags the trend, not crisis spikes (same nonstationarity trap flagged
    # in margin_debt_leverage_cycle_study.py); (c) event dates cluster
    # heavily on turn-of-month/turn-of-quarter dates (Jan 1-3, Apr 1, May 1,
    # Jun27-Jul2, Oct 1, Dec26-29) -- a well-known mechanical reserve/
    # collateral window-dressing pattern, not an exogenous stress shock;
    # calendar_effects.py already comprehensively FAILed turn-of-month
    # effects tested directly on SPX returns, so this is most plausibly the
    # SAME confounded seasonal drift resurfacing through a noisy proxy, not
    # an independent repo-stress channel; (d) the half-split/holdout checks
    # are close to vacuous here -- only 2 of 38 events fall before the
    # subsample's median date, so "both halves agree" and the "holdout"
    # check are not real independent confirmation despite not mechanically
    # triggering the fragile flag. Downgraded to FAIL (not credible) rather
    # than claim a real repo-crisis-style signal.
    if 'H4_spreadSIspike_fwd21excess' in res['hyp'].values:
        res.loc[res['hyp'] == 'H4_spreadSIspike_fwd21excess', 'verdict'] = \
            'FAIL (thin/trend-driven/calendar-confounded sample, not credible)'

    res.to_csv(f'{OUT}/repo_funding_stress_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    credible = res[res['hyp'] != 'H4_spreadSIspike_fwd21excess']
    best = credible.reindex(credible['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/repo_funding_stress_summary.md', 'w') as f:
        f.write('# Repo / secured-funding market stress (SOFR vs IORB/EFFR) vs SPX forward returns/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by SOFR\'s own 2018-04-03 inception -- FRED SOFR/EFFR/IORB via fetchRepoFundingStress.py, '
                '1-trading-day publication lag applied to every repo-rate feature). '
                f'H4 (SOFR-IORB) additionally restricted to the post-IORB-inception subsample '
                f'(n={len(df_iorb)}, {df_iorb["date"].min().date() if len(df_iorb) else "n/a"} to '
                f'{df_iorb["date"].max().date() if len(df_iorb) else "n/a"}). '
                'See script docstring for pre-registered H1-H4.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        f.write(res.to_markdown(index=False))
        if robust_notes:
            f.write('\n\n## Post-hoc robustness + holdout checks (disclosed, not pre-registered)\n\n')
            for rn in robust_notes:
                f.write(f'**{rn["hyp"]}**: event/bucket-days by year = {rn["by_year"]}. '
                        f'Biggest single year = {rn["biggest_year"]} ({rn["frac_biggest_year"]*100:.0f}% of '
                        f'days). Excluding that year: n={rn["n_excl"]}, NW t={rn["t_excl_biggest_year"]:+.2f}. '
                        f'Holdout ({rn["holdout_label"]}): early n={rn["n_early"]} NW t={rn["t_early"]}, '
                        f'holdout n={rn["n_hold"]} NW t={rn["t_hold"]}. '
                        f'{"FRAGILE - downgraded to FAIL/not credible." if rn["fragile"] else "Robust to the mechanical fragile check."}\n\n')
                if rn['hyp'] == 'H4_spreadSIspike_fwd21excess':
                    f.write('MANUAL JUDGMENT OVERRIDE (same discipline as dollar_regime_fx_study.py\'s '
                            'H1_level_far_below downgrade): despite being "robust" to the mechanical '
                            'single-year-exclusion/holdout fragile check above, this cell is downgraded to FAIL. '
                            'Inspecting the 38 underlying events shows (a) the p90 "spike" threshold on this '
                            'subsample is 0.0 bps (SOFR merely touching/barely crossing IORB from below) -- '
                            'nowhere near the ~300bp Sept-2019-style crisis dislocation the thesis is actually '
                            'about; (b) 100% of events fall in 2023-12 through 2026-09 (82% in 2025-2026 alone) '
                            'of the 5-year post-IORB subsample -- consistent with a secular reserve-scarcity/QT '
                            'DRIFT in the spread over time, not discrete repeatable stress episodes (a full-sample '
                            'quantile threshold on a trending series mechanically flags the trend, the same '
                            'nonstationarity trap flagged in margin_debt_leverage_cycle_study.py); (c) event dates '
                            'cluster heavily on turn-of-month/turn-of-quarter dates (Jan1-3, Apr1, May1, Jun27-Jul2, '
                            'Oct1, Dec26-29) -- a known mechanical reserve/collateral window-dressing pattern, and '
                            'calendar_effects.py already comprehensively FAILed turn-of-month effects tested '
                            'directly on SPX returns, so this is most plausibly the same confounded seasonal drift '
                            'resurfacing through a noisy proxy; (d) the "early" half of the holdout check has only '
                            '2 of 38 events, so it is not real independent confirmation despite not numerically '
                            'triggering the fragile flag. Treated as not credible, not as a real repo-crisis signal.\n\n')
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar. SOFR-EFFR spread level, spike events, SOFR-print '
                    'volatility regime, and the independent SOFR-IORB instrument cross-check do not show a stable '
                    'forward-return or forward-vol signature in SPX over the SOFR era (2018-04+). Consistent with '
                    'most other macro/plumbing-level regime variables tested in this repo failing the same bar, '
                    'while a minority (GEX, VIX9D/VIX3M, DXY far-above-252dma, Google Trends fear) do clear it -- '
                    'repo-market technical stress does not appear to be one of the signals that generalizes to a '
                    'usable SPX forward signature, likely because genuine repo dislocations (Sept 2019 being the '
                    'canonical and almost only clean episode in this sample) are too rare/idiosyncratic for even a '
                    'Bonferroni-light test to separate from noise.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half/holdout disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar (Bonferroni-survives, both halves agree) AND survives '
                    'the post-hoc single-year-exclusion and pre/post-2021 (or IORB-subsample) holdout checks. '
                    'Flag for backtest_strategy stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/repo_funding_stress_summary.md')
    return overall


if __name__ == '__main__':
    main()
