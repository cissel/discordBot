#!/usr/bin/env python3
"""
Pre-registered study: Halloween indicator / "Sell in May" semi-annual
seasonality vs SPX forward returns.

Thesis: Bouman & Jacobsen (2002) and subsequent out-of-sample work (Andrade
et al. 2013, Jacobsen & Zhang 2012) find SPX/global equity returns are
reliably higher during the Nov-Apr "winter" half of the year than the
May-Oct "summer" half -- the most-replicated calendar anomaly in finance
(originally 36/37 countries 1970-1998, confirmed out-of-sample 1998-2012).
BUT modern US-specific evidence is explicitly MIXED: some work finds the
effect weakening/indistinguishable from the (also-contested) January effect
once that is controlled for (Maxwell debate), and a Hansen SPA test found
the "Sell in May" strategy "has never provided a statistically significant
chance for outperforming buy-and-hold" once implementation (an investable
fund) is considered. Financial-press retrospectives (Yahoo Finance, Oct
2026) note the winter/summer gap has nearly vanished in the US over the
last decade (about even the last 10 years, summer outperforming 5 of 10).
This is a DIFFERENT FREQUENCY/mechanism from calendar_effects.py's already-
closed family (TOM/preFOMC/FOMC/OpExFri/OpExWeek/CPI/NFP/Mon-Fri are all
weekly/monthly microstructure-cycle effects; this is a semi-annual
seasonal regime) -- never tested in this repo. Zero new data engineering:
uses the SPX price series already cached in spy_gex_daily.csv.

Pre-registered hypotheses (fixed before computing any results):
  H1 Winter/summer regime, fwd21:  "in winter window" (Nov1-Apr30) indicator
                     vs forward 21d SPX return excess over unconditional
                     mean; complementary "in summer window" cell. (2 cells)
  H2 Winter/summer regime, fwd63:  same construction, forward 63d (~1
                     quarter) excess. (2 cells)
  H3 Month-of-year:  each calendar month (Jan-Dec) vs forward 21d excess --
                     controls for the literature's "is this really just the
                     January effect" confound by checking whether any single
                     month, not the 6-month blocks, is doing the work. (12
                     cells)
Bonferroni m = H1+H2+H3 = 16 pre-registered cells.

Supplementary (disclosed, NOT part of the Bonferroni/pass-bar count --
reported for context since it is the literature's own classic test form):
  Non-overlapping discrete 6-month period returns (the original
  Bouman-Jacobsen test form) -- mean winter-period cumulative return vs mean
  summer-period cumulative return, simple (non-NW) t-test since periods are
  non-overlapping and roughly independent.

Pass rule (identical discipline to every other study in this repo): Newey-
West (Bartlett, 5 lags) |t| >= 2.0 full sample AND same sign both
chronological halves. Bonferroni m=16. PASS requires bonf_p<0.10 AND both-
halves agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the standard
disclosed post-hoc robustness check (exclude single highest-event-count
year; late-period holdout).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/halloween_sell_in_may_seasonality_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
NW_LAGS = 5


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
    spx['fwd21'] = spx['ret'].rolling(21).sum().shift(-21)
    spx['fwd63'] = spx['ret'].rolling(63).sum().shift(-63)
    spx['month'] = spx['date'].dt.month
    spx['winter'] = spx['month'].isin([11, 12, 1, 2, 3, 4])
    spx['summer'] = ~spx['winter']
    # discrete 6-month period id for the supplementary non-overlapping test:
    # a "winter period" starting each Nov1, a "summer period" starting each May1
    def period_id(d):
        y, m = d.year, d.month
        if m >= 11:
            return f'W{y}'
        elif m <= 4:
            return f'W{y-1}'
        else:
            return f'S{y}'
    spx['period'] = spx['date'].apply(period_id)
    spx = spx.dropna(subset=['fwd21']).reset_index(drop=True)
    return spx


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


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')

    rows = []
    uncond21 = df['fwd21'].mean()
    uncond63 = df['fwd63'].mean()

    # H1: winter/summer indicator vs fwd21
    for flagcol, name in [('winter', 'H1_winter_fwd21excess'), ('summer', 'H1_summer_fwd21excess')]:
        sub = df[df[flagcol]]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        rows.append(test_cell(name, 'H1_regime_fwd21', sub['fwd21'] - uncond21,
                               sub1['fwd21'] - uncond21 if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd21'] - uncond21 if len(sub2) else pd.Series(dtype=float)))

    # H2: winter/summer indicator vs fwd63
    for flagcol, name in [('winter', 'H2_winter_fwd63excess'), ('summer', 'H2_summer_fwd63excess')]:
        sub = df.dropna(subset=['fwd63'])
        sub = sub[sub[flagcol]]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q) & h1a['fwd63'].notna()]
        sub2 = h2a[h2a['date'].isin(dates_q) & h2a['fwd63'].notna()]
        rows.append(test_cell(name, 'H2_regime_fwd63', sub['fwd63'] - uncond63,
                               sub1['fwd63'] - uncond63 if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd63'] - uncond63 if len(sub2) else pd.Series(dtype=float)))

    # H3: month-of-year vs fwd21
    month_names = {1: 'Jan', 2: 'Feb', 3: 'Mar', 4: 'Apr', 5: 'May', 6: 'Jun',
                   7: 'Jul', 8: 'Aug', 9: 'Sep', 10: 'Oct', 11: 'Nov', 12: 'Dec'}
    for mnum, mname in month_names.items():
        sub = df[df['month'] == mnum]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'H3_month{mnum:02d}_{mname}_fwd21excess', 'H3_monthofyear',
                               sub['fwd21'] - uncond21,
                               sub1['fwd21'] - uncond21 if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd21'] - uncond21 if len(sub2) else pd.Series(dtype=float)))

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

    # post-hoc robustness on mechanical PASSes
    robust_notes = []
    for ridx in res.index[res['verdict'] == 'PASS'].tolist():
        hyp = res.loc[ridx, 'hyp']
        if hyp.startswith('H1_winter'):
            sub = df[df['winter']]; tgt, unc = 'fwd21', uncond21
        elif hyp.startswith('H1_summer'):
            sub = df[df['summer']]; tgt, unc = 'fwd21', uncond21
        elif hyp.startswith('H2_winter'):
            sub = df.dropna(subset=['fwd63']); sub = sub[sub['winter']]; tgt, unc = 'fwd63', uncond63
        elif hyp.startswith('H2_summer'):
            sub = df.dropna(subset=['fwd63']); sub = sub[sub['summer']]; tgt, unc = 'fwd63', uncond63
        elif hyp.startswith('H3_month'):
            mnum = int(hyp.split('H3_month')[1][:2])
            sub = df[df['month'] == mnum]; tgt, unc = 'fwd21', uncond21
        else:
            continue
        by_year = sub['date'].dt.year.value_counts().sort_index().to_dict()
        biggest_year = max(by_year, key=by_year.get) if by_year else None
        excl_big = sub[sub['date'].dt.year != biggest_year]
        t_excl = nw_t(excl_big[tgt] - unc)
        cutoff = df['date'].quantile(0.80)
        late = sub[sub['date'] >= cutoff]
        t_late = nw_t(late[tgt] - unc) if len(late) >= 15 else np.nan
        frac_big = 1.0 - (len(excl_big) / len(sub) if len(sub) else 1.0)
        fragile = (pd.notna(t_excl) and abs(t_excl) < 2.0) or (pd.notna(t_late) and abs(t_late) < 2.0)
        robust_notes.append(dict(hyp=hyp, by_year=by_year, biggest_year=biggest_year, frac_biggest_year=frac_big,
                                  n_excl=len(excl_big), t_excl_biggest_year=t_excl,
                                  n_late=len(late), t_late=t_late, fragile=fragile))
        if fragile:
            res.loc[ridx, 'verdict'] = 'FAIL (fragile to single-year exclusion / weak late-period holdout, not credible)'

    res.to_csv(f'{OUT}/halloween_sell_in_may_seasonality_results.csv', index=False)

    # Supplementary: classic non-overlapping discrete-period test (not in Bonferroni)
    per = df.groupby('period').agg(ret=('ret', lambda x: (1 + x).prod() - 1),
                                    date=('date', 'min')).reset_index()
    per['kind'] = per['period'].str[0]
    winter_p = per[per['kind'] == 'W']['ret']
    summer_p = per[per['kind'] == 'S']['ret']
    tstat, pval = sstats.ttest_ind(winter_p, summer_p, equal_var=False) if len(winter_p) > 1 and len(summer_p) > 1 else (np.nan, np.nan)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/halloween_sell_in_may_seasonality_summary.md', 'w') as f:
        f.write('# Halloween indicator / Sell-in-May seasonality vs SPX forward returns\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(repo standard SPX series, spy_gex_daily.csv -- no new data fetch needed). '
                'See script docstring for pre-registered H1-H3.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        f.write(res.to_markdown(index=False))
        if robust_notes:
            f.write('\n\n## Post-hoc robustness checks (disclosed, not pre-registered)\n\n')
            for rn in robust_notes:
                f.write(f'**{rn["hyp"]}**: event-days by year = {rn["by_year"]}. '
                        f'Biggest single year = {rn["biggest_year"]} ({rn["frac_biggest_year"]*100:.0f}% of '
                        f'event-days). Excluding that year: n={rn["n_excl"]}, NW t={rn["t_excl_biggest_year"]:+.2f}. '
                        f'Late-period (last 20%) holdout: n={rn["n_late"]}, NW t={rn["t_late"]:+.2f}. '
                        f'{"FRAGILE - downgraded to FAIL/not credible." if rn["fragile"] else "Robust to both checks."}\n\n')
        f.write('\n\n## Supplementary: classic non-overlapping discrete-period test (Bouman-Jacobsen form, '
                'NOT in Bonferroni count -- disclosed for literature comparability only)\n\n')
        f.write(f'Winter periods (n={len(winter_p)}): mean cumulative return {winter_p.mean():+.2%}. '
                f'Summer periods (n={len(summer_p)}): mean cumulative return {summer_p.mean():+.2%}. '
                f'Welch t-test: t={tstat:+.2f}, p={pval:.3f}.\n')
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar. Neither the winter/summer 6-month regime nor any '
                    'individual calendar month shows a stable forward-return signature in SPX over this sample, '
                    'consistent with the modern-era literature finding the Halloween effect has weakened/'
                    'disappeared in the US specifically (even as it persists in the broader multi-country panel).\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar and survives post-hoc robustness checks. Flag for '
                    'backtest_strategy stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nSupplementary non-overlapping test: winter mean {winter_p.mean():+.2%} (n={len(winter_p)}), '
          f'summer mean {summer_p.mean():+.2%} (n={len(summer_p)}), Welch t={tstat:+.2f} p={pval:.3f}')
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/halloween_sell_in_may_seasonality_summary.md')


if __name__ == '__main__':
    main()
