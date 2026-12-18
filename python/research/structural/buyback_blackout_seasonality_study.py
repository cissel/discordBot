#!/usr/bin/env python3
"""
Pre-registered study: buyback-blackout / earnings-season seasonality on SPX.

Thesis (queue id=buyback_blackout_seasonality): ~75% of S&P 500 constituents
observe a self-imposed buyback blackout from roughly 2-3 weeks before
quarter-end through ~2 days after they report earnings. Because the vast
majority of S&P 500 constituents use calendar fiscal quarters (Mar/Jun/Sep/
Dec), this creates a predictable, repeating index-level withdrawal of the
single largest marginal buyer of US equities (corporate buybacks, ~$800bn-1tn/
yr) concentrated in a few weeks around each quarter end and the following
earnings season. Distinct mechanism from calendar_effects.py (TOM/FOMC/OpEx/
CPI/NFP/DOW - none of those encode an earnings-season/blackout-intensity
variable) and from every other closed family in PRIOR_FINDINGS.md.

No per-company earnings-date feed is used (would require a paid data source
for 15 years of history); instead this uses a FIXED, pre-registered calendar
proxy built purely from the quarter-end trading-day calendar, which is
public/mechanical and knowable years in advance - no lookahead risk:

  BlackoutRamp        10 trading days ending on (and including) each
                       quarter-end trading day. Most calendar-Q filers are
                       already past their trading-window close here.
  EarningsSeasonEarly  trading days +1..+15 after quarter end. Covers the
                       first ~3 weeks of the aggregate earnings season
                       (banks + early large-caps), when the SMALLEST share
                       of S&P 500 constituents have reported and the LARGEST
                       share remain in blackout.
  EarningsSeasonLate   trading days +16..+35 after quarter end. Bulk of S&P
                       500 constituents report here; blackout intensity is
                       falling across the window as names reopen and resume
                       buying.
  OpenWindow           everything else (complement of the three windows
                       above) - buyback window open for nearly the whole
                       index; the thesis's implicit baseline/control.
  AnyBlackoutRelated   BlackoutRamp | EarningsSeasonEarly - the specific
                       "most of the index is currently prohibited from
                       buying back stock" sub-window highlighted in the
                       thesis statement (mid-Jan/mid-Apr/mid-Jul/mid-Oct).

Pre-registered hypotheses (fixed before computing any results), 10 cells:
  H1  same-day return excess (window mean return - unconditional mean),
      one cell per window (BlackoutRamp, EarningsSeasonEarly,
      EarningsSeasonLate, OpenWindow, AnyBlackoutRelated) = 5 cells.
  H2  same-day realized-vol excess (squared-return excess over the
      unconditional mean squared return, a vol-regime proxy, NOT annualized)
      for the same 5 windows = 5 cells.
Thesis direction: BlackoutRamp / EarningsSeasonEarly / AnyBlackoutRelated
should show weaker (more negative or near-zero) mean return and/or higher
realized vol than OpenWindow, which should show the strongest positive drift
(buyback bid fully active).

Data: SPX price level, outputs/markets/cache/spy_gex_daily.csv (2011-05-02 to
present, longest daily price series in this repo - same source
calendar_effects.py uses for its SPX leg).

Newey-West t-stat (Bartlett kernel), lags = window length in trading days (10
for BlackoutRamp, 15 for EarningsSeasonEarly, 20 for EarningsSeasonLate, 5 for
OpenWindow/AnyBlackoutRelated reference cells - matches the overlap-length
convention used in implied_correlation_dispersion_study.py). Full sample +
chronological half-split (same sign required in both halves). Bonferroni
m = 10 (all cells have a computable NW t-stat, n well above 30).
PASS requires |NW t| >= 2.0 full sample, bonf_p < 0.10, AND same sign in both
halves. PARTIAL = clears |t| but fails Bonferroni or one half. FAIL otherwise.
Any PASS gets an additional pre-2016 vs 2016+ holdout check before being
called real, per PRIOR_FINDINGS.md standing discipline.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/buyback_blackout_seasonality_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'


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


def load():
    px = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    px = px[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    px['ret'] = px['price'].pct_change()
    px = px.dropna(subset=['ret']).reset_index(drop=True)
    return px


def build_flags(df):
    td = pd.DatetimeIndex(df['date'])
    q = td.to_period('Q')
    is_last = np.r_[q[:-1] != q[1:], True]
    last_idx = np.where(is_last)[0]
    n = len(td)

    blackout_ramp = np.zeros(n, bool)
    early = np.zeros(n, bool)
    late = np.zeros(n, bool)
    for i in last_idx:
        lo = max(0, i - 9)
        blackout_ramp[lo:i + 1] = True
        early[min(i + 1, n):min(i + 16, n)] = True
        late[min(i + 16, n):min(i + 36, n)] = True

    df = df.copy()
    df['BlackoutRamp'] = blackout_ramp
    df['EarningsSeasonEarly'] = early
    df['EarningsSeasonLate'] = late
    df['AnyBlackoutRelated'] = blackout_ramp | early
    df['OpenWindow'] = ~(blackout_ramp | early | late)
    return df


WINDOWS = {
    'BlackoutRamp': 10,
    'EarningsSeasonEarly': 15,
    'EarningsSeasonLate': 20,
    'OpenWindow': 5,
    'AnyBlackoutRelated': 5,
}


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_metric(name, window, metric, series_full, series_h1, series_h2, lags):
    t_full = nw_t(series_full, lags=lags)
    t1 = nw_t(series_h1, lags=lags)
    t2 = nw_t(series_h2, lags=lags)
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())
                  if len(series_h1) >= 10 and len(series_h2) >= 10 else False)
    return dict(hyp=name, window=window, metric=metric, n=len(series_full),
                mean=float(series_full.mean()), nw_t=t_full,
                mean_H1=float(series_h1.mean()) if len(series_h1) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def holdout_check(df, window, metric_col, uncond):
    pre = df[(df['date'] < '2016-01-01') & df[window]]
    post = df[(df['date'] >= '2016-01-01') & df[window]]
    if len(pre) < 20 or len(post) < 20:
        return None
    t_pre = nw_t(pre[metric_col] - uncond, lags=WINDOWS[window])
    t_post = nw_t(post[metric_col] - uncond, lags=WINDOWS[window])
    sign_agree = np.sign(pre[metric_col].mean() - uncond) == np.sign(post[metric_col].mean() - uncond)
    return dict(window=window, n_pre2016=len(pre), n_2016plus=len(post),
                t_pre2016=t_pre, t_2016plus=t_post, sign_agree_holdout=bool(sign_agree))


def main():
    df = load()
    df = build_flags(df)
    df['ret_sq'] = df['ret'] ** 2
    uncond_ret = df['ret'].mean()
    uncond_retsq = df['ret_sq'].mean()
    h1a, h2a = half_split(df)

    rows = []
    for win, lags in WINDOWS.items():
        sub = df[df[win]]
        sub1 = h1a[h1a[win]]
        sub2 = h2a[h2a[win]]
        rows.append(test_metric(f'{win}_ret_excess', win, 'ret_excess',
                                 sub['ret'] - uncond_ret, sub1['ret'] - uncond_ret, sub2['ret'] - uncond_ret, lags))
        rows.append(test_metric(f'{win}_vol_excess', win, 'vol_excess',
                                 sub['ret_sq'] - uncond_retsq, sub1['ret_sq'] - uncond_retsq,
                                 sub2['ret_sq'] - uncond_retsq, lags))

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
    res.to_csv(f'{OUT}/buyback_blackout_seasonality_results.csv', index=False)

    n_pass = (res['verdict'] == 'PASS').sum()
    n_partial = res['verdict'].str.startswith('PARTIAL').sum()
    n_fail = (res['verdict'] == 'FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    holdouts = []
    if n_pass > 0:
        for win in res.loc[res['verdict'] == 'PASS', 'window'].unique():
            metric_col = 'ret' if 'ret_excess' in res.loc[res['window'] == win, 'hyp'].iloc[0] else 'ret_sq'
            for metric_col_try, uncond in [('ret', uncond_ret), ('ret_sq', uncond_retsq)]:
                hc = holdout_check(df, win, metric_col_try, uncond)
                if hc is not None:
                    hc['metric'] = metric_col_try
                    holdouts.append(hc)

    with open(f'{OUT}/buyback_blackout_seasonality_summary.md', 'w') as f:
        f.write(f'# Buyback-blackout / earnings-season seasonality on SPX (n={len(df)} trading days, '
                f'{df["date"].min().date()} to {df["date"].max().date()})\n\n')
        f.write('Data: SPX price level (spy_gex_daily.csv). Windows are a fixed, mechanical proxy built '
                'purely from the public quarter-end trading-day calendar (no per-company earnings-date feed): '
                'BlackoutRamp = last 10 trading days of each calendar quarter; EarningsSeasonEarly = trading '
                'days +1..+15 after quarter end; EarningsSeasonLate = +16..+35; OpenWindow = complement of all '
                'three; AnyBlackoutRelated = BlackoutRamp | EarningsSeasonEarly.\n\n')
        f.write(f'Pre-registered: 5 windows x 2 metrics (same-day return excess, same-day realized-vol/'
                f'squared-return excess) = 10 cells. Pass rule: |NW t| >= 2.0 full sample AND Bonferroni-'
                f'survives (m={m}) AND sign agrees both chronological halves.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells.\n\n')
        f.write(res[['hyp', 'window', 'metric', 'n', 'mean', 'nw_t', 'mean_H1', 'mean_H2', 't_H1', 't_H2',
                     'sign_agree', 'bonf_p', 'verdict']].to_markdown(index=False))
        f.write('\n\nStrongest cell by |NW t|: %s (nw_t=%.2f, bonf_p=%.3f, n=%d, verdict=%s)\n\n'
                % (best['hyp'], best['nw_t'], best['bonf_p'], best['n'], best['verdict']))
        if holdouts:
            f.write('## Holdout check (pre-2016 vs 2016+) for PASS cells\n\n')
            f.write(pd.DataFrame(holdouts).to_markdown(index=False))
            f.write('\n\n')
        f.write('OVERALL VERDICT: ')
        if n_pass == 0:
            f.write('FAIL. No window/metric cell clears the pre-registered bar (|NW t|>=2.0 + Bonferroni + '
                    'both-halves sign agreement). The buyback-blackout / earnings-season calendar proxy does '
                    'not show a stable return or realized-vol signature in this repo\'s sample once corrected '
                    'for multiple testing - consistent with calendar_effects.py\'s broader finding that fixed '
                    'calendar/event flags mostly wash out against SPX\'s own noise. Closed - do not re-propose '
                    'this family (a true per-company blackout-intensity index, if ever available, would be a '
                    'different and more precise test, not a re-run of this proxy).\n')
        else:
            f.write(f'{n_pass} cell(s) cleared the full bar - see table above. Move the surviving hypothesis '
                    'id(s) to status=backtest_strategy in the queue for a WFCV strategy backtest before any '
                    'further action.\n')

    print(f'Wrote {OUT}/buyback_blackout_seasonality_summary.md')
    print(res[['hyp', 'window', 'metric', 'n', 'nw_t', 't_H1', 't_H2', 'sign_agree', 'bonf_p', 'verdict']]
          .to_string(index=False))
    if holdouts:
        print(pd.DataFrame(holdouts).to_string(index=False))


if __name__ == '__main__':
    main()
