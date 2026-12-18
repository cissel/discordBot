#!/usr/bin/env python3
"""
Pre-registered study: 10-year TIPS real yield (FRED DFII10) level and
momentum vs SPX forward return/vol.

Thesis: the real yield (nominal 10y minus breakeven inflation) is the rate
that directly discounts long-duration growth-stock cash flows. 2022's
growth-stock selloff is commonly attributed in market commentary to real
yields re-pricing sharply higher (DFII10 went from ~-1.0% to >1.5% over the
year), not to nominal yield level or curve shape. Mechanistically distinct
from the already-closed nominal yield curve shape (10y-2y/10y-3mo slope,
FAIL, yield_curve_inversion_regime) and broad dollar regime (FAIL at
backtest stage, dollar_regime_fx) -- those are curve-shape and FX-flow
channels; this is the discount-rate-level channel specifically.

Pre-registered hypotheses (fixed before computing any results):
  H1 Level:        DFII10 level, quintiles, vs forward 21d/63d SPX return
                   excess. (10 cells)
  H2 Momentum:     DFII10 21-trading-day change (first difference, not pct),
                   quintiles, vs forward 21d/63d SPX return excess -- tests
                   whether FAST real-yield moves (not just level) matter,
                   the "repricing shock" framing from the 2022 narrative.
                   (10 cells)
  H3 Vol regime:   top-quintile (fastest real-yield INCREASE) and bottom-
                   quintile (fastest DECREASE) of the H2 change measure,
                   each vs forward 21d realized vol excess -- the level-vs-
                   vol split tested for every other candidate in this repo.
                   (2 cells)
  H4 Extreme event: DFII10 21d change above its own trailing 90th percentile
                   (rapid real-yield spike event, computed walk-forward with
                   a 500-day trailing window to avoid lookahead) vs forward
                   21d/63d SPX return excess -- the specific "shock" framing
                   distinct from the smooth quintile sort in H2. (2 cells)
Bonferroni m = H1+H2+H3+H4 = 24 pre-registered cells.

Pass rule (identical discipline to every other study in this program,
horizon-matched NW lags per the 2026-10-30 fix: lag=5 for fwd5 n/a here,
lag=20 for fwd21/fwd21_rv, lag=62 for fwd63). PASS requires |NW t|>=2.0 full
sample AND bonf_p<0.10 AND both-halves sign agreement. PARTIAL = clears
|t|>=2.0 but fails Bonferroni or one half disagrees. FAIL otherwise. Any
mechanically-PASSing cell gets the standard disclosed post-hoc robustness
check (exclude largest single-year cluster, pre-2016 holdout) before being
treated as credible, same treatment every other "mechanical PASS" in this
program has gotten (dollar_regime_fx far_below, ads_business_conditions,
insider_transactions, vvix_vol_of_vol).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/real_yield_tips_regime_study.py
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

    ry = pd.read_csv(f'{REPO}/outputs/markets/cache/real_yield.csv', parse_dates=['date'])
    ry = ry.sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(ry, on='date', how='left')
    df['dfii10'] = df['dfii10'].ffill(limit=5)
    df['dfii10_chg21'] = df['dfii10'].diff(21)

    # walk-forward trailing 500d 90th-percentile threshold for the H4 shock event (no lookahead)
    df['chg21_p90_trail'] = df['dfii10_chg21'].rolling(500, min_periods=250).quantile(0.90).shift(1)
    df['shock_event'] = df['dfii10_chg21'] > df['chg21_p90_trail']

    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['dfii10', 'fwd21']).reset_index(drop=True)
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
    print(f'  dfii10 range: {df.dfii10.min():.2f} to {df.dfii10.max():.2f}')
    print(f'  shock events (H4): {int(df.shock_event.sum())}/{df.chg21_p90_trail.notna().sum()} eligible days')

    uncond = {t: df[t].mean() for t in ['fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # H1 level
    r, _ = quintile_cells(df, h1a, h2a, 'dfii10', qlabels, 'H1_level', 'H1_level', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H2 momentum (21d change)
    r, chg_all = quintile_cells(df, h1a, h2a, 'dfii10_chg21', qlabels, 'H2_chg21', 'H2_momentum', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H3 vol regime: top quintile (fast increase) and bottom quintile (fast decrease) vs fwd21_rv
    for q in ['q5_highest', 'q1_lowest']:
        sub = chg_all[chg_all['_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) >= 30:
            rows.append(test_cell(f'H3_vol_{q}_fwd21rv_excess', 'H3_vol',
                                   sub['fwd21_rv'] - uncond['fwd21_rv'],
                                   sub1['fwd21_rv'] - uncond['fwd21_rv'] if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd21_rv'] - uncond['fwd21_rv'] if len(sub2) else pd.Series(dtype=float), 'fwd21_rv'))

    # H4 extreme shock event (walk-forward trailing 90th pctile)
    for tgt in ['fwd21', 'fwd63']:
        c = event_cell(f'H4_shock_event_{tgt}excess', 'H4_shock', df, h1a, h2a, df['shock_event'] == True, tgt, uncond)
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
    res.to_csv(f'{OUT}/real_yield_tips_regime_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/real_yield_tips_regime_summary.md', 'w') as f:
        f.write('# 10-year TIPS real yield (FRED DFII10) level and momentum vs SPX forward return/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by spy_gex_daily.csv SPX series start ~2011-05; DFII10 itself available back to 2003). '
                'FRED DFII10 merged onto the SPX calendar via fetchRealYield.py (new fetch script). '
                'Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). '
                'See script docstring for H1-H4.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        f.write(res.to_markdown(index=False))
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar. The real-yield discount-rate channel does not show '
                    'a usable near-term (21d/63d) SPX return or vol signal in this sample, at the level, '
                    'momentum, vol-regime, or shock-event framings tested.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar. Flag for backtest_strategy stage before any '
                    'further action - but see robustness-check caveats above before trusting it.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/real_yield_tips_regime_summary.md')


if __name__ == '__main__':
    main()
