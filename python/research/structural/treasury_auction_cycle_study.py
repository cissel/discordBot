#!/usr/bin/env python3
"""
Pre-registered study: Treasury coupon-auction cycle effect on SPX.

Thesis (queue id=treasury_auction_cycle): the Treasury's monthly 3-Year /
10-Year / 30-Year "long coupon" refunding auctions (plus reopenings) force
primary dealers to absorb large blocks of duration supply. Around the
auction close (1:00pm ET results), rates can move sharply as the market
prices in the stop-out yield vs when-issued levels; that rates move has
sometimes been argued to spill into equities same-day (duration-driven risk
reallocation) or the next day (post-auction relief/disappointment drift).
Distinct mechanism from every closed family in PRIOR_FINDINGS.md - this is
the first test of Treasury supply/auction-cycle timing in this repo.

Data: outputs/markets/cache/treasury_auctions.csv (TreasuryDirect TA_WS API,
fetchTreasuryAuctions.py), auction_date = competitiveAuctionCloseDate (the
day bids are submitted / results announced ~1pm ET - the actual auction
event, not announcement or settlement). n=571 auctions 2011-01-11 to
2026-10-08 across 3Y/10Y/30Y tenors (original issues + reopenings).
SPX price series: outputs/markets/cache/spy_gex_daily.csv (longest daily
price history in this repo, same source calendar_effects.py uses).

Auction dates are mapped onto the SPX trading-day calendar by exact match
(auctions always fall on a trading day; any that don't match an SPX
trading day - e.g. before the SPX series starts in May 2011 - are dropped,
no lookahead risk since this is a hard calendar fact known from the
original announcement, days in advance of the auction).

Pre-registered windows (6), fixed before computing any results:
  AuctionDay_3Y    SPX trading day == a 3-Year note auction date
  AuctionDay_10Y   SPX trading day == a 10-Year note auction date (incl.
                   9y10m/9y11m reopenings)
  AuctionDay_30Y   SPX trading day == a 30-Year bond auction date (incl.
                   29y10m/29y11m reopenings)
  AuctionDay_Any   union of the three above (any coupon auction that day;
                   3Y+10Y+30Y auctions can occasionally land on different
                   days within the same refunding week, so this is not a
                   simple sum)
  PreAuctionDay_Any  the SPX trading day immediately BEFORE an
                     AuctionDay_Any event (known in advance from the
                     public auction announcement, ~1 week ahead)
  PostAuctionDay_Any the SPX trading day immediately AFTER an
                     AuctionDay_Any event

Pre-registered hypotheses, 12 cells (6 windows x 2 metrics):
  H1  same-day return excess (window mean return - unconditional mean)
  H2  same-day realized-vol excess (squared-return excess over the
      unconditional mean squared return, a vol-regime proxy, not annualized)
Thesis direction: no strong prior on sign (literature is genuinely mixed on
auction-day equity spillover); AuctionDay_Any and PostAuctionDay_Any are the
two cells closest to the thesis's claimed mechanism (results shock -> rates
move -> equities react same day or the next day).

Newey-West t-stat (Bartlett kernel), lags=5 for all cells (single, mostly
non-overlapping event days spread roughly monthly per tenor - no
multi-day-overlap structure like calendar TOM windows, so a short lag is
appropriate and matches the "reference cell" convention (lags=5) used for
non-overlapping windows in buyback_blackout_seasonality_study.py).
Full sample + chronological half-split (same sign required in both halves).
Bonferroni m = 12 (all cells have a computable NW t-stat, n well above 30
except possibly 30Y given historically lower frequency - checked at runtime).
PASS requires |NW t| >= 2.0 full sample, bonf_p < 0.10, AND same sign in
both halves. PARTIAL = clears t but fails Bonferroni or one half. FAIL
otherwise. Any PASS gets a pre-2016 vs 2016+ holdout check before being
called real, per PRIOR_FINDINGS.md standing discipline.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/treasury_auction_cycle_study.py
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


def load_spx():
    px = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    px = px[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    px['ret'] = px['price'].pct_change()
    px = px.dropna(subset=['ret']).reset_index(drop=True)
    return px


def load_auctions():
    au = pd.read_csv(f'{REPO}/outputs/markets/cache/treasury_auctions.csv', parse_dates=['auction_date'])
    return au


def build_flags(df, auctions):
    td = pd.DatetimeIndex(df['date'])
    pos = pd.Series(np.arange(len(td)), index=td)
    n = len(td)

    def tenor_flag(tenor):
        dates = auctions.loc[auctions['tenor'] == tenor, 'auction_date']
        dates = pd.DatetimeIndex([d for d in dates if d in td])
        f = np.zeros(n, bool)
        if len(dates):
            f[pos[dates].values] = True
        return f, dates

    f3y, d3y = tenor_flag('3Y')
    f10y, d10y = tenor_flag('10Y')
    f30y, d30y = tenor_flag('30Y')
    f_any = f3y | f10y | f30y

    any_idx = np.where(f_any)[0]
    f_pre = np.zeros(n, bool)
    f_post = np.zeros(n, bool)
    pre_idx = any_idx - 1
    post_idx = any_idx + 1
    f_pre[pre_idx[pre_idx >= 0]] = True
    f_post[post_idx[post_idx < n]] = True
    # pre/post windows should not double-count days that are themselves auction days
    f_pre = f_pre & ~f_any
    f_post = f_post & ~f_any

    df = df.copy()
    df['AuctionDay_3Y'] = f3y
    df['AuctionDay_10Y'] = f10y
    df['AuctionDay_30Y'] = f30y
    df['AuctionDay_Any'] = f_any
    df['PreAuctionDay_Any'] = f_pre
    df['PostAuctionDay_Any'] = f_post
    n_matched = len(d3y) + len(d10y) + len(d30y)
    n_total = len(auctions)
    return df, n_matched, n_total


WINDOWS = ['AuctionDay_3Y', 'AuctionDay_10Y', 'AuctionDay_30Y',
           'AuctionDay_Any', 'PreAuctionDay_Any', 'PostAuctionDay_Any']


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_metric(name, window, metric, series_full, series_h1, series_h2):
    t_full = nw_t(series_full)
    t1 = nw_t(series_h1)
    t2 = nw_t(series_h2)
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
    t_pre = nw_t(pre[metric_col] - uncond)
    t_post = nw_t(post[metric_col] - uncond)
    sign_agree = np.sign(pre[metric_col].mean() - uncond) == np.sign(post[metric_col].mean() - uncond)
    return dict(window=window, n_pre2016=len(pre), n_2016plus=len(post),
                t_pre2016=t_pre, t_2016plus=t_post, sign_agree_holdout=bool(sign_agree))


def main():
    spx = load_spx()
    auctions = load_auctions()
    df, n_matched, n_total = build_flags(spx, auctions)
    df['ret_sq'] = df['ret'] ** 2
    uncond_ret = df['ret'].mean()
    uncond_retsq = df['ret_sq'].mean()
    h1a, h2a = half_split(df)

    rows = []
    for win in WINDOWS:
        sub = df[df[win]]
        sub1 = h1a[h1a[win]]
        sub2 = h2a[h2a[win]]
        rows.append(test_metric(f'{win}_ret_excess', win, 'ret_excess',
                                 sub['ret'] - uncond_ret, sub1['ret'] - uncond_ret, sub2['ret'] - uncond_ret))
        rows.append(test_metric(f'{win}_vol_excess', win, 'vol_excess',
                                 sub['ret_sq'] - uncond_retsq, sub1['ret_sq'] - uncond_retsq,
                                 sub2['ret_sq'] - uncond_retsq))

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
    res.to_csv(f'{OUT}/treasury_auction_cycle_results.csv', index=False)

    n_pass = (res['verdict'] == 'PASS').sum()
    n_partial = res['verdict'].str.startswith('PARTIAL').sum()
    n_fail = (res['verdict'] == 'FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    holdouts = []
    if n_pass > 0:
        for win in res.loc[res['verdict'] == 'PASS', 'window'].unique():
            for metric_col_try, uncond in [('ret', uncond_ret), ('ret_sq', uncond_retsq)]:
                hc = holdout_check(df, win, metric_col_try, uncond)
                if hc is not None:
                    hc['metric'] = metric_col_try
                    holdouts.append(hc)

    with open(f'{OUT}/treasury_auction_cycle_summary.md', 'w') as f:
        f.write(f'# Treasury coupon-auction cycle effect on SPX (n={len(df)} trading days, '
                f'{df["date"].min().date()} to {df["date"].max().date()})\n\n')
        f.write(f'Data: {n_total} Treasury auction events 2011-01-11 to 2026-10-08 (TreasuryDirect TA_WS API, '
                f'3Y/10Y/30Y incl. reopenings), {n_matched} matched to an SPX trading day. Event date = '
                f'competitiveAuctionCloseDate (bids close / results announced ~1pm ET).\n\n')
        f.write('Windows: AuctionDay_3Y / AuctionDay_10Y / AuctionDay_30Y (single-tenor auction days), '
                'AuctionDay_Any (union), PreAuctionDay_Any / PostAuctionDay_Any (trading day immediately '
                'before/after any auction day, excluding auction days themselves).\n\n')
        f.write(f'Pre-registered: 6 windows x 2 metrics (same-day return excess, same-day realized-vol/'
                f'squared-return excess) = 12 cells. Pass rule: |NW t| >= 2.0 full sample AND Bonferroni-'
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
                    'both-halves sign agreement). The Treasury coupon-auction cycle (3Y/10Y/30Y auction day, '
                    'the day before, or the day after) does not show a stable SPX return or realized-vol '
                    'signature in this repo\'s sample once corrected for multiple testing. Closed - do not '
                    're-propose this family (a true intraday rates-vs-equities tick-level study, if a data '
                    'source were available, would be a different and more precise test, not a re-run of this '
                    'daily-close proxy).\n')
        else:
            f.write(f'{n_pass} cell(s) cleared the full bar - see table above. Move the surviving hypothesis '
                    'id(s) to status=backtest_strategy in the queue for a WFCV strategy backtest before any '
                    'further action.\n')

    print(f'Wrote {OUT}/treasury_auction_cycle_summary.md')
    print(f'n_matched={n_matched}/{n_total} auctions matched to SPX trading days')
    print(res[['hyp', 'window', 'metric', 'n', 'nw_t', 't_H1', 't_H2', 'sign_agree', 'bonf_p', 'verdict']]
          .to_string(index=False))
    if holdouts:
        print(pd.DataFrame(holdouts).to_string(index=False))


if __name__ == '__main__':
    main()
