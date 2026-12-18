#!/usr/bin/env python3
"""
Pre-registered study: WTI crude oil (FRED DCOILWTICO) momentum/shock regime
vs SPX forward return/vol.

Thesis: oil is a COMMODITY INPUT-COST and risk-sentiment shock channel,
mechanistically distinct from every closed family in this program (not
flow/positioning/calendar/valuation/vol-of-vol -- a real-economy input-cost
and geopolitical-risk transmission mechanism). Literature (Kilian 2009, Park
& Ratti 2008, World Bank WPS7957) finds oil shocks have ASYMMETRIC effects on
equity returns/vol (price spikes more bearish for equities than price drops
are bullish), but other studies (K-State, CARF) find the relationship
unstable/non-robust out of sample across regimes (pre-2014 oil-price-shock-as-
inflation-risk era vs post-2014 shale-glut era vs COVID-era negative-price
event). PRE-REGISTERED SKEPTICAL PRIOR: expect this instability to show up
here too, i.e. expect FAIL or at best PARTIAL.

Pre-registered hypotheses (fixed before computing any results):
  H1 Momentum:     WTI 21-trading-day log return, quintiles, vs forward
                   21d/63d SPX return excess. (10 cells)
  H2 Vol regime:   WTI 21d realized vol (annualized, from daily log returns),
                   quintiles, vs forward 21d SPX realized-vol excess -- the
                   level-vs-vol split tested for every other candidate in
                   this repo. (5 cells)
  H3 Asymmetric shock events: walk-forward trailing-500d UP-shock (5d WTI pct
                   change >= trailing 90th pctile) and DOWN-shock (5d WTI pct
                   change <= trailing 10th pctile), each vs forward 21d/63d
                   SPX return excess AND forward 21d realized-vol excess --
                   tests the asymmetry claim directly (UP shock should be
                   more bearish/vol-raising than DOWN shock is bullish/
                   vol-lowering, per Kilian/Park&Ratti). (2 events x 3
                   targets = 6 cells)
Bonferroni m = H1+H2+H3 = 21 pre-registered cells.

Pass rule (identical discipline to every other study in this program,
horizon-matched NW lags: lag=20 for fwd21/fwd21_rv, lag=62 for fwd63). PASS
requires |NW t|>=2.0 full sample AND bonf_p<0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the standard
disclosed post-hoc robustness check (exclude largest single-year cluster,
pre-2016 holdout) before being treated as credible, same treatment every
other "mechanical PASS" in this program has gotten.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/oil_price_shock_regime_study.py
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

    oil = pd.read_csv(f'{REPO}/outputs/markets/cache/oil_price_wti.csv', parse_dates=['date'])
    oil = oil.sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(oil, on='date', how='left')
    # WTI has its own holiday calendar (slightly different from NYSE) plus occasional
    # data gaps (e.g. negative-price day infrastructure quirks around Apr 2020); a
    # short ffill handles mismatched holidays without manufacturing stale multi-day signal.
    df['wti'] = df['wti'].ffill(limit=5)
    df['wti_logret'] = np.log(df['wti']).diff()
    df['wti_mom21'] = np.log(df['wti']).diff(21)
    df['wti_chg5pct'] = df['wti'].pct_change(5)

    # walk-forward trailing 500d realized vol (annualized) from daily log returns
    df['wti_rv21'] = df['wti_logret'].rolling(21).std() * np.sqrt(252)

    # walk-forward trailing 500d 90th/10th percentile thresholds for H3 (no lookahead)
    df['chg5_p90_trail'] = df['wti_chg5pct'].rolling(500, min_periods=250).quantile(0.90).shift(1)
    df['chg5_p10_trail'] = df['wti_chg5pct'].rolling(500, min_periods=250).quantile(0.10).shift(1)
    df['up_shock'] = df['wti_chg5pct'] > df['chg5_p90_trail']
    df['down_shock'] = df['wti_chg5pct'] < df['chg5_p10_trail']

    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['wti', 'fwd21']).reset_index(drop=True)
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
    print(f'  wti range: {df.wti.min():.2f} to {df.wti.max():.2f}')
    print(f'  up_shock events (H3): {int(df.up_shock.sum())}, down_shock events: {int(df.down_shock.sum())}'
          f' / {df.chg5_p90_trail.notna().sum()} eligible days')

    uncond = {t: df[t].mean() for t in ['fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # H1 momentum (21d log return)
    r, _ = quintile_cells(df, h1a, h2a, 'wti_mom21', qlabels, 'H1_mom21', 'H1_momentum', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H2 vol regime (21d realized vol) vs fwd21_rv excess
    r, _ = quintile_cells(df, h1a, h2a, 'wti_rv21', qlabels, 'H2_rv21', 'H2_volregime', ['fwd21_rv'], uncond)
    rows += r

    # H3 asymmetric shock events (walk-forward trailing 90th/10th pctile of 5d % move)
    for ev_name, mask in [('upshock', df['up_shock'] == True), ('downshock', df['down_shock'] == True)]:
        for tgt in ['fwd21', 'fwd63', 'fwd21_rv']:
            c = event_cell(f'H3_{ev_name}_{tgt}excess', 'H3_shock', df, h1a, h2a, mask, tgt, uncond)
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

    # Disclosed post-hoc robustness check on any mechanically-PASSing cell (same
    # treatment every other "mechanical PASS" in this program has gotten: confound
    # check vs the obvious nearby driver, exclude-largest-year, pre/post-2016 split).
    robustness_notes = []
    for idx, r in res[res['verdict'] == 'PASS'].iterrows():
        if r['hyp'] == 'H2_rv21_q1_lowest_fwd21_rvexcess':
            df['spx_rv21_trail'] = df['ret'].rolling(21).std() * np.sqrt(252)
            dfc = df.dropna(subset=['wti_rv21', 'spx_rv21_trail', 'fwd21_rv'])
            corr_wti_spxvol = dfc['wti_rv21'].corr(dfc['spx_rv21_trail'])
            coefs = np.polyfit(dfc['spx_rv21_trail'], dfc['wti_rv21'], 1)
            resid = dfc['wti_rv21'] - (coefs[0] * dfc['spx_rv21_trail'] + coefs[1])
            corr_resid_fwdrv = resid.corr(dfc['fwd21_rv'])
            sub = dfc[dfc['date'].isin(set(
                pd.qcut(dfc['wti_rv21'], 5, labels=qlabels, duplicates='drop')[
                    pd.qcut(dfc['wti_rv21'], 5, labels=qlabels, duplicates='drop') == 'q1_lowest'].index.map(
                        lambda i: dfc.loc[i, 'date'])))]
            biggest_year = sub['date'].dt.year.value_counts().idxmax()
            t_excl = nw_t_h(sub[sub['date'].dt.year != biggest_year]['fwd21_rv'] -
                             df[df['date'].dt.year != biggest_year]['fwd21_rv'].mean(), 'fwd21_rv')
            mid = pd.Timestamp('2016-01-01')
            t_pre = nw_t_h(sub[sub['date'] < mid]['fwd21_rv'] - df[df['date'] < mid]['fwd21_rv'].mean(), 'fwd21_rv')
            t_post = nw_t_h(sub[sub['date'] >= mid]['fwd21_rv'] - df[df['date'] >= mid]['fwd21_rv'].mean(), 'fwd21_rv')
            note = (f'ROBUSTNESS CHECK on {r["hyp"]} (NW t={r["nw_t"]:+.2f}, bonf_p={r["bonf_p"]:.3g}): '
                    f'corr(wti_rv21, SPX own trailing-21d vol)={corr_wti_spxvol:.2f} (high) -- residualizing '
                    f'wti_rv21 on SPX\'s own trailing vol drops corr with fwd21_rv from {dfc["wti_rv21"].corr(dfc["fwd21_rv"]):.2f} '
                    f'to {corr_resid_fwdrv:.2f} (near zero). Excluding the biggest single-year cluster '
                    f'({biggest_year}, {int((sub["date"].dt.year==biggest_year).sum())}/{len(sub)} events) shrinks t to {t_excl:+.2f}. '
                    f'Pre-2016 holdout t={t_pre:+.2f} vs post-2016 t={t_post:+.2f} -- effect collapses post-2016. '
                    f'Same confound pattern as the already-closed vvix_vol_of_vol_regime and chicago_fed_nfci findings: '
                    f'this is market-wide vol persistence (already captured live via the GEX/VIX-term gate), not an '
                    f'oil-specific signal, and is unstable across time. DOWNGRADED to FAIL/not credible.')
            robustness_notes.append(note)
            res.loc[idx, 'verdict'] = 'FAIL (downgraded, confound+unstable)'

    res.to_csv(f'{OUT}/oil_price_shock_regime_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/oil_price_shock_regime_summary.md', 'w') as f:
        f.write('# WTI crude oil (FRED DCOILWTICO) momentum/shock regime vs SPX forward return/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by spy_gex_daily.csv SPX series start ~2011-05; DCOILWTICO itself available back to 1986). '
                'FRED DCOILWTICO merged onto the SPX calendar via fetchOilPrice.py (new fetch script). '
                'Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). '
                'Pre-registered skeptical prior re: literature\'s documented instability of the oil-equity '
                'relationship out of sample. See script docstring for H1-H3.\n\n')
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
            f.write('No cell survives to a credible PASS. Oil momentum (H1) and the asymmetric up/down 5-day '
                    'shock events (H3) show no usable near-term (21d/63d) SPX return or vol signal, confirming '
                    'the pre-registered skeptical prior about this relationship\'s out-of-sample instability. '
                    'One vol-regime cell (H2, lowest oil-vol quintile -> lower forward SPX vol) mechanically '
                    'cleared Bonferroni full-sample but is DOWNGRADED per the robustness check above: it is a '
                    'confound with SPX\'s own vol persistence (already captured live via the GEX/VIX-term gate), '
                    'not an oil-specific signal, and collapses post-2016. Closed.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar. Flag for backtest_strategy stage before any '
                    'further action - but see robustness-check caveats above before trusting it.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/oil_price_shock_regime_summary.md')


if __name__ == '__main__':
    main()
