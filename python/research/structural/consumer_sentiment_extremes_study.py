#!/usr/bin/env python3
"""
Pre-registered study: University of Michigan Consumer Sentiment Index
(UMCSENT) extreme-pessimism/extreme-optimism readings vs forward SPX
returns/vol.

Thesis (queue id=consumer_sentiment_extremes): the classic "buy when
consumer sentiment is at a generational low" contrarian thesis, popularized
post-2022 (UMCSENT hit an all-time low of 50.0 in June 2022, SPX rallied
hard over the following year). Mechanistically distinct from every closed
sentiment/survey family: AAII (investor positioning survey, closed) and
Google Trends fear (search behavior, PASSed) both measure something about
INVESTORS; UMCSENT is a broad HOUSEHOLD/CONSUMER attitudes survey (confidence
in personal finances, business conditions, buying conditions for durables),
a genuinely different population and mechanism (consumption/spending outlook,
not market positioning or market-directed search behavior).

CAVEAT pre-registered up front: monthly frequency is a real statistical-power
limitation, the same one that hurt margin_debt_leverage_cycle (closed FAIL
partly for this reason - 0/22 cells passed there, best |t| 1.35). UMCSENT
has deep history (1952+) but is bounded here by spy_gex_daily.csv's SPX
price series (2011-05+), giving ~185 usable months, same order of magnitude
as the margin-debt study. Still worth the near-zero data-engineering cost.

No-lookahead handling: FRED's preliminary-vs-final UMCSENT vintages are not
easily available for free, so per the pre-registered plan we use a
conservative 1-calendar-month publication lag proxy (signal date = reference
month + 1 month), then map to the next available SPX trading day on/after
that date. This is MORE conservative than reality (the preliminary reading
is public mid-month, final at month-end), so if anything it understates
rather than overstates any effect.

Data:
  - outputs/markets/cache/consumer_sentiment.csv (fetchConsumerSentiment.py,
    FRED UMCSENT, monthly since 1952-11, 677 months through 2026-09).
  - outputs/markets/cache/spy_gex_daily.csv (SPX level, 2011-05+) for prices,
    forward returns, forward realized vol.
  Usable sample: 2011-05 to 2026-09 (~185 months), bounded by the SPX series.

Pre-registered hypotheses (fixed before computing any results):
  H1 level quintiles (contrarian level test): UMCSENT level, quintiles, vs
     forward 1m (21td) and forward 3m (63td) SPX return excess over the
     eligible sub-sample's own unconditional mean. Thesis: LOW sentiment
     (q1) -> HIGHER forward return (contrarian), HIGH sentiment (q5) ->
     lower forward return. (10 cells)
  H2 momentum (6-month change) quintiles: UMCSENT 6-month change, quintiles,
     vs forward 1m and forward 3m return excess. Thesis: sentiment RISING
     off a low (q5, biggest positive 6m change) is a recovery-continuation
     signal (bullish), distinct from the static level test in H1. (10 cells)
  H3 extreme z-score events: UMCSENT z-score (60-month trailing rolling
     mean/std, no lookahead) <= -1.5 (extreme pessimism) and >= +1.5
     (extreme euphoria) vs forward 3m return excess and forward 3m realized-
     vol excess. (4 cells)

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >= 2.0
full sample AND same sign in both chronological halves. NW lag = 1 for
forward-1m cells (non-overlapping monthly sampling) and 2 for forward-3m
cells (up to 2-month overlap between consecutive monthly signals).
Bonferroni m = number of cells with a computable NW t-stat and n>=20;
bonf_p = min(1, raw_p * m). PASS requires bonf_p < 0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/consumer_sentiment_extremes_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
ZWIN = 60  # months, trailing rolling window for z-score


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
    spx['fwd21'] = spx['ret'].rolling(21).sum().shift(-21)
    spx['fwd63'] = spx['ret'].rolling(63).sum().shift(-63)
    spx['fwd63_rv'] = spx['ret'].rolling(63).std().shift(-63) * np.sqrt(252)

    cs = pd.read_csv(f'{REPO}/outputs/markets/cache/consumer_sentiment.csv', parse_dates=['date'])
    cs = cs.sort_values('date').reset_index(drop=True)
    # conservative no-lookahead proxy: signal date = reference month + 1 calendar month
    cs['pub_date'] = cs['date'] + pd.DateOffset(months=1)

    cs['chg6'] = cs['umcsent'] - cs['umcsent'].shift(6)
    cs['roll_mean'] = cs['umcsent'].rolling(ZWIN).mean()
    cs['roll_std'] = cs['umcsent'].rolling(ZWIN).std()
    cs['z'] = (cs['umcsent'] - cs['roll_mean']) / cs['roll_std']

    spx_small = spx[['date', 'fwd21', 'fwd63', 'fwd63_rv']].sort_values('date')
    # CRITICAL: merge_asof(direction='forward') on a pub_date that falls BEFORE
    # the first available SPX date would wrongly snap to that first SPX date
    # (the earliest available anchor), silently duplicating the same forward-
    # return value across every pre-2011-05 reference month (hundreds of
    # non-independent "observations" sharing one signal day). UMCSENT has
    # deep history (1952+) while spy_gex_daily.csv starts 2011-05-02, so this
    # guard is required here (unlike shorter-history series like margin debt
    # where the analogous risk window is small/absent). Filter BEFORE the
    # merge so months with no valid forward-looking SPX anchor are dropped,
    # not silently mismatched.
    cs = cs[cs['pub_date'] >= spx_small['date'].min()].reset_index(drop=True)
    merged = pd.merge_asof(cs.sort_values('pub_date'), spx_small, left_on='pub_date', right_on='date',
                            direction='forward', suffixes=('', '_signal'))
    merged = merged.rename(columns={'date_signal': 'signal_trading_date'})
    return merged


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_cell(name, family, lags, series_full, series_h1, series_h2):
    t_full = nw_t(series_full, lags)
    t1 = nw_t(series_h1, lags)
    t2 = nw_t(series_h2, lags)
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())) if len(series_h1) and len(series_h2) else False
    return dict(hyp=name, family=family, n=len(series_full),
                mean=float(series_full.mean()) if len(series_full) else np.nan,
                nw_t=t_full,
                mean_H1=float(series_h1.mean()) if len(series_h1) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def main():
    df = load()
    # usable sample: needs fwd63 (drops last 3 months) and a matched signal trading day;
    # SPX price history (spy_gex_daily.csv, 2011-05+) is the binding constraint, not UMCSENT.
    df = df.dropna(subset=['signal_trading_date', 'fwd63']).reset_index(drop=True)
    print(f'n={len(df)} months, {df["date"].min().date()} -> {df["date"].max().date()} '
          f'(reference month); signal dates {df["pub_date"].min().date()} -> {df["pub_date"].max().date()}')

    rows = []

    # NOTE on unconditional means: each family computes its own eligible
    # sub-sample's unconditional mean as the "excess" baseline (never a
    # longer/different-period global mean) - the margin_debt_leverage_cycle
    # study's documented lesson, re-applied here from the start.

    # ---- H1: UMCSENT level quintiles (contrarian level test)
    sub_all = df.dropna(subset=['umcsent']).reset_index(drop=True)
    if len(sub_all) >= 30:
        sub_all = sub_all.copy()
        uncond_fwd21_h1 = sub_all['fwd21'].mean()
        uncond_fwd63_h1 = sub_all['fwd63'].mean()
        h1_1, h1_2 = half_split(sub_all)
        sub_all['q'] = pd.qcut(sub_all['umcsent'], 5, labels=['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest'], duplicates='drop')
        for q in sub_all['q'].cat.categories:
            sub = sub_all[sub_all['q'] == q]
            dates_q = set(sub['date'])
            s1 = h1_1[h1_1['date'].isin(dates_q)]
            s2 = h1_2[h1_2['date'].isin(dates_q)]
            if len(sub) < 15:
                continue
            rows.append(test_cell(f'H1_level_{q}_fwd1m', 'H1_level', 1,
                                   sub['fwd21'] - uncond_fwd21_h1,
                                   s1['fwd21'] - uncond_fwd21_h1 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd21'] - uncond_fwd21_h1 if len(s2) else pd.Series(dtype=float)))
            rows.append(test_cell(f'H1_level_{q}_fwd3m', 'H1_level', 2,
                                   sub['fwd63'] - uncond_fwd63_h1,
                                   s1['fwd63'] - uncond_fwd63_h1 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd63'] - uncond_fwd63_h1 if len(s2) else pd.Series(dtype=float)))

    # ---- H2: 6-month momentum (change) quintiles
    sub_all = df.dropna(subset=['chg6']).reset_index(drop=True)
    if len(sub_all) >= 30:
        sub_all = sub_all.copy()
        uncond_fwd21_h2 = sub_all['fwd21'].mean()
        uncond_fwd63_h2 = sub_all['fwd63'].mean()
        h2_1, h2_2 = half_split(sub_all)
        sub_all['q'] = pd.qcut(sub_all['chg6'], 5, labels=['q1_falling_most', 'q2', 'q3', 'q4', 'q5_rising_most'], duplicates='drop')
        for q in sub_all['q'].cat.categories:
            sub = sub_all[sub_all['q'] == q]
            dates_q = set(sub['date'])
            s1 = h2_1[h2_1['date'].isin(dates_q)]
            s2 = h2_2[h2_2['date'].isin(dates_q)]
            if len(sub) < 15:
                continue
            rows.append(test_cell(f'H2_chg6_{q}_fwd1m', 'H2_momentum', 1,
                                   sub['fwd21'] - uncond_fwd21_h2,
                                   s1['fwd21'] - uncond_fwd21_h2 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd21'] - uncond_fwd21_h2 if len(s2) else pd.Series(dtype=float)))
            rows.append(test_cell(f'H2_chg6_{q}_fwd3m', 'H2_momentum', 2,
                                   sub['fwd63'] - uncond_fwd63_h2,
                                   s1['fwd63'] - uncond_fwd63_h2 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd63'] - uncond_fwd63_h2 if len(s2) else pd.Series(dtype=float)))

    # ---- H3: extreme z-score events (eligible sample = z non-null)
    z_valid = df.dropna(subset=['z']).reset_index(drop=True)
    uncond_fwd63_h3 = z_valid['fwd63'].mean() if len(z_valid) else np.nan
    uncond_fwd63_rv_h3 = z_valid['fwd63_rv'].mean() if len(z_valid) else np.nan
    h3_1, h3_2 = half_split(z_valid) if len(z_valid) >= 30 else (pd.DataFrame(), pd.DataFrame())
    pessimism = df[df['z'] <= -1.5]
    euphoria = df[df['z'] >= 1.5]
    for ev, tag in [(pessimism, 'H3_extreme_pessimism'), (euphoria, 'H3_extreme_euphoria')]:
        dates_ev = set(ev['date'])
        e1 = h3_1[h3_1['date'].isin(dates_ev)] if len(h3_1) else pd.DataFrame()
        e2 = h3_2[h3_2['date'].isin(dates_ev)] if len(h3_2) else pd.DataFrame()
        if len(ev) >= 15:
            rows.append(test_cell(f'{tag}_fwd3m_ret', 'H3_extreme', 2,
                                   ev['fwd63'] - uncond_fwd63_h3,
                                   e1['fwd63'] - uncond_fwd63_h3 if len(e1) else pd.Series(dtype=float),
                                   e2['fwd63'] - uncond_fwd63_h3 if len(e2) else pd.Series(dtype=float)))
            rows.append(test_cell(f'{tag}_fwd3m_rv', 'H3_extreme', 2,
                                   ev['fwd63_rv'] - uncond_fwd63_rv_h3,
                                   e1['fwd63_rv'] - uncond_fwd63_rv_h3 if len(e1) else pd.Series(dtype=float),
                                   e2['fwd63_rv'] - uncond_fwd63_rv_h3 if len(e2) else pd.Series(dtype=float)))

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
    res.to_csv(f'{OUT}/consumer_sentiment_extremes_results.csv', index=False)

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
    lines.append('# University of Michigan Consumer Sentiment (UMCSENT) extremes vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} monthly observations, reference months {df["date"].min().date()} to '
                  f'{df["date"].max().date()}, signal (1-month-lag proxy publication) dates '
                  f'{df["pub_date"].min().date()} to {df["pub_date"].max().date()}. Limited to 2011-05+ by '
                  'spy_gex_daily.csv price history start. See script docstring for pre-registered H1-H3.')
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
        tail += ('No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves '
                 'sign agreement). Neither the static level test, the 6-month momentum test, nor the '
                 'extreme z-score pessimism/euphoria events show a stable forward-return or forward-vol '
                 'signature in SPX 2011-2026 at monthly sampling. Consistent with the margin-debt study\'s '
                 'finding that monthly-frequency macro/survey regime variables are underpowered against '
                 "this repo's Bonferroni-corrected discipline, and with the broader pattern that household-"
                 '/investor-sentiment extremes rarely translate into a clean, stable forward-return edge '
                 'once corrected for multiple testing (Google Trends fear remains the one exception).')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in '
                 'sign - treat as noise until an independent holdout or additional data confirms it. Not '
                 'moved to backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives AND both halves agree). '
                 'Flag for backtest_strategy stage before any further action.')
    lines.append(tail)

    with open(f'{OUT}/consumer_sentiment_extremes_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/consumer_sentiment_extremes_summary.md')


if __name__ == '__main__':
    main()
