#!/usr/bin/env python3
"""
Pre-registered study: the classic Hirsch/Stock Trader's Almanac "Santa Claus
Rally" (SCR) window on SPX - the last 5 trading days of December plus the
first 2 trading days of January (7 trading sessions total, spanning the
turn of the year).

Thesis (queue id=santa_claus_rally_narrow_window): DISTINCT granularity from
the already-closed halloween_sell_in_may_seasonality study, which tested the
full 6-month winter/summer split and a per-CALENDAR-MONTH arm (all of January
pooled together - diluting any narrow year-end-specific effect; only June
came out robust there). This study isolates the much narrower, literature-
specific 7-session SCR window itself.

Pre-registered SKEPTICAL PRIOR: a 2024 97-year backtest (paperswithbacktest.com)
replicates the effect 1928-1971 (t=5.1) and 1972-2024 out-of-sample (t=2.6),
but finds it has FADED TO NOTHING in the most recent 15 years (15-year t=0.0).
This repo's SPX series starts 2011-05, so it cannot run a genuine pre-2010 vs
post-2010 split (the whole available sample sits inside the literature's own
"faded" window) - that is pre-registered explicitly as a sample-coverage
limitation, not worked around. Instead, an early-era vs late-era split
WITHIN the available sample (turn-years 2011/2012 through ~2018/2019 vs
~2019/2020 through 2025/2026) is used as the closest available recency/fade
proxy (H7a/H7b below), on top of the standard chronological half-split
required for every cell in this repo's discipline.

Window construction: for each calendar year Y with >=5 December trading days
and the following January (Y+1) having >=2 trading days, the window =
{last 5 trading days of Dec(Y)} union {first 2 trading days of Jan(Y+1)}.
This naturally drops the incomplete first/last turn-of-year in the sample,
giving ~15 full window instances (SPX 2011-05 to 2026-10/11 -> turn-years
2011 through 2025).

Pre-registered hypotheses, 13 cells:
  H1  SCRWindow (all 7 days) same-day return/vol excess vs the full-sample
      unconditional mean (2 cells)
  H2  Dec5 (last-5-trading-days-of-Dec half of the window only) ret/vol
      excess vs unconditional (2 cells)
  H3  Jan2 (first-2-trading-days-of-Jan half of the window only) ret/vol
      excess vs unconditional (2 cells)
  H4  SCRWindow vs RestOfDec (the other December trading days, a same-month
      control group isolating the specific-days claim from a generic
      "December is a good month" seasonality already partly covered by
      Halloween/month-of-year) direct comparison, ret/vol (2 cells)
  H5  Forward-5-trading-day return/vol AFTER the window closes (price-
      pressure/reversal check, evaluated at the window's last day) vs the
      unconditional fwd5 return/vol (2 cells)
  H6  Annual COMPOUNDED window return (cumulative return over each
      instance's 7 trading days, one observation per year, n~15,
      non-overlapping/effectively iid across years) vs the matched
      "expected" 7-trading-day return under the unconditional daily mean
      (1 cell) - captures compounding the daily-flag framing (H1) cannot,
      and is closer to how the Almanac literature itself frames the claim
      (a single cumulative seasonal return per year, not a daily effect).
  H7  Early-era (turn-years up to and including the sample's median turn
      year) vs late-era (after the median) split of the SAME annual
      compounded window return as H6, each tested against the matched
      expected 7-day return (2 cells) - the recency/fade-out proxy
      described above.

Newey-West lags: H1-H5 use lags=5 (daily flags / short forward window,
standard convention for this repo's calendar-flag studies e.g.
russell_june_reconstitution_study.py, triple_witching_quarterly_rebalance_study.py).
H6/H7 are annual, non-overlapping observations (n~7-15) - per the standing
discipline's "signal's own native frequency is not daily -> lag = forward
horizon in samples minus sampling interval in samples" rule, each window
instance is a single non-overlapping annual sample with no forward-looking
overlap onto the next, so lag=0 is used (equivalent to a simple HAC-free
mean test, matching how this repo treats other low-n non-overlapping annual
event samples e.g. russell_june_reconstitution's own H6 used horizon-matched
short lags for the same reason).

Bonferroni m=13. PASS requires |NW t| >= 2.0 full sample, bonf_p < 0.10,
AND same sign in both halves. PARTIAL = clears |t| but fails Bonferroni or
one half disagrees. FAIL otherwise. Any PASS gets a pre-2016 vs 2016+
holdout check per standing discipline (data-coverage caveat above notwithstanding).

Data: SPX price level, outputs/markets/cache/spy_gex_daily.csv (2011-05+,
same source every other calendar-flag study in this repo uses). Zero new
data engineering - the SCR window is pure calendar/trading-day arithmetic.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/santa_claus_rally_narrow_window_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
LAGS = 5
ANNUAL_LAGS = 0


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


def scr_instances(td):
    """Full window instances: last 5 trading days of Dec(Y) + first 2
    trading days of Jan(Y+1). Drops incomplete turns at the ends of the
    sample (need both sides present)."""
    td = pd.DatetimeIndex(td)
    years = sorted(set(td.year))
    instances = []
    for y in years:
        dec_days = td[(td.year == y) & (td.month == 12)]
        jan_days = td[(td.year == y + 1) & (td.month == 1)]
        if len(dec_days) >= 5 and len(jan_days) >= 2:
            d5 = list(dec_days[-5:])
            j2 = list(jan_days[:2])
            instances.append(dict(turn_year=y, dec5=d5, jan2=j2, all_days=d5 + j2))
    return instances


def build_flags(df, instances):
    td = pd.DatetimeIndex(df['date'])
    pos = pd.Series(np.arange(len(td)), index=td)
    n = len(td)

    scr = np.zeros(n, bool)
    dec5f = np.zeros(n, bool)
    jan2f = np.zeros(n, bool)
    end_scr = np.zeros(n, bool)
    for inst in instances:
        scr[pos[inst['all_days']].values] = True
        dec5f[pos[inst['dec5']].values] = True
        jan2f[pos[inst['jan2']].values] = True
        end_scr[pos[inst['jan2'][-1]]] = True

    rest_of_dec = (td.month == 12) & (~dec5f)

    df = df.copy()
    df['SCRWindow'] = scr
    df['Dec5'] = dec5f
    df['Jan2'] = jan2f
    df['RestOfDec'] = rest_of_dec
    df['EndSCR'] = end_scr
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


def annual_window_returns(df, instances):
    """Compounded return over each instance's 7 trading days, one obs/year."""
    idx = df.set_index('date')['ret']
    rows = []
    for inst in instances:
        rets = idx.loc[inst['all_days']]
        cum = float(np.prod(1.0 + rets.values) - 1.0)
        rows.append(dict(turn_year=inst['turn_year'], cum_ret=cum, n_days=len(rets)))
    return pd.DataFrame(rows).sort_values('turn_year').reset_index(drop=True)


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
    td = pd.DatetimeIndex(df['date'])
    instances = scr_instances(td)
    df = build_flags(df, instances)
    df['ret_sq'] = df['ret'] ** 2
    df['fwd5'] = df['ret'].rolling(5).sum().shift(-5)
    df['fwd5_rv'] = df['ret_sq'].rolling(5).sum().shift(-5)
    uncond_ret = df['ret'].mean()
    uncond_retsq = df['ret_sq'].mean()
    uncond_fwd5 = df['fwd5'].mean()
    uncond_fwd5rv = df['fwd5_rv'].mean()
    h1a, h2a = half_split(df)

    rows = []

    # H1: SCRWindow vs unconditional
    sub, s1, s2 = df[df['SCRWindow']], h1a[h1a['SCRWindow']], h2a[h2a['SCRWindow']]
    rows.append(test_metric('H1_SCRWindow_ret_excess', 'ret_excess',
                sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
    rows.append(test_metric('H1_SCRWindow_vol_excess', 'vol_excess',
                sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    # H2: Dec5 only vs unconditional
    sub, s1, s2 = df[df['Dec5']], h1a[h1a['Dec5']], h2a[h2a['Dec5']]
    rows.append(test_metric('H2_Dec5_ret_excess', 'ret_excess',
                sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
    rows.append(test_metric('H2_Dec5_vol_excess', 'vol_excess',
                sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    # H3: Jan2 only vs unconditional
    sub, s1, s2 = df[df['Jan2']], h1a[h1a['Jan2']], h2a[h2a['Jan2']]
    rows.append(test_metric('H3_Jan2_ret_excess', 'ret_excess',
                sub['ret'] - uncond_ret, s1['ret'] - uncond_ret, s2['ret'] - uncond_ret))
    rows.append(test_metric('H3_Jan2_vol_excess', 'vol_excess',
                sub['ret_sq'] - uncond_retsq, s1['ret_sq'] - uncond_retsq, s2['ret_sq'] - uncond_retsq))

    # H4: SCRWindow vs RestOfDec direct comparison
    rest_mean_ret = df.loc[df['RestOfDec'], 'ret'].mean()
    rest_mean_retsq = df.loc[df['RestOfDec'], 'ret_sq'].mean()
    sub, s1, s2 = df[df['SCRWindow']], h1a[h1a['SCRWindow']], h2a[h2a['SCRWindow']]
    rows.append(test_metric('H4_SCRWindow_vs_RestOfDec_ret', 'ret_diff',
                sub['ret'] - rest_mean_ret, s1['ret'] - rest_mean_ret, s2['ret'] - rest_mean_ret))
    rows.append(test_metric('H4_SCRWindow_vs_RestOfDec_vol', 'vol_diff',
                sub['ret_sq'] - rest_mean_retsq, s1['ret_sq'] - rest_mean_retsq, s2['ret_sq'] - rest_mean_retsq))

    # H5: forward-5-day reversal check after the window closes (EndSCR flag)
    sub, s1, s2 = df[df['EndSCR']], h1a[h1a['EndSCR']], h2a[h2a['EndSCR']]
    rows.append(test_metric('H5_fwd5after_SCRWindow_ret_excess', 'fwd5_ret_excess',
                sub['fwd5'] - uncond_fwd5, s1['fwd5'] - uncond_fwd5, s2['fwd5'] - uncond_fwd5))
    rows.append(test_metric('H5_fwd5after_SCRWindow_vol_excess', 'fwd5_vol_excess',
                sub['fwd5_rv'] - uncond_fwd5rv, s1['fwd5_rv'] - uncond_fwd5rv, s2['fwd5_rv'] - uncond_fwd5rv))

    # H6/H7: annual compounded window return vs matched expected 7-day return
    ann = annual_window_returns(df, instances)
    expected_7d = (1.0 + uncond_ret) ** 7 - 1.0  # compounded, matches the cum_ret construction
    ann['excess'] = ann['cum_ret'] - expected_7d

    full_ann, h1_ann, h2_ann = ann, ann.iloc[:len(ann) // 2], ann.iloc[len(ann) // 2:]
    rows.append(test_metric('H6_AnnualWindowCumReturn_excess', 'annual_cum_excess',
                full_ann['excess'], h1_ann['excess'], h2_ann['excess'], lags=ANNUAL_LAGS))

    med_year = int(ann['turn_year'].median())
    early = ann[ann['turn_year'] <= med_year]
    late = ann[ann['turn_year'] > med_year]
    t_early = nw_t(early['excess'], lags=ANNUAL_LAGS)
    t_late = nw_t(late['excess'], lags=ANNUAL_LAGS)
    sign_agree_era = (np.sign(early['excess'].mean()) == np.sign(late['excess'].mean())
                       if len(early) >= 5 and len(late) >= 5 else False)
    rows.append(dict(hyp='H7a_AnnualWindow_EarlyEra_excess', metric='annual_cum_excess', n=len(early),
                mean=float(early['excess'].mean()), nw_t=t_early,
                mean_H1=np.nan, mean_H2=np.nan, t_H1=np.nan, t_H2=np.nan, sign_agree=bool(sign_agree_era)))
    rows.append(dict(hyp='H7b_AnnualWindow_LateEra_excess', metric='annual_cum_excess', n=len(late),
                mean=float(late['excess'].mean()), nw_t=t_late,
                mean_H1=np.nan, mean_H2=np.nan, t_H1=np.nan, t_H2=np.nan, sign_agree=bool(sign_agree_era)))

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
    res.to_csv(f'{OUT}/santa_claus_rally_narrow_window_results.csv', index=False)
    ann.to_csv(f'{OUT}/santa_claus_rally_narrow_window_annual.csv', index=False)

    n_pass = (res['verdict'] == 'PASS').sum()
    n_partial = res['verdict'].str.startswith('PARTIAL').sum()
    n_fail = (res['verdict'] == 'FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    flag_cols = {'H1_SCRWindow_ret_excess': ('SCRWindow', 'ret', uncond_ret, LAGS),
                 'H1_SCRWindow_vol_excess': ('SCRWindow', 'ret_sq', uncond_retsq, LAGS),
                 'H2_Dec5_ret_excess': ('Dec5', 'ret', uncond_ret, LAGS),
                 'H2_Dec5_vol_excess': ('Dec5', 'ret_sq', uncond_retsq, LAGS),
                 'H3_Jan2_ret_excess': ('Jan2', 'ret', uncond_ret, LAGS),
                 'H3_Jan2_vol_excess': ('Jan2', 'ret_sq', uncond_retsq, LAGS),
                 'H4_SCRWindow_vs_RestOfDec_ret': ('SCRWindow', 'ret', rest_mean_ret, LAGS),
                 'H4_SCRWindow_vs_RestOfDec_vol': ('SCRWindow', 'ret_sq', rest_mean_retsq, LAGS),
                 'H5_fwd5after_SCRWindow_ret_excess': ('EndSCR', 'fwd5', uncond_fwd5, LAGS),
                 'H5_fwd5after_SCRWindow_vol_excess': ('EndSCR', 'fwd5_rv', uncond_fwd5rv, LAGS)}
    holdouts = []
    for hyp in res.loc[res['verdict'] == 'PASS', 'hyp']:
        if hyp in flag_cols:
            fcol, mcol, uncond, lg = flag_cols[hyp]
            holdouts.append(holdout_check(df, fcol, mcol, uncond, lags=lg))
        elif hyp.startswith('H6') or hyp.startswith('H7'):
            holdouts.append(dict(hyp=hyp, note='annual-aggregate cell - holdout handled via H7a/H7b era split directly'))

    n_scr, n_dec5, n_jan2 = int(df['SCRWindow'].sum()), int(df['Dec5'].sum()), int(df['Jan2'].sum())
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/santa_claus_rally_narrow_window_summary.md', 'w') as f:
        f.write('# Santa Claus Rally narrow-window (last 5 Dec + first 2 Jan trading days) effect on SPX' + chr(10) + chr(10))
        f.write(f'n={len(df)} trading days {df["date"].min().date()} to {df["date"].max().date()} (SPX). ')
        f.write(f'SCRWindow events: {n_scr} ({len(instances)} annual instances, turn-years '
                f'{instances[0]["turn_year"]}-{instances[-1]["turn_year"]}). Dec5: {n_dec5}. Jan2: {n_jan2}.' + chr(10) + chr(10))
        f.write('Pre-registered skeptical prior: literature finds this effect faded to ~nothing in the most '
                'recent 15 years (paperswithbacktest.com 97-year study). This repo\'s SPX history (2011-05+) sits '
                'entirely inside that already-faded window, so this is expected to replicate the null, not '
                'discover a new live edge.' + chr(10) + chr(10))
        f.write(f'Bonferroni m={m}. Overall verdict: **{overall}**' + chr(10) + chr(10))
        f.write('| Hyp | Metric | n | mean | NW t | bonf_p | sign_agree | verdict |' + chr(10))
        f.write('|---|---|---|---|---|---|---|---|' + chr(10))
        for _, r in res.iterrows():
            f.write(f"| {r['hyp']} | {r['metric']} | {r['n']} | {r['mean']:.6f} | {r['nw_t']:.2f} | "
                    f"{r['bonf_p']:.3f} | {r['sign_agree']} | {r['verdict']} |" + chr(10))
        f.write(chr(10) + f"Best cell by |NW t|: {best['hyp']} ({best['metric']}), NW t={best['nw_t']:.2f}, "
                 f"bonf_p={best['bonf_p']:.3f}, n={best['n']}" + chr(10) + chr(10))
        f.write(f'Cells: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL (of {len(res)} total).' + chr(10) + chr(10))
        f.write('## Annual compounded window returns (H6/H7 input, one obs/year)' + chr(10) + chr(10))
        f.write('| turn_year | cum_ret | excess_vs_expected |' + chr(10))
        f.write('|---|---|---|' + chr(10))
        for _, r in ann.iterrows():
            f.write(f"| {int(r['turn_year'])} | {r['cum_ret']:.4f} | {r['excess']:.4f} |" + chr(10))
        f.write(chr(10))
        if holdouts:
            f.write('## Holdout check (pre-2016 vs 2016+, daily cells only)' + chr(10) + chr(10))
            for h in holdouts:
                f.write(f"- {h}" + chr(10))
        else:
            f.write('No cell cleared PASS, so no holdout check was run.' + chr(10))

    print(f'Bonferroni m={m}')
    print(res[['hyp', 'metric', 'n', 'mean', 'nw_t', 'bonf_p', 'sign_agree', 'verdict']].to_string(index=False))
    print('Overall: %s (%d PASS, %d PARTIAL, %d FAIL)' % (overall, n_pass, n_partial, n_fail))
    print(f'SCRWindow n={n_scr}, Dec5 n={n_dec5}, Jan2 n={n_jan2}, instances={len(instances)}')
    print(ann.to_string(index=False))


if __name__ == '__main__':
    main()
