#!/usr/bin/env python3
"""
Pre-registered study: annual Russell US Indexes reconstitution day effect on
SPX, isolated from triple/quad-witching (already closed) and from the pooled
monthly OpEx flag (calendar_effects.py, already closed).

Thesis (queue id=russell_june_reconstitution): explicitly flagged as an
untested, plausible real-world mechanism in the closed
triple_witching_quarterly_rebalance study's own notes. FTSE Russell's annual
US Indexes reconstitution is implemented after the close on the LAST Friday
in June (exception: if that date is the 29th or 30th, move to the preceding
Friday; for 2011-2012 the older rule's exception window was 28th/29th/30th -
both rules verified against FTSE Russell's own published historical notices
and press releases). This concentrates enormous forced passive-fund
rebalancing volume (reported close-auction volume multiples of normal) on a
single day that is USUALLY NOT a witching Friday (Russell recon is the last
Friday of June; quarterly triple-witching is the 3rd Friday of June - two
distinct days in the same month, so this is a genuinely separate flow event,
not a restatement of the already-closed witching study). Mechanism: forced,
not informed, trading pressure -> literature on index-reconstitution effects
(Chan/Kot/Tang, Petajisto) documents both a same-day volatility signature AND
a partial-reversal pattern in the days following, since passive rebalancing
trades do not reflect new information.

Recon dates computed programmatically (last Friday of June per year, with
the documented 29th/30th exception from 2013 on, 28th/29th/30th exception for
2011-2012), cross-checked against FTSE Russell's own press releases/notices
for 2017, 2018, 2020, 2021, 2023, 2024, 2026 (all match exactly): 2011-06-24,
2012-06-22, 2013-06-28, 2014-06-27, 2015-06-26, 2016-06-24, 2017-06-23,
2018-06-22, 2019-06-28, 2020-06-26, 2021-06-25, 2022-06-24, 2023-06-23,
2024-06-28, 2025-06-27, 2026-06-26.

Pre-registered hypotheses, 12 cells:
  H1  ReconFri same-day return/vol excess vs the full-sample unconditional
      mean (2 cells: ret_excess, vol_excess)
  H2  PreReconFri (trading day immediately before) same-day return/vol
      excess vs unconditional (2 cells)
  H3  PostReconFri (trading day immediately after, the Monday the
      reconstituted indexes take effect) same-day return/vol excess vs
      unconditional (2 cells)
  H4  ReconFri vs RegularOpExFri (the 8 non-quarterly monthly OpEx Fridays,
      same control group already used and found to be a clean "plain
      expiration day" baseline in the closed triple-witching study) DIRECT
      comparison, return/vol (2 cells) - isolates reconstitution-specific
      flow from generic monthly-OpEx mechanics
  H5  ReconWeek (Mon-Fri calendar week containing ReconFri) return/vol
      excess vs unconditional - pre-positioning ahead of the forced trade
      could show up across the week, not just the print (2 cells)
  H6  Forward 5-trading-day return/realized-vol AFTER ReconFri (price-
      pressure reversal check - literature's second claim, that forced
      non-informational trading partially reverses in the days after) vs
      the unconditional fwd5 return/vol (2 cells)

Newey-West t-stat (Bartlett kernel), lags=5 for all same-day event cells
(H1-H5, single-day flags and a 5-trading-day week window, matching the
convention triple_witching_quarterly_rebalance_study.py used for identical
same-day event structures). H6 uses a forward 5-day horizon so lag=4
(horizon-matched per the 2026-10-30 Hodrick correction note; short enough
that this barely differs from the flat-5 default but kept correct on
principle). Full sample + chronological half-split (same sign required in
both halves). Bonferroni m=12. PASS requires |NW t| >= 2.0 full sample,
bonf_p < 0.10, AND same sign in both halves. PARTIAL = clears |t| but fails
Bonferroni or one half disagrees. FAIL otherwise. Any PASS gets a pre-2016
vs 2016+ holdout check per standing discipline.

Data: SPX price level, outputs/markets/cache/spy_gex_daily.csv (2011-05+,
same source every other calendar-flag study in this repo uses). Zero new
data engineering - the Russell recon dates are pure calendar arithmetic.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/russell_june_reconstitution_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
LAGS = 5
FWD5_LAGS = 4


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
    Same logic as calendar_effects.py / triple_witching_quarterly_rebalance_study.py."""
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


def russell_recon_dates(years):
    """Last Friday of June each year, with FTSE Russell's documented exception:
    2013-onward, if that date falls on the 29th or 30th, use the preceding
    Friday; 2011-2012 used the older 28th/29th/30th exception window.
    Verified against FTSE Russell press releases/notices for 2017/2018/2020/
    2021/2023/2024/2026 (all exact matches)."""
    out = []
    for y in years:
        d = pd.Timestamp(y, 6, 30)
        while d.weekday() != 4:
            d = d - pd.Timedelta(days=1)
        if y < 2013:
            if d.day in (28, 29, 30):
                d = d - pd.Timedelta(days=7)
        else:
            if d.day in (29, 30):
                d = d - pd.Timedelta(days=7)
        out.append(d)
    return pd.DatetimeIndex(out)


def snap_to_trading_day(dates, td):
    """Snap each calendar date to that date if a trading day, else the
    closest prior trading day (handles any residual holiday edge case)."""
    out = []
    for d in dates:
        if d in td:
            out.append(d)
        else:
            prior = td[td < d]
            if len(prior):
                out.append(prior[-1])
    return pd.DatetimeIndex(out)


def build_flags(df):
    td = pd.DatetimeIndex(df['date'])
    pos = pd.Series(np.arange(len(td)), index=td)
    n = len(td)

    years = range(td.min().year, td.max().year + 1)
    recon_raw = russell_recon_dates(years)
    recon = snap_to_trading_day(recon_raw, td)
    recon = pd.DatetimeIndex(sorted(set(recon) & set(td)))

    ox = opex_dates(td)
    quarterly_months = {3, 6, 9, 12}
    reg_fri = ox[~ox.month.isin(quarterly_months)]

    rec = np.zeros(n, bool)
    rec[pos[recon].values] = True
    rof = np.zeros(n, bool)
    rof[pos[reg_fri].values] = True

    pre = np.zeros(n, bool)
    idx = pos[recon].values - 1
    pre[idx[idx >= 0]] = True
    post = np.zeros(n, bool)
    idx2 = pos[recon].values + 1
    post[idx2[idx2 < n]] = True

    week = td.to_period('W-FRI')
    recon_weeks = set(pd.DatetimeIndex(recon).to_period('W-FRI'))

    df = df.copy()
    df['ReconFri'] = rec
    df['RegularOpExFri'] = rof
    df['PreReconFri'] = pre
    df['PostReconFri'] = post
    df['ReconWeek'] = np.array([w in recon_weeks for w in week])
    return df, recon, reg_fri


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


def holdout_check(df, flag_col, metric_col, uncond, lags=LAGS):
    pre = df[(df['date'] < '2016-01-01') & df[flag_col]]
    post = df[(df['date'] >= '2016-01-01') & df[flag_col]]
    if len(pre) < 15 or len(post) < 15:
        return dict(hyp=flag_col, metric=metric_col, note='insufficient n for holdout split',
                     n_pre2016=len(pre), n_2016plus=len(post))
    t_pre = nw_t(pre[metric_col] - uncond, lags=lags)
    t_post = nw_t(post[metric_col] - uncond, lags=lags)
    sign_agree = np.sign(pre[metric_col].mean() - uncond) == np.sign(post[metric_col].mean() - uncond)
    return dict(hyp=flag_col, metric=metric_col, n_pre2016=len(pre), n_2016plus=len(post),
                t_pre2016=t_pre, t_2016plus=t_post, sign_agree_holdout=bool(sign_agree))


def main():
    df = load()
    df, recon, reg_fri = build_flags(df)
    df['ret_sq'] = df['ret'] ** 2
    df['fwd5'] = df['ret'].rolling(5).sum().shift(-5)
    df['fwd5_rv'] = df['ret_sq'].rolling(5).sum().shift(-5)
    uncond_ret = df['ret'].mean()
    uncond_retsq = df['ret_sq'].mean()
    uncond_fwd5 = df['fwd5'].mean()
    uncond_fwd5rv = df['fwd5_rv'].mean()
    h1a, h2a = half_split(df)

    rows = []

    # H1: ReconFri vs unconditional
    sub, s1, s2 = df[df['ReconFri']], h1a[h1a['ReconFri']], h2a[h2a['ReconFri']]
    rows.append(test_metric('H1_ReconFri_ret_excess', 'ret_excess',
                sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
    rows.append(test_metric('H1_ReconFri_vol_excess', 'vol_excess',
                sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    # H2: PreReconFri vs unconditional
    sub, s1, s2 = df[df['PreReconFri']], h1a[h1a['PreReconFri']], h2a[h2a['PreReconFri']]
    rows.append(test_metric('H2_PreReconFri_ret_excess', 'ret_excess',
                sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
    rows.append(test_metric('H2_PreReconFri_vol_excess', 'vol_excess',
                sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    # H3: PostReconFri vs unconditional
    sub, s1, s2 = df[df['PostReconFri']], h1a[h1a['PostReconFri']], h2a[h2a['PostReconFri']]
    rows.append(test_metric('H3_PostReconFri_ret_excess', 'ret_excess',
                sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
    rows.append(test_metric('H3_PostReconFri_vol_excess', 'vol_excess',
                sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    # H4: ReconFri vs RegularOpExFri direct comparison
    reg_mean_ret = df.loc[df['RegularOpExFri'], 'ret'].mean()
    reg_mean_retsq = df.loc[df['RegularOpExFri'], 'ret_sq'].mean()
    sub, s1, s2 = df[df['ReconFri']], h1a[h1a['ReconFri']], h2a[h2a['ReconFri']]
    rows.append(test_metric('H4_ReconFri_vs_RegularOpExFri_ret', 'ret_diff',
                sub['ret'] - reg_mean_ret, s1['ret'] - reg_mean_ret, s2['ret'] - reg_mean_ret))
    rows.append(test_metric('H4_ReconFri_vs_RegularOpExFri_vol', 'vol_diff',
                sub['ret_sq'] - reg_mean_retsq, s1['ret_sq'] - reg_mean_retsq, s2['ret_sq'] - reg_mean_retsq))

    # H5: ReconWeek vs unconditional
    sub, s1, s2 = df[df['ReconWeek']], h1a[h1a['ReconWeek']], h2a[h2a['ReconWeek']]
    rows.append(test_metric('H5_ReconWeek_ret_excess', 'ret_excess',
                sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
    rows.append(test_metric('H5_ReconWeek_vol_excess', 'vol_excess',
                sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    # H6: forward-5-day reversal check after ReconFri
    sub, s1, s2 = df[df['ReconFri']], h1a[h1a['ReconFri']], h2a[h2a['ReconFri']]
    rows.append(test_metric('H6_fwd5after_ReconFri_ret_excess', 'fwd5_ret_excess',
                sub['fwd5'] - uncond_fwd5, s1['fwd5'] - uncond_fwd5, s2['fwd5'] - uncond_fwd5,
                lags=FWD5_LAGS))
    rows.append(test_metric('H6_fwd5after_ReconFri_vol_excess', 'fwd5_vol_excess',
                sub['fwd5_rv'] - uncond_fwd5rv, s1['fwd5_rv'] - uncond_fwd5rv, s2['fwd5_rv'] - uncond_fwd5rv,
                lags=FWD5_LAGS))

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
    res.to_csv(f'{OUT}/russell_june_reconstitution_results.csv', index=False)

    n_pass = (res['verdict'] == 'PASS').sum()
    n_partial = res['verdict'].str.startswith('PARTIAL').sum()
    n_fail = (res['verdict'] == 'FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    flag_cols = {'H1_ReconFri_ret_excess': ('ReconFri', 'ret', uncond_ret, LAGS),
                 'H1_ReconFri_vol_excess': ('ReconFri', 'ret_sq', uncond_retsq, LAGS),
                 'H2_PreReconFri_ret_excess': ('PreReconFri', 'ret', uncond_ret, LAGS),
                 'H2_PreReconFri_vol_excess': ('PreReconFri', 'ret_sq', uncond_retsq, LAGS),
                 'H3_PostReconFri_ret_excess': ('PostReconFri', 'ret', uncond_ret, LAGS),
                 'H3_PostReconFri_vol_excess': ('PostReconFri', 'ret_sq', uncond_retsq, LAGS),
                 'H4_ReconFri_vs_RegularOpExFri_ret': ('ReconFri', 'ret', reg_mean_ret, LAGS),
                 'H4_ReconFri_vs_RegularOpExFri_vol': ('ReconFri', 'ret_sq', reg_mean_retsq, LAGS),
                 'H5_ReconWeek_ret_excess': ('ReconWeek', 'ret', uncond_ret, LAGS),
                 'H5_ReconWeek_vol_excess': ('ReconWeek', 'ret_sq', uncond_retsq, LAGS),
                 'H6_fwd5after_ReconFri_ret_excess': ('ReconFri', 'fwd5', uncond_fwd5, FWD5_LAGS),
                 'H6_fwd5after_ReconFri_vol_excess': ('ReconFri', 'fwd5_rv', uncond_fwd5rv, FWD5_LAGS)}
    holdouts = []
    for hyp in res.loc[res['verdict'] == 'PASS', 'hyp']:
        if hyp in flag_cols:
            fcol, mcol, uncond, lg = flag_cols[hyp]
            holdouts.append(holdout_check(df, fcol, mcol, uncond, lags=lg))

    n_rec, n_reg = int(df['ReconFri'].sum()), int(df['RegularOpExFri'].sum())
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/russell_june_reconstitution_summary.md', 'w') as f:
        f.write('# Russell US Indexes June reconstitution day effect on SPX' + chr(10) + chr(10))
        f.write(f'n={len(df)} trading days {df["date"].min().date()} to {df["date"].max().date()} (SPX). ')
        f.write(f'ReconFri events: {n_rec}. RegularOpExFri control events: {n_reg}.' + chr(10) + chr(10))
        f.write('Recon dates used: ' + ', '.join(d.date().isoformat() for d in recon) + chr(10) + chr(10))
        f.write(f'Bonferroni m={m}. Overall verdict: **{overall}**' + chr(10) + chr(10))
        f.write('| Hyp | Metric | n | mean | NW t | bonf_p | sign_agree | verdict |' + chr(10))
        f.write('|---|---|---|---|---|---|---|---|' + chr(10))
        for _, r in res.iterrows():
            f.write(f"| {r['hyp']} | {r['metric']} | {r['n']} | {r['mean']:.6f} | {r['nw_t']:.2f} | "
                    f"{r['bonf_p']:.3f} | {r['sign_agree']} | {r['verdict']} |" + chr(10))
        f.write(chr(10) + f"Best cell by |NW t|: {best['hyp']} ({best['metric']}), NW t={best['nw_t']:.2f}, "
                 f"bonf_p={best['bonf_p']:.3f}, n={best['n']}" + chr(10) + chr(10))
        f.write(f'Cells: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL (of {len(res)} total).' + chr(10) + chr(10))
        if holdouts:
            f.write('## Holdout check (pre-2016 vs 2016+)' + chr(10) + chr(10))
            for h in holdouts:
                f.write(f"- {h}" + chr(10))
        else:
            f.write('No cell cleared PASS, so no holdout check was run.' + chr(10))

    print(f'Bonferroni m={m}')
    print(res[['hyp', 'metric', 'n', 'mean', 'nw_t', 'bonf_p', 'sign_agree', 'verdict']].to_string(index=False))
    print('Overall: %s (%d PASS, %d PARTIAL, %d FAIL)' % (overall, n_pass, n_partial, n_fail))
    print(f'ReconFri n={n_rec}, RegularOpExFri n={n_reg}')
    print('Recon dates:', [d.date().isoformat() for d in recon])


if __name__ == '__main__':
    main()
