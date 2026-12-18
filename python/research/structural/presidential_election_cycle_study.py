#!/usr/bin/env python3
"""
Pre-registered study: US Presidential Election Cycle (Hirsch / Stock Trader's
Almanac) effect on SPX daily returns and realized volatility.

Thesis (queue id=presidential_election_cycle): the classic 4-year cycle
theory claims US equity returns differ systematically by year-in-term:
  Year 1 (post-election, e.g. 2013, 2017, 2021, 2025)  -- historically WEAKEST
  Year 2 (midterm,       e.g. 2014, 2018, 2022, 2026)  -- weak
  Year 3 (pre-election,  e.g. 2011(*), 2015, 2019, 2023) -- historically STRONGEST
  Year 4 (election year, e.g. 2012, 2016, 2020, 2024)  -- above-average
(*) spy_gex_daily.csv starts 2011-05, a partial pre-election year.

This is the ONLY 4-year-cycle hypothesis in the whole research program -
every other calendar family tested here (TOM, FOMC, OpEx, CPI, NFP,
Halloween/6-month, triple-witching, June-reconstitution) runs at daily,
weekly, monthly, or semi-annual frequency. SKEPTICAL PRIOR PRE-REGISTERED
UP FRONT: this is a heavily-mined calendar anomaly (same genre as
Halloween/Sell-in-May, which passed a hypothesis-stage cell but FAILED at
the backtest stage here on worst-month risk) and modern out-of-sample tests
of the election cycle are themselves mixed/weak in the literature. With
SPX data covering only ~2011-2026 (four election cycles, one partial), this
test is also explicitly underpowered at the CYCLE level (n=4 cycles) even
though daily-return n within each year-type bucket is large (~700-1000
days) - noted up front per the n-at-the-right-level discipline this repo
has enforced since the COT/margin-debt/TFF studies.

Year-in-term classification by calendar year y: y%4==0 -> Year4 (election),
y%4==1 -> Year1 (post-election), y%4==2 -> Year2 (midterm), y%4==3 -> Year3
(pre-election). Verified: 2012%4=0 (election, correct), 2016/2020/2024 all
%4==0 (correct), 2011%4=3 (pre-election year ahead of 2012 election,
correct).

Pre-registered hypotheses, 12 cells (daily SPX close-to-close returns and
squared returns as the vol proxy, vs the full-sample unconditional mean):
  H1  Year1 (post-election) ret_excess, vol_excess         (2 cells)
  H2  Year2 (midterm)       ret_excess, vol_excess         (2 cells)
  H3  Year3 (pre-election)  ret_excess, vol_excess         (2 cells)
  H4  Year4 (election year) ret_excess, vol_excess         (2 cells)
  H5  Year3 vs Year1 DIRECT comparison (Hirsch's strongest vs weakest year),
      ret_diff, vol_diff                                   (2 cells)
  H6  SecondHalf-of-term (Year3+Year4) vs FirstHalf-of-term (Year1+Year2)
      DIRECT comparison, ret_diff, vol_diff                (2 cells)

Newey-West t-stat (Bartlett kernel, lag=5, same convention as
calendar_effects.py / russell_june_reconstitution_study.py for same-day-type
daily-return cells with no forward-looking overlap). Full sample +
chronological half-split (date-based, same as every other calendar study in
this repo) requiring same sign in both halves. Bonferroni m=12. PASS
requires |NW t| >= 2.0 full sample, bonf_p < 0.10, AND same sign in both
halves. PARTIAL = clears |t| but fails Bonferroni or one half disagrees.
FAIL otherwise. Any PASS gets a by-cycle robustness check (does the effect
hold excluding any single cycle) given the explicit n=4-cycles power
caveat above.

Data: SPX price level, outputs/markets/cache/spy_gex_daily.csv (2011-05+,
same source every other calendar-flag study in this repo uses). Zero new
data engineering - year-in-term is pure calendar arithmetic.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/presidential_election_cycle_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
LAGS = 5


def nw_t(x, lags=LAGS):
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
    px = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    px = px[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    px['ret'] = px['price'].pct_change()
    px = px.dropna(subset=['ret']).reset_index(drop=True)
    return px


def year_type(y):
    """y%4==0 -> 4 (election year); 1 -> 1 (post-election); 2 -> 2 (midterm);
    3 -> 3 (pre-election). Matches 2012/2016/2020/2024 as election years."""
    m = y % 4
    return {0: 4, 1: 1, 2: 2, 3: 3}[m]


def build_flags(df):
    df = df.copy()
    yt = df['date'].dt.year.apply(year_type)
    df['YearType'] = yt
    df['Year1_Post'] = yt == 1
    df['Year2_Mid'] = yt == 2
    df['Year3_Pre'] = yt == 3
    df['Year4_Election'] = yt == 4
    df['SecondHalfTerm'] = yt.isin([3, 4])
    df['FirstHalfTerm'] = yt.isin([1, 2])
    return df


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_metric(name, metric, series_full, series_h1, series_h2, lags=LAGS):
    t_full = nw_t(series_full, lags=lags)
    t1 = nw_t(series_h1, lags=lags)
    t2 = nw_t(series_h2, lags=lags)
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())
                  if len(series_h1) >= 10 and len(series_h2) >= 10 else False)
    return dict(hyp=name, metric=metric, n=len(series_full),
                mean=float(series_full.mean()) if len(series_full) else np.nan, nw_t=t_full,
                mean_H1=float(series_h1.mean()) if len(series_h1) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def by_cycle_check(df, flag_col, metric_col, uncond):
    """Robustness: does the mean excess hold excluding any single cycle's
    occurrences of this year-type? (n=4 cycles max, flagged as a power
    caveat up front - this is a sanity check, not a formal test.)"""
    sub = df[df[flag_col]]
    # Group calendar years into 4y election cycles aligned to election years
    # (multiples of 4: 2012, 2016, 2020, 2024, ...) so each group is exactly
    # one {election, post-election, midterm, pre-election} cycle.
    cyc_id = (sub['date'].dt.year - 2012) // 4
    cycles = sorted(set(cyc_id))
    out = []
    for cyc_start_group in cycles:
        excl = sub[cyc_id != cyc_start_group]
        if len(excl) < 10:
            continue
        t = nw_t(excl[metric_col] - uncond)
        out.append({'excluded_group': int(cyc_start_group), 'n_remaining': len(excl), 'nw_t_excl': t})
    return out


def main():
    df = load()
    df = build_flags(df)
    df['ret_sq'] = df['ret'] ** 2
    uncond_ret = df['ret'].mean()
    uncond_retsq = df['ret_sq'].mean()
    h1a, h2a = half_split(df)

    rows = []

    def add(flag, label):
        sub, s1, s2 = df[df[flag]], h1a[h1a[flag]], h2a[h2a[flag]]
        rows.append(test_metric(f'{label}_ret_excess', 'ret_excess',
                    sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
        rows.append(test_metric(f'{label}_vol_excess', 'vol_excess',
                    sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    add('Year1_Post', 'H1_Year1Post')
    add('Year2_Mid', 'H2_Year2Mid')
    add('Year3_Pre', 'H3_Year3Pre')
    add('Year4_Election', 'H4_Year4Election')

    # H5: Year3(pre-election, Hirsch's strongest) vs Year1(post-election, weakest) direct comparison
    y1_mean_ret = df.loc[df['Year1_Post'], 'ret'].mean()
    y1_mean_retsq = df.loc[df['Year1_Post'], 'ret_sq'].mean()
    sub, s1, s2 = df[df['Year3_Pre']], h1a[h1a['Year3_Pre']], h2a[h2a['Year3_Pre']]
    rows.append(test_metric('H5_Year3PreVsYear1Post_ret', 'ret_diff',
                sub['ret'] - y1_mean_ret, s1['ret'] - y1_mean_ret, s2['ret'] - y1_mean_ret))
    rows.append(test_metric('H5_Year3PreVsYear1Post_vol', 'vol_diff',
                sub['ret_sq'] - y1_mean_retsq, s1['ret_sq'] - y1_mean_retsq, s2['ret_sq'] - y1_mean_retsq))

    # H6: SecondHalfTerm (Year3+Year4) vs FirstHalfTerm (Year1+Year2) direct comparison
    fh_mean_ret = df.loc[df['FirstHalfTerm'], 'ret'].mean()
    fh_mean_retsq = df.loc[df['FirstHalfTerm'], 'ret_sq'].mean()
    sub, s1, s2 = df[df['SecondHalfTerm']], h1a[h1a['SecondHalfTerm']], h2a[h2a['SecondHalfTerm']]
    rows.append(test_metric('H6_SecondHalfVsFirstHalfTerm_ret', 'ret_diff',
                sub['ret'] - fh_mean_ret, s1['ret'] - fh_mean_ret, s2['ret'] - fh_mean_ret))
    rows.append(test_metric('H6_SecondHalfVsFirstHalfTerm_vol', 'vol_diff',
                sub['ret_sq'] - fh_mean_retsq, s1['ret_sq'] - fh_mean_retsq, s2['ret_sq'] - fh_mean_retsq))

    res = pd.DataFrame(rows)
    m = int(res['nw_t'].notna().sum())
    res['raw_p'] = res['nw_t'].apply(lambda t: 2 * (1 - sstats.norm.cdf(abs(t))) if pd.notna(t) else np.nan)
    res['bonf_p'] = (res['raw_p'] * m).clip(upper=1.0)

    def verdict(r):
        if pd.isna(r['nw_t']):
            return 'FAIL'
        if r['bonf_p'] < 0.10 and r['sign_agree']:
            return 'PASS'
        if abs(r['nw_t']) >= 2.0 and r['sign_agree']:
            return 'PARTIAL (fails Bonferroni m=%d)' % m
        if abs(r['nw_t']) >= 2.0 and not r['sign_agree']:
            return 'PARTIAL (half-split sign disagrees)'
        return 'FAIL'

    res['verdict'] = res.apply(verdict, axis=1)
    res.to_csv(f'{OUT}/presidential_election_cycle_results.csv', index=False)

    n_pass = (res['verdict'] == 'PASS').sum()
    n_partial = res['verdict'].str.startswith('PARTIAL').sum()
    n_fail = (res['verdict'] == 'FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    flag_cols = {'H1_Year1Post_ret_excess': ('Year1_Post', 'ret', uncond_ret),
                 'H1_Year1Post_vol_excess': ('Year1_Post', 'ret_sq', uncond_retsq),
                 'H2_Year2Mid_ret_excess': ('Year2_Mid', 'ret', uncond_ret),
                 'H2_Year2Mid_vol_excess': ('Year2_Mid', 'ret_sq', uncond_retsq),
                 'H3_Year3Pre_ret_excess': ('Year3_Pre', 'ret', uncond_ret),
                 'H3_Year3Pre_vol_excess': ('Year3_Pre', 'ret_sq', uncond_retsq),
                 'H4_Year4Election_ret_excess': ('Year4_Election', 'ret', uncond_ret),
                 'H4_Year4Election_vol_excess': ('Year4_Election', 'ret_sq', uncond_retsq),
                 'H5_Year3PreVsYear1Post_ret': ('Year3_Pre', 'ret', y1_mean_ret),
                 'H5_Year3PreVsYear1Post_vol': ('Year3_Pre', 'ret_sq', y1_mean_retsq),
                 'H6_SecondHalfVsFirstHalfTerm_ret': ('SecondHalfTerm', 'ret', fh_mean_ret),
                 'H6_SecondHalfVsFirstHalfTerm_vol': ('SecondHalfTerm', 'ret_sq', fh_mean_retsq)}
    cycle_checks = {}
    for hyp in res.loc[res['verdict'] == 'PASS', 'hyp']:
        if hyp in flag_cols:
            fcol, mcol, uncond = flag_cols[hyp]
            cycle_checks[hyp] = by_cycle_check(df, fcol, mcol, uncond)

    counts = {c: int(df[c].sum()) for c in
              ['Year1_Post', 'Year2_Mid', 'Year3_Pre', 'Year4_Election', 'FirstHalfTerm', 'SecondHalfTerm']}
    n_cycles = len(set((df['date'].dt.year - 2012) // 4))
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/presidential_election_cycle_summary.md', 'w') as f:
        f.write('# US Presidential Election Cycle (Hirsch) effect on SPX\n\n')
        f.write(f'n={len(df)} trading days {df["date"].min().date()} to {df["date"].max().date()} (SPX). ')
        f.write(f'Covers ~{n_cycles} 4-year election cycles (one partial, 2011 only from May). ')
        f.write('SKEPTICAL PRIOR pre-registered: heavily-mined calendar anomaly, explicitly '
                'underpowered at the cycle level (n~4 cycles) even with large daily-n per bucket.\n\n')
        f.write('Year-type day counts: ' + ', '.join(f'{k}={v}' for k, v in counts.items()) + '\n\n')
        f.write(f'Bonferroni m={m}. Overall verdict: **{overall}**\n\n')
        f.write('| Hyp | Metric | n | mean | NW t | bonf_p | sign_agree | verdict |\n')
        f.write('|---|---|---|---|---|---|---|---|\n')
        for _, r in res.iterrows():
            f.write(f"| {r['hyp']} | {r['metric']} | {r['n']} | {r['mean']:.6f} | {r['nw_t']:.2f} | "
                    f"{r['bonf_p']:.3f} | {r['sign_agree']} | {r['verdict']} |\n")
        f.write(f"\nBest cell by |NW t|: {best['hyp']} ({best['metric']}), NW t={best['nw_t']:.2f}, "
                 f"bonf_p={best['bonf_p']:.3f}, n={best['n']}\n\n")
        f.write(f'Cells: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL (of {len(res)} total).\n\n')
        if cycle_checks:
            f.write('## By-cycle exclusion robustness check (PASS cells only)\n\n')
            for hyp, checks in cycle_checks.items():
                f.write(f'- {hyp}: {checks}\n')
        else:
            f.write('No cell cleared PASS, so no by-cycle robustness check was run.\n')

    print(f'Bonferroni m={m}')
    print(res[['hyp', 'metric', 'n', 'mean', 'nw_t', 'bonf_p', 'sign_agree', 'verdict']].to_string(index=False))
    print('Overall: %s (%d PASS, %d PARTIAL, %d FAIL)' % (overall, n_pass, n_partial, n_fail))
    print('Year-type counts:', counts)
    print('Cycles covered:', n_cycles)


if __name__ == '__main__':
    main()
