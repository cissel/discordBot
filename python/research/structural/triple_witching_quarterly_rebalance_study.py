#!/usr/bin/env python3
"""
Pre-registered study: quarterly triple/quad-witching Friday effect on SPX,
isolated from the pooled monthly OpEx flag already tested in calendar_effects.py.

Thesis (queue id=triple_witching_quarterly_rebalance): calendar_effects.py
tested OpExFri/OpExWeek pooled across all 12 months and found FAIL (0/12
effects passed in that study). That pooled test cannot distinguish the 4
quarterly "triple/quad witching" Fridays (3rd Friday of Mar/Jun/Sep/Dec, when
stock index futures, stock index options AND individual stock options all
expire simultaneously, PLUS S&P index reconstitution and quarter-end fund
rebalancing all land on the same day) from the other 8 "plain" monthly
equity-option-expiration Fridays (no futures/index expiration, no
reconstitution). Literature (Bookmap 2026, TradersMagazine) documents
close-auction volume 5-10x normal on quarterly witching days and a
small-sample (n~24) claim of median return -0.36% vs +0.10% on regular days -
exactly the kind of widely-repeated claim this repo's discipline should check
directly, with a genuinely distinct (quarter-filtered) event definition from
the already-closed pooled calendar_effects.py test.

Flags (fixed before computing any results):
  TripleWitchFri    3rd Friday of Mar/Jun/Sep/Dec (or trading day before if
                    holiday) - quarterly index/futures/options settlement +
                    reconstitution + rebalance day.
  RegularOpExFri    3rd Friday of the other 8 months - plain monthly equity
                    option expiration only, the natural control group.
  PreTripleWitch    trading day immediately before TripleWitchFri.
  PostTripleWitch   trading day immediately after TripleWitchFri.
  TripleWitchWeek   Mon-Fri calendar week containing TripleWitchFri.
  RegularOpExWeek   Mon-Fri calendar week containing RegularOpExFri.

Pre-registered hypotheses, 12 cells:
  H1  TripleWitchFri same-day return/vol excess vs the full-sample
      unconditional mean (2 cells: ret_excess, vol_excess)
  H2  RegularOpExFri same-day return/vol excess vs the full-sample
      unconditional mean - control group, same framing (2 cells)
  H3  TripleWitchFri vs RegularOpExFri DIRECT comparison (TripleWitchFri
      return/vol minus the RegularOpExFri group mean) - the literature's own
      framing and the test that actually isolates quarterly-specific flow
      from "any OpEx Friday" (2 cells)
  H4  PreTripleWitch same-day return/vol excess vs unconditional (2 cells)
  H5  PostTripleWitch same-day return/vol excess vs unconditional (2 cells)
  H6  TripleWitchWeek vs RegularOpExWeek direct comparison, return/vol
      (2 cells)

Thesis direction: TripleWitchFri/TripleWitchWeek should show weaker/more
negative mean return and/or higher realized vol than RegularOpExFri/Week and
than the unconditional baseline, per the literature's claim.

Newey-West t-stat (Bartlett kernel), lags=5 for all cells (single-day event
flags and a 5-trading-day week window; no multi-day FORWARD-return overlap
here since every cell uses same-day realized returns, so the 2026-10-30
Hodrick horizon-matched-lag fix does not apply - that fix is specifically for
forward-looking horizons sampled daily, not same-day event-day returns).
Full sample + chronological half-split (same sign required in both halves).
Bonferroni m=12. PASS requires |NW t| >= 2.0 full sample, bonf_p < 0.10, AND
same sign in both halves. PARTIAL = clears |t| but fails Bonferroni or one
half disagrees. FAIL otherwise. Any PASS gets a pre-2016 vs 2016+ holdout
check per standing discipline.

Data: SPX price level, outputs/markets/cache/spy_gex_daily.csv (2011-05+,
same source calendar_effects.py and buyback_blackout_seasonality_study.py
use). Zero new data engineering.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/triple_witching_quarterly_rebalance_study.py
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


def opex_dates(trading_days):
    """3rd Friday of each month; if not a trading day, the trading day before.
    Same logic as calendar_effects.py's opex_dates()."""
    td = pd.DatetimeIndex(trading_days)
    out = []
    months = pd.period_range(td.min().to_period('M'), td.max().to_period('M'), freq='M')
    for m in months:
        first = m.to_timestamp()
        offset = (4 - first.weekday()) % 7
        third_fri = first + pd.Timedelta(days=offset + 14)
        if third_fri in td:
            out.append(third_fri)
        else:
            prior = td[td < third_fri]
            if len(prior):
                out.append(prior[-1])
    return pd.DatetimeIndex(out)


def build_flags(df):
    td = pd.DatetimeIndex(df['date'])
    pos = pd.Series(np.arange(len(td)), index=td)
    n = len(td)

    ox = opex_dates(td)
    quarterly_months = {3, 6, 9, 12}
    is_quarterly = ox.month.isin(quarterly_months)
    tw_fri = ox[is_quarterly]
    reg_fri = ox[~is_quarterly]

    twf = np.zeros(n, bool)
    twf[pos[tw_fri].values] = True
    rof = np.zeros(n, bool)
    rof[pos[reg_fri].values] = True

    pre = np.zeros(n, bool)
    idx = pos[tw_fri].values - 1
    pre[idx[idx >= 0]] = True
    post = np.zeros(n, bool)
    idx2 = pos[tw_fri].values + 1
    post[idx2[idx2 < n]] = True

    week = td.to_period('W-FRI')
    tw_weeks = set(pd.DatetimeIndex(tw_fri).to_period('W-FRI'))
    reg_weeks = set(pd.DatetimeIndex(reg_fri).to_period('W-FRI'))

    df = df.copy()
    df['TripleWitchFri'] = twf
    df['RegularOpExFri'] = rof
    df['PreTripleWitch'] = pre
    df['PostTripleWitch'] = post
    df['TripleWitchWeek'] = np.array([w in tw_weeks for w in week])
    df['RegularOpExWeek'] = np.array([w in reg_weeks for w in week])
    return df, tw_fri, reg_fri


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


def holdout_check(df, flag_col, metric_col, uncond):
    pre = df[(df['date'] < '2016-01-01') & df[flag_col]]
    post = df[(df['date'] >= '2016-01-01') & df[flag_col]]
    if len(pre) < 15 or len(post) < 15:
        return dict(hyp=flag_col, metric=metric_col, note='insufficient n for holdout split',
                     n_pre2016=len(pre), n_2016plus=len(post))
    t_pre = nw_t(pre[metric_col] - uncond, lags=LAGS)
    t_post = nw_t(post[metric_col] - uncond, lags=LAGS)
    sign_agree = np.sign(pre[metric_col].mean() - uncond) == np.sign(post[metric_col].mean() - uncond)
    return dict(hyp=flag_col, metric=metric_col, n_pre2016=len(pre), n_2016plus=len(post),
                t_pre2016=t_pre, t_2016plus=t_post, sign_agree_holdout=bool(sign_agree))


def main():
    df = load()
    df, tw_fri, reg_fri = build_flags(df)
    df['ret_sq'] = df['ret'] ** 2
    uncond_ret = df['ret'].mean()
    uncond_retsq = df['ret_sq'].mean()
    h1a, h2a = half_split(df)

    rows = []

    # H1: TripleWitchFri vs unconditional
    sub, s1, s2 = df[df['TripleWitchFri']], h1a[h1a['TripleWitchFri']], h2a[h2a['TripleWitchFri']]
    rows.append(test_metric('H1_TripleWitchFri_ret_excess', 'ret_excess',
                sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
    rows.append(test_metric('H1_TripleWitchFri_vol_excess', 'vol_excess',
                sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    # H2: RegularOpExFri vs unconditional (control)
    sub, s1, s2 = df[df['RegularOpExFri']], h1a[h1a['RegularOpExFri']], h2a[h2a['RegularOpExFri']]
    rows.append(test_metric('H2_RegularOpExFri_ret_excess', 'ret_excess',
                sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
    rows.append(test_metric('H2_RegularOpExFri_vol_excess', 'vol_excess',
                sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    # H3: TripleWitchFri vs RegularOpExFri direct comparison (the literature's own framing)
    reg_mean_ret = df.loc[df['RegularOpExFri'], 'ret'].mean()
    reg_mean_retsq = df.loc[df['RegularOpExFri'], 'ret_sq'].mean()
    sub, s1, s2 = df[df['TripleWitchFri']], h1a[h1a['TripleWitchFri']], h2a[h2a['TripleWitchFri']]
    rows.append(test_metric('H3_TripleWitchFri_vs_RegularOpExFri_ret', 'ret_diff',
                sub['ret'] - reg_mean_ret, s1['ret'] - reg_mean_ret, s2['ret'] - reg_mean_ret))
    rows.append(test_metric('H3_TripleWitchFri_vs_RegularOpExFri_vol', 'vol_diff',
                sub['ret_sq'] - reg_mean_retsq, s1['ret_sq'] - reg_mean_retsq, s2['ret_sq'] - reg_mean_retsq))

    # H4: PreTripleWitch vs unconditional
    sub, s1, s2 = df[df['PreTripleWitch']], h1a[h1a['PreTripleWitch']], h2a[h2a['PreTripleWitch']]
    rows.append(test_metric('H4_PreTripleWitch_ret_excess', 'ret_excess',
                sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
    rows.append(test_metric('H4_PreTripleWitch_vol_excess', 'vol_excess',
                sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    # H5: PostTripleWitch vs unconditional
    sub, s1, s2 = df[df['PostTripleWitch']], h1a[h1a['PostTripleWitch']], h2a[h2a['PostTripleWitch']]
    rows.append(test_metric('H5_PostTripleWitch_ret_excess', 'ret_excess',
                sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
    rows.append(test_metric('H5_PostTripleWitch_vol_excess', 'vol_excess',
                sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    # H6: TripleWitchWeek vs RegularOpExWeek direct comparison
    reg_week_mean_ret = df.loc[df['RegularOpExWeek'], 'ret'].mean()
    reg_week_mean_retsq = df.loc[df['RegularOpExWeek'], 'ret_sq'].mean()
    sub, s1, s2 = df[df['TripleWitchWeek']], h1a[h1a['TripleWitchWeek']], h2a[h2a['TripleWitchWeek']]
    rows.append(test_metric('H6_TripleWitchWeek_vs_RegularOpExWeek_ret', 'ret_diff',
                sub['ret'] - reg_week_mean_ret, s1['ret'] - reg_week_mean_ret, s2['ret'] - reg_week_mean_ret))
    rows.append(test_metric('H6_TripleWitchWeek_vs_RegularOpExWeek_vol', 'vol_diff',
                sub['ret_sq'] - reg_week_mean_retsq, s1['ret_sq'] - reg_week_mean_retsq,
                s2['ret_sq'] - reg_week_mean_retsq))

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
    res.to_csv(f'{OUT}/triple_witching_quarterly_rebalance_results.csv', index=False)

    n_pass = (res['verdict'] == 'PASS').sum()
    n_partial = res['verdict'].str.startswith('PARTIAL').sum()
    n_fail = (res['verdict'] == 'FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    holdouts = []
    flag_cols = {'H1_TripleWitchFri_ret_excess': ('TripleWitchFri', 'ret', uncond_ret),
                 'H1_TripleWitchFri_vol_excess': ('TripleWitchFri', 'ret_sq', uncond_retsq),
                 'H2_RegularOpExFri_ret_excess': ('RegularOpExFri', 'ret', uncond_ret),
                 'H2_RegularOpExFri_vol_excess': ('RegularOpExFri', 'ret_sq', uncond_retsq),
                 'H3_TripleWitchFri_vs_RegularOpExFri_ret': ('TripleWitchFri', 'ret', reg_mean_ret),
                 'H3_TripleWitchFri_vs_RegularOpExFri_vol': ('TripleWitchFri', 'ret_sq', reg_mean_retsq),
                 'H4_PreTripleWitch_ret_excess': ('PreTripleWitch', 'ret', uncond_ret),
                 'H4_PreTripleWitch_vol_excess': ('PreTripleWitch', 'ret_sq', uncond_retsq),
                 'H5_PostTripleWitch_ret_excess': ('PostTripleWitch', 'ret', uncond_ret),
                 'H5_PostTripleWitch_vol_excess': ('PostTripleWitch', 'ret_sq', uncond_retsq),
                 'H6_TripleWitchWeek_vs_RegularOpExWeek_ret': ('TripleWitchWeek', 'ret', reg_week_mean_ret),
                 'H6_TripleWitchWeek_vs_RegularOpExWeek_vol': ('TripleWitchWeek', 'ret_sq', reg_week_mean_retsq)}
    for hyp in res.loc[res['verdict'] == 'PASS', 'hyp']:
        if hyp in flag_cols:
            fcol, mcol, uncond = flag_cols[hyp]
            holdouts.append(holdout_check(df, fcol, mcol, uncond))

    n_tw, n_reg = int(df['TripleWitchFri'].sum()), int(df['RegularOpExFri'].sum())
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/triple_witching_quarterly_rebalance_summary.md', 'w') as f:
        f.write('# Triple/quad-witching quarterly rebalance effect on SPX\n\n')
        f.write(f'n={len(df)} trading days {df["date"].min().date()} to {df["date"].max().date()} (SPX). ')
        f.write(f'TripleWitchFri events: {n_tw}. RegularOpExFri events: {n_reg}.\n\n')
        f.write(f'Bonferroni m={m}. Overall verdict: **{overall}**\n\n')
        f.write('| Hyp | Metric | n | mean | NW t | bonf_p | sign_agree | verdict |\n')
        f.write('|---|---|---|---|---|---|---|---|\n')
        for _, r in res.iterrows():
            f.write(f"| {r['hyp']} | {r['metric']} | {r['n']} | {r['mean']:.6f} | {r['nw_t']:.2f} | "
                    f"{r['bonf_p']:.3f} | {r['sign_agree']} | {r['verdict']} |\n")
        f.write(f"\nBest cell by |NW t|: {best['hyp']} ({best['metric']}), NW t={best['nw_t']:.2f}, "
                 f"bonf_p={best['bonf_p']:.3f}, n={best['n']}\n\n")
        f.write(f'Cells: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL (of {len(res)} total).\n\n')
        if holdouts:
            f.write('## Holdout check (pre-2016 vs 2016+)\n\n')
            for h in holdouts:
                f.write(f"- {h}\n")
        else:
            f.write('No cell cleared PASS, so no holdout check was run.\n')

    print(f'Bonferroni m={m}')
    print(res[['hyp', 'metric', 'n', 'mean', 'nw_t', 'bonf_p', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOverall: {overall} ({n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL)')
    print(f'TripleWitchFri n={n_tw}, RegularOpExFri n={n_reg}')


if __name__ == '__main__':
    main()
