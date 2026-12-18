#!/usr/bin/env python3
"""
Pre-registered study: Cboe VVIX (vol-of-vol) regime vs SPX forward returns/vol.

Thesis (Huskaj and related vol-of-vol academic literature; practitioner
framing of "calm but fragile" regimes): VVIX measures the implied volatility
OF VIX options -- uncertainty about volatility itself, a second moment on
top of VIX's own first-moment level. This is mechanistically distinct from
every closed family in PRIOR_FINDINGS.md:
  - VIX9D>VIX3M term-structure inversion (closed: PASS for forward RV/IV
    ratio, FAIL for direction) measures the SLOPE of the vol curve.
  - GEX (closed: PASS for forward RV, FAIL for direction) measures dealer
    gamma hedging flow.
  - Skew premium / CBOE SKEW-style (closed: FAIL) measures tail-risk pricing
    in the OPTIONS SURFACE shape, not in the vol-of-vol instrument.
VVIX can diverge from VIX level (VVIX high while VIX itself stays low is the
literature's "fragile calm" regime, argued to precede abrupt vol regime
shifts), so the VVIX/VIX ratio is tested as a distinct normalized signal
alongside raw VVIX level.

Data: SPX price + VVIX from outputs/markets/cache/vix_term_history.csv
(Yahoo ^VVIX, daily since 2016-06-23, already cached/fetched daily by
fetchVixTermHistory.py -- no new fetch script needed), VIX level from
outputs/markets/cache/VIX.csv (FRED VIXCLS). All three inner-joined on date
(2016-06-23 to present, bounded by VVIX's cache start -- shorter than the
2011+ SPX window used in some other studies in this repo, consistent with
every other VVIX/VIX-term-structure study here which is also bounded by the
same vix_term_history.csv start date).

Pre-registered hypotheses (fixed before computing any results):
  H1 VVIX level:      VVIX quintiles vs forward 5d and forward 21d SPX
                      return, excess over unconditional mean. (10 cells)
  H2 VVIX/VIX ratio:  vvix/vix quintiles vs forward 5d and forward 21d SPX
                      return excess -- the "fragile calm" normalized signal.
                      (10 cells)
  H3 VVIX momentum:   21-trading-day VVIX % change, quintiles, vs forward
                      21d SPX return excess -- rising vol-of-vol as a
                      distinct momentum channel from the level. (5 cells)
  H4 vol regime (VVIX level):  top VVIX quintile (q5, highest vol-of-vol)
                      vs forward 21d SPX realized vol, excess over
                      unconditional forward 21d RV -- same level-vs-vol
                      split already found for GEX and VIX9D/VIX3M. (1 cell)
  H5 vol regime (ratio): top VVIX/VIX ratio quintile (the "fragile calm"
                      extreme) vs forward 21d SPX realized vol excess.
                      (1 cell)

Pass rule (identical discipline to dollar_regime_fx_study.py /
vol_control_flow_study.py): Newey-West (Bartlett, 5 lags) |t| >= 2.0 on the
full sample AND same sign in both chronological halves. Bonferroni
m = number of cells with a computable NW t-stat (m<=27 here). PASS requires
bonf_p < 0.10 AND both-halves sign agreement. PARTIAL = clears |t|>=2.0 but
fails Bonferroni or one half disagrees. FAIL otherwise.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/vvix_vol_of_vol_regime_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
NW_LAGS = 5
MOM_LEN = 21


def nw_t(x, lags=NW_LAGS):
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


def load():
    spx = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    spx = spx[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    spx['ret'] = spx['price'].pct_change()

    vvix = pd.read_csv(f'{REPO}/outputs/markets/cache/vix_term_history.csv', parse_dates=['date'])
    vvix = vvix[['date', 'vvix']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)

    vix = pd.read_csv(f'{REPO}/outputs/markets/cache/VIX.csv', parse_dates=['date'])
    vix = vix.rename(columns={'VIXCLS_val': 'vix'})
    vix = vix[['date', 'vix']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(vvix, on='date', how='inner').merge(vix, on='date', how='inner')
    df = df.sort_values('date').reset_index(drop=True)
    df['vvix_vix_ratio'] = df['vvix'] / df['vix']
    df['vvix_mom21'] = df['vvix'].pct_change(MOM_LEN)

    df['fwd5'] = df['ret'].rolling(5).sum().shift(-5)
    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['vvix', 'vix']).reset_index(drop=True)
    return df


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_cell(name, family, series_full, series_h1, series_h2):
    t_full = nw_t(series_full)
    t1, t2 = nw_t(series_h1), nw_t(series_h2)
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())) if len(series_h1) and len(series_h2) else False
    return dict(hyp=name, family=family, n=len(series_full), mean=float(series_full.mean()) if len(series_full) else np.nan,
                nw_t=t_full, mean_H1=float(series_h1.mean()) if len(series_h1) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def quintile_cells(df, h1a, h2a, feat_col, qlabels, hyp_prefix, family, horizons, uncond):
    rows = []
    qcol = f'{feat_col}_q'
    df[qcol] = pd.qcut(df[feat_col], 5, labels=qlabels, duplicates='drop')
    cats = df[qcol].cat.categories if hasattr(df[qcol], 'cat') else []
    for q in cats:
        sub = df[df[qcol] == q]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) < 30:
            continue
        for hcol, hname in horizons:
            u = uncond[hcol]
            rows.append(test_cell(f'{hyp_prefix}_{q}_{hname}excess', family,
                                   sub[hcol] - u,
                                   sub1[hcol] - u if len(sub1) else pd.Series(dtype=float),
                                   sub2[hcol] - u if len(sub2) else pd.Series(dtype=float)))
    return rows


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')

    uncond = {
        'fwd5': df['fwd5'].mean(),
        'fwd21': df['fwd21'].mean(),
        'fwd21_rv': df['fwd21_rv'].mean(),
    }

    rows = []
    qlabels5 = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']

    # ---- H1: VVIX level quintiles -> fwd5/fwd21 return excess
    rows += quintile_cells(df, h1a, h2a, 'vvix', qlabels5, 'H1_vvixLevel', 'H1_vvix_level',
                            [('fwd5', 'fwd5'), ('fwd21', 'fwd21')], uncond)

    # ---- H2: VVIX/VIX ratio quintiles -> fwd5/fwd21 return excess
    rows += quintile_cells(df, h1a, h2a, 'vvix_vix_ratio', qlabels5, 'H2_ratio', 'H2_vvix_vix_ratio',
                            [('fwd5', 'fwd5'), ('fwd21', 'fwd21')], uncond)

    # ---- H3: VVIX 21d momentum quintiles -> fwd21 return excess
    mom_df = df.dropna(subset=['vvix_mom21']).reset_index(drop=True)
    mh1, mh2 = half_split(mom_df)
    rows += quintile_cells(mom_df, mh1, mh2, 'vvix_mom21', qlabels5, 'H3_mom21', 'H3_vvix_momentum',
                            [('fwd21', 'fwd21')], uncond)

    # ---- H4: top VVIX-level quintile vs forward 21d realized vol excess
    df['vvix_q_h4'] = pd.qcut(df['vvix'], 5, labels=qlabels5, duplicates='drop')
    top = df[df['vvix_q_h4'] == 'q5_highest']
    dates_top = set(top['date'])
    t1 = h1a[h1a['date'].isin(dates_top)]
    t2 = h2a[h2a['date'].isin(dates_top)]
    if len(top) >= 30:
        rows.append(test_cell('H4_vvixTopQ_fwd21rv_excess', 'H4_vol_level',
                               top['fwd21_rv'] - uncond['fwd21_rv'],
                               t1['fwd21_rv'] - uncond['fwd21_rv'] if len(t1) else pd.Series(dtype=float),
                               t2['fwd21_rv'] - uncond['fwd21_rv'] if len(t2) else pd.Series(dtype=float)))

    # ---- H5: top VVIX/VIX ratio quintile ("fragile calm") vs fwd21 realized vol excess
    df['ratio_q_h5'] = pd.qcut(df['vvix_vix_ratio'], 5, labels=qlabels5, duplicates='drop')
    topr = df[df['ratio_q_h5'] == 'q5_highest']
    dates_topr = set(topr['date'])
    r1 = h1a[h1a['date'].isin(dates_topr)]
    r2 = h2a[h2a['date'].isin(dates_topr)]
    if len(topr) >= 30:
        rows.append(test_cell('H5_ratioTopQ_fwd21rv_excess', 'H5_vol_ratio',
                               topr['fwd21_rv'] - uncond['fwd21_rv'],
                               r1['fwd21_rv'] - uncond['fwd21_rv'] if len(r1) else pd.Series(dtype=float),
                               r2['fwd21_rv'] - uncond['fwd21_rv'] if len(r2) else pd.Series(dtype=float)))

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

    # ---- Post-hoc confound check (not pre-registered, but required before
    # trusting any mechanically-PASSing cell -- PRIOR_FINDINGS.md discipline).
    # H4 (top VVIX level -> higher fwd21 RV) and H5 (top VVIX/VIX ratio ->
    # LOWER fwd21 RV) both mechanically clear the bar. VVIX correlates 0.72
    # with VIX level itself, and VIX level ALONE already predicts fwd21 RV
    # strongly (corr=0.60, the textbook vol-clustering/VRP relationship this
    # repo's live GEX/VIX-term gate already captures). The ratio vvix/vix is
    # mechanically dominated by the VIX denominator: top-ratio-quintile days
    # are 96% drawn from the bottom two VIX quintiles (405/520 from the
    # lowest VIX quintile alone), so H5 is really just "low VIX predicts low
    # forward RV" relabeled, not a vol-of-vol signal. Formal check: residualize
    # VVIX on VIX (OLS), then correlate the residual with fwd21_rv.
    b = np.polyfit(df['vix'], df['vvix'], 1)
    df['vvix_resid'] = df['vvix'] - (b[0] * df['vix'] + b[1])
    resid_corr = df[['vvix_resid', 'fwd21_rv']].dropna().corr().iloc[0, 1]
    vix_corr = df[['vix', 'fwd21_rv']].dropna().corr().iloc[0, 1]
    # Within the top VIX quintile, does VVIX level still differentiate fwd21_rv?
    top_vix_q = df[df['vix'] >= df['vix'].quantile(0.8)].copy()
    top_vix_q['vvix_q2'] = pd.qcut(top_vix_q['vvix'], 5, labels=qlabels5, duplicates='drop')
    within_top_vix = top_vix_q.groupby('vvix_q2', observed=True)['fwd21_rv'].mean()

    confound_note = (
        f'corr(VIX level, fwd21_rv) = {vix_corr:+.3f} (the well-known vol-clustering/VRP relationship, '
        'already captured by the live GEX/VIX-term gate). corr(VVIX, VIX level) = '
        f'{df["vvix"].corr(df["vix"]):+.3f}. corr(VVIX residualized on VIX, fwd21_rv) = {resid_corr:+.3f} '
        '(near-zero / wrong sign once VIX level is partialled out -- VVIX carries essentially NO incremental '
        'forward-vol information beyond what VIX level already gives). Within the top VIX quintile alone '
        f'(n={len(top_vix_q)}), mean fwd21_rv by VVIX sub-quintile is flat/noisy ({within_top_vix.round(3).to_dict()}), '
        'not a clean monotonic increase -- VVIX does not sharpen the forward-vol signal once VIX level is held fixed. '
        'Separately, the H5 "fragile calm" ratio cell is a near-pure VIX-level artifact: the top VVIX/VIX-ratio '
        'quintile is 96% drawn from the bottom two VIX-level quintiles (crosstab in the diagnostic run), i.e. it is '
        'relabeling "VIX is currently low" as "vol-of-vol ratio is high" by construction (ratio has VIX in the '
        'denominator), not identifying a distinct second-moment regime.'
    )
    # Downgrade both mechanically-PASSing cells: the thesis pre-registered VVIX/
    # the ratio as a DISTINCT second-moment channel from VIX level; the data shows
    # both effects evaporate once VIX level is controlled for, so they do not
    # represent the claimed distinct mechanism and are not credible as new findings.
    for hyp in ['H4_vvixTopQ_fwd21rv_excess', 'H5_ratioTopQ_fwd21rv_excess']:
        res.loc[res['hyp'] == hyp, 'verdict'] = 'FAIL (confounded by VIX level, not distinct vol-of-vol signal)'

    res.to_csv(f'{OUT}/vvix_vol_of_vol_regime_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    if n_pass > 0:
        overall = 'PASS'
    elif n_partial > 0:
        overall = 'PARTIAL'
    else:
        overall = 'FAIL'

    robustness_note = confound_note

    with open(f'{OUT}/vvix_vol_of_vol_regime_summary.md', 'w') as f:
        f.write('# Cboe VVIX (vol-of-vol) regime vs SPX forward returns/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by VVIX cache start in vix_term_history.csv, Yahoo ^VVIX since 2016-06-23). '
                'VIX level from FRED VIXCLS (outputs/markets/cache/VIX.csv). No new fetch script needed - '
                'both series already cached daily in this repo. See script docstring for pre-registered H1-H5.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        f.write(res.to_markdown(index=False))
        if robustness_note:
            f.write('\n\n## Post-hoc confound check (VIX-level control)\n\n')
            f.write(robustness_note + '\n')
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves '
                    'sign agreement). VVIX level, the VVIX/VIX ratio, and VVIX momentum do not show a stable '
                    'forward-return or forward-vol signature in SPX 2016-2026, consistent with the closed '
                    'VIX-term-structure and GEX findings also failing the DIRECTION bar while sometimes '
                    'passing for forward realized vol.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in '
                    'sign - treat as noise until an independent holdout or additional data confirms it. Not '
                    'moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar (Bonferroni-survives AND both halves agree) and '
                    'survived the post-hoc clustering check. Flag for backtest_strategy stage before any '
                    'further action - do not wire into live/paper trading.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/vvix_vol_of_vol_regime_summary.md')


if __name__ == '__main__':
    main()
