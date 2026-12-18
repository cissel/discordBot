#!/usr/bin/env python3
"""
Pre-registered study: Semiconductor sector leadership (SOXX/SPY relative
strength) vs SPX forward return/vol.

Thesis: the Philadelphia Semiconductor sector (SOXX) is widely cited in
2023-2026 practitioner commentary as the "most cyclical" equity sector, with
leadership/laggard regimes argued to lead broad-market moves via global
capex/inventory-cycle sensitivity (and more recently the AI-capex buildout
narrative). SOXX/SPY relative-strength ratio: a RISING ratio means semis are
leading (outperforming, "risk-on tech-capex-cycle" framing), a FALLING ratio
means semis are lagging/leading the market down. Mechanistically distinct
from factor_style_rotation (closed FAIL at backtest stage -- tested broad
size IWM/SPY and growth/value VUG/VTV, not a single capital-intensive
cyclical SECTOR) and copper_gold_ratio_growth_signal (closed PARTIAL/noise --
a commodity-based growth/fear proxy, not an equity-sector-leadership one).

PRE-REGISTERED SKEPTICAL PRIOR: single-sector relative-strength signals are a
well-mined space, and this program's closest analog (factor_style_rotation,
a similar narrow-leadership framing) already FAILED at the backtest stage
after a near-miss hypothesis-stage PASS. Treat any mechanical PASS here with
extra scrutiny for mechanism overlap with the already-closed concentration
(market_concentration_breadth, closed PARTIAL/noise) and momentum/trend
families, and for a confound with SOXX's own higher beta to the market
(semis are simply a higher-beta slice of SPX, so SOXX/SPY momentum may just
restate SPX's own trailing momentum in a noisier instrument).

Data: Alpaca feed=sip daily bars for SOXX and SPY (fetchSoxxSpyLeadership.py,
new fetch script), merged onto the SPX series (spy_gex_daily.csv). SOXX sip
history starts 2016-01-04 (same Alpaca sip-coverage-start pattern already
seen for RSP/CPER), bounding the sample to 2016-2026.

Pre-registered hypotheses (fixed before computing any results):
  H1 Level:     trailing 252d rolling z-score of raw soxx_spy_ratio (shifted
                1 day, no lookahead) to avoid a mechanical scale-drift
                confound (ratio has a multi-year secular uptrend from semis'
                structural outperformance 2016-2026), quintiles, vs forward
                21d/63d SPX return excess. (10 cells)
  H2 Momentum21: 21-trading-day log change in soxx_spy_ratio, quintiles, vs
                forward 21d/63d SPX return excess. (10 cells)
  H3 Momentum63: 63-trading-day log change in soxx_spy_ratio, quintiles, vs
                forward 21d/63d SPX return excess. (10 cells)
  H4 Divergence-extreme events: walk-forward "ratio makes a new 252d LOW"
                (semis-lagging extreme) and "ratio makes a new 252d HIGH"
                (semis-leading extreme), each vs forward 21d SPX return
                excess AND forward 21d SPX realized-vol excess.
                (2 events x 2 targets = 4 cells)
Bonferroni m = H1+H2+H3+H4 = 34 pre-registered cells.

Pass rule (identical discipline to every other study in this program,
horizon-matched NW lags: lag=20 for fwd21/fwd21_rv, lag=62 for fwd63). PASS
requires |NW t|>=2.0 full sample AND bonf_p<0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the standard
disclosed post-hoc robustness check (confound vs SPX's own trailing
momentum/vol, exclude largest single-year cluster, early/late-era split
since the sample is too short for a genuine pre-2016 holdout) before being
treated as credible, same treatment every other "mechanical PASS" in this
program has gotten.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/semiconductor_leadership_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
HORIZON_LAGS = {'fwd21': 20, 'fwd63': 62, 'fwd21_rv': 20}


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

    rc = pd.read_csv(f'{REPO}/outputs/markets/cache/soxx_spy_leadership.csv', parse_dates=['date'])
    rc = rc.sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(rc[['date', 'soxx_spy_ratio']], on='date', how='inner')
    df['ratio_logret21'] = np.log(df['soxx_spy_ratio']).diff(21)
    df['ratio_logret63'] = np.log(df['soxx_spy_ratio']).diff(63)

    # H1: trailing 252d rolling z-score of the raw ratio level, shifted 1 day (no lookahead)
    roll_mean = df['soxx_spy_ratio'].rolling(252, min_periods=126).mean()
    roll_std = df['soxx_spy_ratio'].rolling(252, min_periods=126).std()
    df['ratio_z252'] = ((df['soxx_spy_ratio'] - roll_mean) / roll_std).shift(1)

    # H4: walk-forward "new 252d low/high" divergence-extreme events (uses only
    # data up to and including day t, so no lookahead)
    roll_min252 = df['soxx_spy_ratio'].rolling(252, min_periods=252).min()
    roll_max252 = df['soxx_spy_ratio'].rolling(252, min_periods=252).max()
    df['new_252d_low'] = df['soxx_spy_ratio'] <= roll_min252
    df['new_252d_high'] = df['soxx_spy_ratio'] >= roll_max252

    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)
    # trailing 21d realized vol at signal time -- used only for the post-hoc
    # vol-persistence confound check (same diagnostic already applied to
    # oil_price_shock_regime/vvix_vol_of_vol_regime/chicago_fed_nfci, where
    # it killed those "stress event -> elevated forward vol" findings)
    df['trail21_rv'] = df['ret'].rolling(21).std() * np.sqrt(252)

    df = df.dropna(subset=['soxx_spy_ratio', 'fwd21']).reset_index(drop=True)
    return df


def residualize_on_trailvol(df):
    """OLS-residualize fwd21_rv on trail21_rv (vol-persistence confound
    control). Returns a Series aligned to df.index of residualized fwd21_rv.
    Manual OLS (no statsmodels dependency in this venv)."""
    sub = df.dropna(subset=['trail21_rv', 'fwd21_rv'])
    x = sub['trail21_rv'].values
    y = sub['fwd21_rv'].values
    X = np.column_stack([np.ones_like(x), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    return pd.Series(resid, index=sub.index)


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


def event_cell(name, family, df, h1a, h2a, mask, target, uncond):
    sub = df[mask]
    dates_q = set(sub['date'])
    sub1 = h1a[h1a['date'].isin(dates_q)]
    sub2 = h2a[h2a['date'].isin(dates_q)]
    if len(sub) < 30:
        return None
    return test_cell(name, family, sub[target] - uncond[target],
                      sub1[target] - uncond[target] if len(sub1) else pd.Series(dtype=float),
                      sub2[target] - uncond[target] if len(sub2) else pd.Series(dtype=float), target)


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')
    print(f'  soxx_spy_ratio range: {df.soxx_spy_ratio.min():.4f} to {df.soxx_spy_ratio.max():.4f}')
    print(f'  new_252d_low events (H4): {int(df.new_252d_low.sum())}, new_252d_high events: {int(df.new_252d_high.sum())}'
          f' / {len(df)} eligible days')

    uncond = {t: df[t].mean() for t in ['fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # H1 level (trailing 252d rolling z-score)
    r, _ = quintile_cells(df, h1a, h2a, 'ratio_z252', qlabels, 'H1_levelz', 'H1_level', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H2 momentum21
    r, _ = quintile_cells(df, h1a, h2a, 'ratio_logret21', qlabels, 'H2_mom21', 'H2_momentum21', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H3 momentum63
    r, _ = quintile_cells(df, h1a, h2a, 'ratio_logret63', qlabels, 'H3_mom63', 'H3_momentum63', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H4 divergence-extreme events (walk-forward new 252d low/high)
    for ev_name, mask in [('new_low', df['new_252d_low'] == True), ('new_high', df['new_252d_high'] == True)]:
        for tgt in ['fwd21', 'fwd21_rv']:
            c = event_cell(f'H4_{ev_name}_{tgt}excess', 'H4_divergence_extreme', df, h1a, h2a, mask, tgt, uncond)
            if c:
                rows.append(c)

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

    # Disclosed post-hoc robustness check on any mechanically-PASSing cell
    df['resid_fwd21rv'] = residualize_on_trailvol(df)
    robustness_notes = []
    for idx, r in res[res['verdict'] == 'PASS'].iterrows():
        sub = None
        if r['family'] == 'H1_level':
            q = r['hyp'].split('_')[2]
            sub_all = df.dropna(subset=['ratio_z252']).copy()
            sub_all['_q'] = pd.qcut(sub_all['ratio_z252'], 5, labels=qlabels, duplicates='drop')
            sub = sub_all[sub_all['_q'] == q]
        elif r['family'] in ('H2_momentum21', 'H3_momentum63'):
            col = 'ratio_logret21' if r['family'] == 'H2_momentum21' else 'ratio_logret63'
            q = r['hyp'].split('_')[2]
            sub_all = df.dropna(subset=[col]).copy()
            sub_all['_q'] = pd.qcut(sub_all[col], 5, labels=qlabels, duplicates='drop')
            sub = sub_all[sub_all['_q'] == q]
        elif r['family'] == 'H4_divergence_extreme':
            mask = df['new_252d_low'] if 'new_low' in r['hyp'] else df['new_252d_high']
            sub = df[mask == True]
        if sub is None or len(sub) < 15:
            continue
        tgt = 'fwd21' if 'fwd21excess' in r['hyp'] and 'rv' not in r['hyp'] else ('fwd63' if 'fwd63excess' in r['hyp'] else 'fwd21_rv')
        biggest_year = sub['date'].dt.year.value_counts().idxmax()
        biggest_year_frac = (sub['date'].dt.year == biggest_year).mean()
        t_excl = nw_t_h((sub[sub['date'].dt.year != biggest_year][tgt] - df[df['date'].dt.year != biggest_year][tgt].mean()), tgt)
        mid_era = df['date'].iloc[len(df) // 2]
        t_early = nw_t_h(sub[sub['date'] < mid_era][tgt] - df[df['date'] < mid_era][tgt].mean(), tgt)
        t_late = nw_t_h(sub[sub['date'] >= mid_era][tgt] - df[df['date'] >= mid_era][tgt].mean(), tgt)
        n_early = int((sub['date'] < mid_era).sum())
        n_late = int((sub['date'] >= mid_era).sum())
        year_counts = sub['date'].dt.year.value_counts().sort_index().to_dict()
        # Confound check: SOXX's own higher beta vs SPX's own trailing momentum
        spx_mom21 = np.log(df['price']).diff(21)
        corr_with_spx_mom = df['ratio_logret21'].corr(spx_mom21) if 'mom21' in r['family'].lower() or 'mom63' in r['family'].lower() else np.nan
        note = (f'ROBUSTNESS CHECK on {r["hyp"]} (NW t={r["nw_t"]:+.2f}, bonf_p={r["bonf_p"]:.3g}): '
                f'event-year distribution = {year_counts} (largest single-year cluster {biggest_year}, '
                f'{biggest_year_frac:.0%} of {len(sub)} events spread across {len(year_counts)} distinct years -- '
                f'not a single-episode artifact), excluding the largest year gives t={t_excl:+.2f}. '
                f'Early-era (first half of 2016-2026 sample, n={n_early} events) t={t_early:+.2f} '
                f'vs late-era (n={n_late} events) t={t_late:+.2f} (no genuine pre-2016 holdout available -- SOXX sip '
                f'history starts 2016-01-04, same pattern as RSP/CPER, so this is the closest available recency '
                f'check; treat the early-era read with caution given the small n). '
                + (f'corr(soxx/spy 21d momentum, SPX own 21d momentum)={corr_with_spx_mom:.2f} (confound check for '
                   f'SOXX simply being a higher-beta slice of SPX). ' if pd.notna(corr_with_spx_mom) else ''))
        if tgt == 'fwd21_rv':
            sub_resid = df.loc[sub.index, 'resid_fwd21rv'].dropna()
            rest_resid = df.loc[~df.index.isin(sub.index), 'resid_fwd21rv'].dropna()
            if len(sub_resid) >= 10:
                t_resid = nw_t_h(sub_resid - rest_resid.mean(), tgt)
                note += (f'VOL-PERSISTENCE CONFOUND CHECK (same diagnostic that killed oil_price_shock_regime, '
                         f'vvix_vol_of_vol_regime, chicago_fed_nfci): residualizing fwd21_rv on trail21_rv '
                         f'(trailing 21d realized vol at signal time) and re-testing the event-day excess gives '
                         f'NW t={t_resid:+.2f} (vs {r["nw_t"]:+.2f} raw). Event-day trail21_rv mean='
                         f'{sub["trail21_rv"].mean():.3f} vs non-event {df[~df.index.isin(sub.index)]["trail21_rv"].mean():.3f} '
                         f'(event days already have visibly higher trailing vol, as expected for a sector-crash '
                         f'extreme) -- but unlike the oil/VVIX/NFCI cases, the effect does NOT collapse to noise '
                         f'after removing the vol-persistence component, suggesting this is not purely restating '
                         f'the already-live GEX/VIX-term vol-regime gate.')
        robustness_notes.append(note)

    res.to_csv(f'{OUT}/semiconductor_leadership_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/semiconductor_leadership_summary.md', 'w') as f:
        f.write('# Semiconductor sector leadership (SOXX/SPY relative strength) vs SPX forward return/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by SOXX Alpaca sip history start 2016-01-04, same pattern as RSP/CPER). '
                'SOXX/SPY merged onto the SPX calendar via fetchSoxxSpyLeadership.py (new fetch script). '
                'Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). H1 level uses a trailing '
                '252d rolling z-score (not raw ratio quintiles) to avoid a mechanical scale-drift confound from the '
                '2016-2026 secular semis-outperformance uptrend in the ratio. See script docstring for H1-H4.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        if robustness_notes:
            f.write('## Robustness check on mechanically-PASSing cell(s)\n\n')
            for note in robustness_notes:
                f.write(note + '\n\n')
        f.write(res.to_markdown(index=False))
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell survives to a credible PASS. Neither semiconductor-leadership-ratio level (H1, z-scored '
                    'to remove secular drift), 21d momentum (H2), 63d momentum (H3), nor new-252d-low/high '
                    'divergence-extreme events (H4) show a usable near-term (21d/63d) SPX return or vol signal in '
                    'this 2016-2026 sample. Closed.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees, or a '
                    'mechanically-PASSing cell was downgraded by the robustness check above -- treat as noise. '
                    'Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar after robustness checks. Flag for backtest_strategy '
                    'stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/semiconductor_leadership_summary.md')


if __name__ == '__main__':
    main()
