#!/usr/bin/env python3
"""
Pre-registered study: Treasury yield curve shape (10y-2y, 10y-3mo spreads)
vs SPX forward returns/vol.

Thesis: the yield curve is the most famous recession predictor (inverted
before every US recession since 1955), but the literature is explicitly
SKEPTICAL of its value for NEAR-TERM EQUITY return timing specifically --
distinct from its genuine value as a recession-timing signal. TS Lombard:
"yield curve inversion is more noise than signal for asset class returns,"
average S&P500 level 3/6mo after inversion is roughly unchanged with a wide
range of outcomes; average time from first inversion to recession is
15-18 months, with the S&P often continuing to rally for most of that gap
(it tends to peak only shortly before the recession itself, not at
inversion). Dimensional: 71% chance of a positive 3-year return following
inversion, versus a 77% unconditional base rate -- barely different.
This candidate is included explicitly to CHECK a famous, widely-cited claim
this repo's discipline had not yet verified directly -- pre-registering the
skeptical prior from the literature itself, not a bullish-on-the-signal
prior. Mechanism (rates/monetary-policy-expectations embedded) is distinct
from FX flow (dollar regime, closed) and real-activity surprise (ADS,
closed).

Pre-registered hypotheses (fixed before computing any results, using LONGER
horizons than most other studies in this program since the literature's own
framing is specifically about multi-month-to-year lags, not short-term
reaction):
  H1 10y-2y level:   t10y2y spread, quintiles, vs forward 63d and forward
                     126d SPX return excess. (10 cells)
  H2 10y-3mo level:  t10y3m spread, quintiles, vs forward 63d/126d excess
                     (TS Lombard's literature claim that 3m-10y is the more
                     reliable tenor pair). (10 cells)
  H3 Inversion binary: t10y2y<0 and t10y3m<0 (separately), each vs forward
                     126d SPX return excess -- the classic "is the curve
                     currently inverted" binary test. (2 cells)
  H4 Vol regime:     t10y2y<0 (from H3) vs forward 21d realized vol excess,
                     same level-vs-vol split tested for GEX/VIX-term/dollar-
                     regime/ADS/put-call/insider/factor-rotation elsewhere
                     in this repo. (1 cell)
Bonferroni m = H1+H2+H3+H4 = 23 pre-registered cells.

Pass rule (identical discipline to every other study, horizon-matched NW
lags per the 2026-10-30 fix: lag=62 for fwd63, lag=125 for fwd126, lag=20
for fwd21_rv). PASS requires bonf_p<0.10 AND both-halves sign agreement.
PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half. FAIL otherwise.
Any mechanically-PASSing cell gets the standard disclosed post-hoc
robustness check.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/yield_curve_inversion_regime_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
HORIZON_LAGS = {'fwd63': 62, 'fwd126': 125, 'fwd21_rv': 20}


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

    yc = pd.read_csv(f'{REPO}/outputs/markets/cache/yield_curve.csv', parse_dates=['date'])
    yc = yc.sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(yc, on='date', how='left')
    df['t10y2y'] = df['t10y2y'].ffill(limit=5)
    df['t10y3m'] = df['t10y3m'].ffill(limit=5)

    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd126'] = df['ret'].rolling(126).sum().shift(-126)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['t10y2y', 't10y3m', 'fwd63']).reset_index(drop=True)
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
    print(f'  t10y2y inverted: {int((df.t10y2y<0).sum())}/{len(df)} days ({(df.t10y2y<0).mean():.1%})')
    print(f'  t10y3m inverted: {int((df.t10y3m<0).sum())}/{len(df)} days ({(df.t10y3m<0).mean():.1%})')

    uncond = {t: df[t].mean() for t in ['fwd63', 'fwd126', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    r, _ = quintile_cells(df, h1a, h2a, 't10y2y', qlabels, 'H1_2y10y', 'H1_2y10y_level', ['fwd63', 'fwd126'], uncond)
    rows += r
    r, _ = quintile_cells(df, h1a, h2a, 't10y3m', qlabels, 'H2_3m10y', 'H2_3m10y_level', ['fwd63', 'fwd126'], uncond)
    rows += r

    for col, name in [('t10y2y', 'H3_inverted_2y10y_fwd126excess'), ('t10y3m', 'H3_inverted_3m10y_fwd126excess')]:
        sub = df[df[col] < 0]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]; sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) >= 30:
            rows.append(test_cell(name, 'H3_inversion',
                                   sub['fwd126'] - uncond['fwd126'],
                                   sub1['fwd126'] - uncond['fwd126'] if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd126'] - uncond['fwd126'] if len(sub2) else pd.Series(dtype=float), 'fwd126'))

    sub = df[df['t10y2y'] < 0]
    dates_q = set(sub['date'])
    sub1 = h1a[h1a['date'].isin(dates_q)]; sub2 = h2a[h2a['date'].isin(dates_q)]
    if len(sub) >= 30:
        rows.append(test_cell('H4_inverted2y10y_fwd21rv_excess', 'H4_vol',
                               sub['fwd21_rv'] - uncond['fwd21_rv'],
                               sub1['fwd21_rv'] - uncond['fwd21_rv'] if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd21_rv'] - uncond['fwd21_rv'] if len(sub2) else pd.Series(dtype=float), 'fwd21_rv'))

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
    res.to_csv(f'{OUT}/yield_curve_inversion_regime_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/yield_curve_inversion_regime_summary.md', 'w') as f:
        f.write('# Treasury yield curve shape (10y-2y, 10y-3mo) vs SPX forward returns/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()}. '
                'FRED T10Y2Y/T10Y3M merged onto the SPX calendar. Horizon-matched NW lags applied '
                '(62 for fwd63, 125 for fwd126, 20 for fwd21_rv). Pre-registered with a SKEPTICAL prior '
                '(literature itself finds this weak for near-term equity timing despite its recession-timing '
                'fame). See script docstring for H1-H4.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        f.write(res.to_markdown(index=False))
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar. Confirms the literature\'s own skepticism: the '
                    'yield curve\'s fame as a RECESSION predictor does not translate into a usable near-term '
                    'SPX return or vol signal at the 63d/126d horizons tested here.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar. Flag for backtest_strategy stage before any '
                    'further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/yield_curve_inversion_regime_summary.md')


if __name__ == '__main__':
    main()
