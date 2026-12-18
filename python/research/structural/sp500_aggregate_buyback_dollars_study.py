#!/usr/bin/env python3
"""
Pre-registered study: actual executed S&P 500 aggregate buyback dollar
volume (S&P Dow Jones Indices' official quarterly report) vs forward SPX
returns/vol.

Thesis (queue id=sp500_aggregate_buyback_dollars): buybacks are the single
largest source of persistent net US equity demand in most years (exceeding
pension/mutual-fund net flows per multiple sell-side desk studies). This
tests the REAL aggregate dollar flow directly, distinct from the
already-closed buyback_blackout_seasonality candidate, which used a FIXED
CALENDAR PROXY (quarter-end earnings-season weeks) for when buybacks pause
and never touched the actual $ volume.

DATA AND ITS LIMITS (read before interpreting results):
  outputs/markets/cache/sp500_buyback_quarterly.csv (fetchSp500BuybackDollars.py)
  n=37 quarters, 2016-09-30 to 2025-09-30. This is a HARD data ceiling, not
  a fetch failure: (a) the source xlsx is Akamai-WAF-blocked to every
  fetcher tried (curl, requests, headless browser, Exa, Firecrawl) so only
  historical Wayback Machine snapshots (2021-2025) could be used, each
  carrying just a rolling ~12-13 quarter window, stacked across 11
  snapshots to reconstruct back to 2016; (b) S&P DJI discontinued the
  report entirely after Q3 2025 (analyst retirement, confirmed via
  independent third-party trackers as of Oct 2026) - there is no later
  data to pull, live or otherwise. QUARTERLY frequency with n=37 is the
  thinnest sample of any study in this program (worse than the n=183
  monthly macro studies that already struggled on power alone - margin
  debt, consumer sentiment, ERP). Quintiles are not viable here (would
  leave ~7 obs/cell); this study pre-registers MEDIAN SPLITS (2 buckets,
  ~18 each) instead, and treats any result extremely skeptically given
  the power ceiling - a priori this is more likely to end FAIL on power
  grounds alone than on a genuine null, so a FAIL verdict here should NOT
  be read as strong evidence against the buyback-flow mechanism itself,
  only against this specific thin-sample operationalization of it.

Pre-registered hypotheses (fixed before computing any results):
  H1 QoQ buyback $ growth, median split (High growth / Low growth) vs
     forward 1-quarter (fwd63) return excess and forward 1-quarter
     realized-vol excess. (2 cells)
  H2 YoY buyback $ growth, median split vs forward 1-quarter (fwd63) and
     forward 2-quarter (fwd126) return excess. (2 cells)
  H3 Buyback yield level (buybacks / market value), median split vs
     forward 1-quarter (fwd63) and forward 2-quarter (fwd126) return
     excess. (2 cells)
  H4 Buyback deceleration event (YoY $ decline, binary flag - the
     pre-registered bearish-tail thesis: removal of the single largest
     persistent demand source) vs forward 1-quarter return excess and
     forward 1-quarter realized-vol excess. (2 cells)
Total m = 8 cells.

Signal timing / no-lookahead: S&P DJI publishes each quarter's report with
a ~2.5-3 month lag (e.g. Q3 2025 data announced Dec 18, 2025). The signal
date used is the REPORT RELEASE date where known (from the press releases
collected), else approximated as period-end + 80 calendar days (the
observed lag for the Wayback-era quarters, cross-checked against the known
release dates: Q4'24 released 2025-03-19 = period-end+78d; Q1'25 released
2025-06-25 = period-end+86d; Q2'25 released 2025-09-17 = period-end+79d;
Q3'25 released 2025-12-18 = period-end+79d - all cluster tightly around
80 days, so +80d is a safe no-lookahead proxy for the quarters where the
exact release date wasn't separately collected).

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >= 2.0
full sample AND same sign in both chronological halves. NW LAG CONVENTION
(corrected during dev - see DEV NOTE below): since the SIGNAL itself is
already quarterly (not daily), the Hodrick overlap-correction day-count
rule (lag ~= horizon_days-1) does not apply - that rule is for a daily-
sampled signal with a multi-day forward target. Here the right lag is
measured in SAMPLES (quarters), matching margin_debt_leverage_cycle_study's
convention for its monthly-sampled signal (lag=1 for its 1-month-forward
cells, lag=2 for its 3-month-forward cells): lag=1 for fwd63 (1-quarter-
ahead target, ~0 quarters of overlap between adjacent quarterly samples'
forward windows) and lag=2 for fwd126 (2-quarter-ahead target, ~1 quarter
of overlap). Bonferroni m=8;
bonf_p = min(1, raw_p * m). PASS requires bonf_p < 0.10 AND both-halves
sign agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise. Cell minimum n=15 (even lower bar than usual,
explicitly because of the n=37 ceiling - flagged, not hidden).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/sp500_aggregate_buyback_dollars_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'

# Known exact release dates (collected from press releases); all others
# approximated as period_end + 80 calendar days (see docstring).
KNOWN_RELEASE_DATES = {
    '2024-12-31': '2025-03-19',
    '2025-03-31': '2025-06-25',
    '2025-06-30': '2025-09-17',
    '2025-09-30': '2025-12-18',
}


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
    spx = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    spx = spx[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    spx['ret'] = spx['price'].pct_change()
    spx['fwd63'] = spx['ret'].rolling(63).sum().shift(-63)
    spx['fwd126'] = spx['ret'].rolling(126).sum().shift(-126)
    spx['fwd63_rv'] = spx['ret'].rolling(63).std().shift(-63) * np.sqrt(252)

    bb = pd.read_csv(f'{REPO}/outputs/markets/cache/sp500_buyback_quarterly.csv', parse_dates=['period_date'])
    bb = bb.sort_values('period_date').reset_index(drop=True)
    bb['period_str'] = bb['period_date'].dt.strftime('%Y-%m-%d')
    bb['release_date'] = bb['period_str'].map(KNOWN_RELEASE_DATES)
    bb['release_date'] = pd.to_datetime(bb['release_date'])
    approx_mask = bb['release_date'].isna()
    bb.loc[approx_mask, 'release_date'] = bb.loc[approx_mask, 'period_date'] + pd.Timedelta(80, unit='D')

    bb['buybacks_qoq'] = bb['buybacks'] / bb['buybacks'].shift(1) - 1.0
    bb['buybacks_yoy'] = bb['buybacks'] / bb['buybacks'].shift(4) - 1.0
    bb['decel_event'] = bb['buybacks_yoy'] < 0

    spx_small = spx[['date', 'fwd63', 'fwd126', 'fwd63_rv']].sort_values('date')
    merged = pd.merge_asof(bb.sort_values('release_date'), spx_small, left_on='release_date', right_on='date',
                            direction='forward', suffixes=('', '_signal'))
    merged = merged.rename(columns={'date': 'signal_trading_date'})
    return merged


def half_split(df):
    mid = df['period_date'].iloc[len(df) // 2]
    return df[df['period_date'] < mid], df[df['period_date'] >= mid]


def test_cell(name, family, lags, series_full, series_h1, series_h2, n_min=15):
    if len(series_full.dropna()) < n_min:
        return None
    t_full = nw_t(series_full, lags)
    t1 = nw_t(series_h1, lags) if len(series_h1) else np.nan
    t2 = nw_t(series_h2, lags) if len(series_h2) else np.nan
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())) if len(series_h1) and len(series_h2) else False
    return dict(hyp=name, family=family, n=int(series_full.dropna().shape[0]),
                mean=float(series_full.mean()) if len(series_full) else np.nan,
                nw_t=t_full,
                mean_H1=float(series_h1.mean()) if len(series_h1) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def main():
    df = load()
    df = df.dropna(subset=['signal_trading_date', 'fwd63']).reset_index(drop=True)
    print(f'n={len(df)} quarters, {df["period_date"].min().date()} -> {df["period_date"].max().date()} '
          f'(reference quarter-end); signal dates {df["release_date"].min().date()} -> '
          f'{df["release_date"].max().date()}')

    rows = []

    # ---- H1: QoQ buyback $ growth, median split
    sub = df.dropna(subset=['buybacks_qoq']).reset_index(drop=True)
    if len(sub) >= 20:
        uncond63 = sub['fwd63'].mean()
        uncond63_rv = sub['fwd63_rv'].mean()
        h1, h2 = half_split(sub)
        med = sub['buybacks_qoq'].median()
        for tag, mask_fn in [('low', lambda d: d['buybacks_qoq'] <= med), ('high', lambda d: d['buybacks_qoq'] > med)]:
            s = sub[mask_fn(sub)]
            s1 = h1[mask_fn(h1)]
            s2 = h2[mask_fn(h2)]
            r = test_cell(f'H1_qoqGrowth_{tag}_fwd63ret', 'H1_qoq_growth', 1,
                          s['fwd63'] - uncond63, s1['fwd63'] - uncond63, s2['fwd63'] - uncond63)
            if r:
                rows.append(r)
            r = test_cell(f'H1_qoqGrowth_{tag}_fwd63rv', 'H1_qoq_growth', 1,
                          s['fwd63_rv'] - uncond63_rv, s1['fwd63_rv'] - uncond63_rv, s2['fwd63_rv'] - uncond63_rv)
            if r:
                rows.append(r)

    # ---- H2: YoY buyback $ growth, median split
    sub = df.dropna(subset=['buybacks_yoy']).reset_index(drop=True)
    if len(sub) >= 20:
        uncond63 = sub['fwd63'].mean()
        sub126 = sub.dropna(subset=['fwd126'])
        uncond126 = sub126['fwd126'].mean() if len(sub126) else np.nan
        h1, h2 = half_split(sub)
        h1_126, h2_126 = half_split(sub126) if len(sub126) else (pd.DataFrame(), pd.DataFrame())
        med = sub['buybacks_yoy'].median()
        for tag, mask_fn in [('low', lambda d: d['buybacks_yoy'] <= med), ('high', lambda d: d['buybacks_yoy'] > med)]:
            s = sub[mask_fn(sub)]
            s1 = h1[mask_fn(h1)]
            s2 = h2[mask_fn(h2)]
            r = test_cell(f'H2_yoyGrowth_{tag}_fwd63ret', 'H2_yoy_growth', 1,
                          s['fwd63'] - uncond63, s1['fwd63'] - uncond63, s2['fwd63'] - uncond63)
            if r:
                rows.append(r)
            if len(sub126):
                s126 = sub126[mask_fn(sub126)]
                s1_126 = h1_126[mask_fn(h1_126)] if len(h1_126) else pd.Series(dtype=float)
                s2_126 = h2_126[mask_fn(h2_126)] if len(h2_126) else pd.Series(dtype=float)
                r = test_cell(f'H2_yoyGrowth_{tag}_fwd126ret', 'H2_yoy_growth', 2,
                              s126['fwd126'] - uncond126, s1_126['fwd126'] - uncond126 if len(s1_126) else pd.Series(dtype=float),
                              s2_126['fwd126'] - uncond126 if len(s2_126) else pd.Series(dtype=float))
                if r:
                    rows.append(r)

    # ---- H3: buyback yield level, median split
    sub = df.dropna(subset=['buyback_yield']).reset_index(drop=True)
    if len(sub) >= 20:
        uncond63 = sub['fwd63'].mean()
        sub126 = sub.dropna(subset=['fwd126'])
        uncond126 = sub126['fwd126'].mean() if len(sub126) else np.nan
        h1, h2 = half_split(sub)
        h1_126, h2_126 = half_split(sub126) if len(sub126) else (pd.DataFrame(), pd.DataFrame())
        med = sub['buyback_yield'].median()
        for tag, mask_fn in [('low', lambda d: d['buyback_yield'] <= med), ('high', lambda d: d['buyback_yield'] > med)]:
            s = sub[mask_fn(sub)]
            s1 = h1[mask_fn(h1)]
            s2 = h2[mask_fn(h2)]
            r = test_cell(f'H3_yieldLevel_{tag}_fwd63ret', 'H3_yield_level', 1,
                          s['fwd63'] - uncond63, s1['fwd63'] - uncond63, s2['fwd63'] - uncond63)
            if r:
                rows.append(r)
            if len(sub126):
                s126 = sub126[mask_fn(sub126)]
                s1_126 = h1_126[mask_fn(h1_126)] if len(h1_126) else pd.Series(dtype=float)
                s2_126 = h2_126[mask_fn(h2_126)] if len(h2_126) else pd.Series(dtype=float)
                r = test_cell(f'H3_yieldLevel_{tag}_fwd126ret', 'H3_yield_level', 2,
                              s126['fwd126'] - uncond126, s1_126['fwd126'] - uncond126 if len(s1_126) else pd.Series(dtype=float),
                              s2_126['fwd126'] - uncond126 if len(s2_126) else pd.Series(dtype=float))
                if r:
                    rows.append(r)

    # ---- H4: buyback deceleration event (YoY $ decline)
    sub = df.dropna(subset=['decel_event']).reset_index(drop=True)
    uncond63 = sub['fwd63'].mean() if len(sub) else np.nan
    uncond63_rv = sub['fwd63_rv'].mean() if len(sub) else np.nan
    h1, h2 = half_split(sub) if len(sub) >= 20 else (pd.DataFrame(), pd.DataFrame())
    ev = sub[sub['decel_event'] == True]  # noqa: E712
    if len(ev) >= 15:
        dates_ev = set(ev['period_date'])
        e1 = h1[h1['period_date'].isin(dates_ev)] if len(h1) else pd.DataFrame()
        e2 = h2[h2['period_date'].isin(dates_ev)] if len(h2) else pd.DataFrame()
        r = test_cell('H4_decelEvent_fwd63ret', 'H4_decel_event', 1,
                       ev['fwd63'] - uncond63, e1['fwd63'] - uncond63 if len(e1) else pd.Series(dtype=float),
                       e2['fwd63'] - uncond63 if len(e2) else pd.Series(dtype=float))
        if r:
            rows.append(r)
        r = test_cell('H4_decelEvent_fwd63rv', 'H4_decel_event', 1,
                       ev['fwd63_rv'] - uncond63_rv, e1['fwd63_rv'] - uncond63_rv if len(e1) else pd.Series(dtype=float),
                       e2['fwd63_rv'] - uncond63_rv if len(e2) else pd.Series(dtype=float))
        if r:
            rows.append(r)
    else:
        print(f'H4 decel event count ({len(ev)}) below n_min=15 - skipped, not run as a cell.')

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
    res.to_csv(f'{OUT}/sp500_aggregate_buyback_dollars_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].eq('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    if n_pass > 0:
        overall = 'PASS'
    elif n_partial > 0:
        overall = 'PARTIAL'
    else:
        overall = 'FAIL'

    lines = []
    lines.append('# Actual S&P 500 aggregate buyback dollar volume vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} quarterly observations, reference quarters {df["period_date"].min().date()} to '
                  f'{df["period_date"].max().date()}, signal (release) dates {df["release_date"].min().date()} to '
                  f'{df["release_date"].max().date()}. **Hard data ceiling (not a fetch failure): the source xlsx '
                  'is WAF-blocked to every fetcher tried, so this is a Wayback-snapshot reconstruction (2016-2024) '
                  'plus 4 final quarters from press releases; S&P DJI discontinued the whole report after Q3 2025 '
                  '(analyst retirement) so there is no later data to add.** Quintiles are not viable at n=37; this '
                  'study pre-registers MEDIAN SPLITS instead. See script docstring for full H1-H4 pre-registration '
                  'and the explicit power caveat.')
    lines.append('')
    lines.append(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                  f'({m} had a computable NW t-stat, Bonferroni m={m}).')
    lines.append('')
    lines.append(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                  f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                  f'verdict={best["verdict"]}.')
    lines.append('')
    lines.append(res.to_markdown(index=False))
    lines.append('')
    lines.append('')
    tail = f'OVERALL VERDICT: {overall}. '
    if overall == 'FAIL':
        tail += ('No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves sign '
                 'agreement). Given the n=37 quarterly ceiling (median splits leaving ~18 obs/bucket), this FAIL '
                 'is underpowered evidence, not strong evidence against the buyback-flow mechanism - treat as '
                 '"not demonstrated with available data" rather than "disproven". Do not re-propose this exact '
                 'operationalization without a materially longer or higher-frequency buyback series (none known '
                 'to be freely available as of 2026-11).')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - '
                 'treat as noise given the severe power limitation here. Not moved to backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives AND both halves agree) DESPITE the '
                 'n=37 power ceiling - unusually strong signal to clear that bar this thin. Flag for '
                 'backtest_strategy stage before any further action, but treat with extra skepticism given the '
                 'tiny sample and note this prominently when flagging James.')
    lines.append(tail)

    with open(f'{OUT}/sp500_aggregate_buyback_dollars_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/sp500_aggregate_buyback_dollars_summary.md')


if __name__ == '__main__':
    main()
