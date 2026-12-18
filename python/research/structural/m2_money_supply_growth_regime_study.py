#!/usr/bin/env python3
"""
Pre-registered study: FRED M2SL (M2 Money Stock) YoY growth-rate regime
(and level regime, as a secondary cut) vs forward SPX return/vol.

Thesis (queue id=m2_money_supply_growth_regime): the classic monetarist
liquidity-driver signal - M2 is the broad monetary aggregate (currency +
checking + savings + retail MMF + small time deposits) that Friedman-style
theory ties to asset-price inflation with a lag. The 2021-2022 M2 growth
spike (COVID stimulus) and the 2023 unprecedented YoY M2 contraction (the
first outright YoY decline in M2SL's recorded history) are widely-cited
(if contested) explanations for 2021 equity froth and 2022's selloff.
Mechanistically distinct from every closed liquidity/flow family in this
program: net_liquidity (closed/PASS-partial) measures Fed reserves minus
RRP minus TGA, a narrow central-bank-balance-sheet plumbing quantity, not
the broad money stock; money_market_fund_cash_sidelines (closed) measures
MMF cash allocation specifically (a sub-component of M2, not M2 itself).

SKEPTICAL PRIOR pre-registered explicitly up front: academic consensus has
largely discredited simple M2-growth equity-timing models since the 1980s
(money-demand instability post-financial-deregulation, Goodhart's Law - any
monetary aggregate targeted/watched by policymakers tends to lose its
former statistical relationship). This program's own margin_debt,
consumer_sentiment, MMF-cash, NFCI, TIC-flows monthly-macro tests have
mostly failed on power/credibility grounds already. This is the cheapest
possible test (zero new engineering beyond one FRED pull) of the single
most-cited monetary aggregate, run mainly to close out the money-supply
angle explicitly rather than leave it untested.

MONTHLY FREQUENCY CAVEAT (same repeated limitation as margin_debt,
consumer_sentiment, ERP, NFCI, MMF-cash in this program): ~180 usable
months is a real statistical-power ceiling.

SCALE CONFOUND GUARD: nominal M2SL has grown mechanically from ~$8.8T
(2011) to ~$22T (2026), driven by secular economic growth and the 2020-2021
QE/stimulus episode, not by a stationary "liquidity regime". Per this
program's standing discipline (tic_foreign_equity_flows / money_market_
fund_cash_sidelines), we NEVER sort on the raw dollar level - every feature
is a TRAILING, NO-LOOKAHEAD 36-month rolling z-score (level z-score and
YoY-growth-rate z-score), computed using only data up to and including the
current month, before quintiling.

Data:
  - outputs/markets/cache/m2_money_supply.csv (fetchM2MoneySupply.py, FRED
    M2SL, monthly SA, 1959-01 to 2026-10). Signal date = reference month-end
    + 1 calendar month (conservative no-lookahead proxy; the actual H.6
    release for M2SL is ~3 weeks after month-end, so +1 month is at least as
    conservative as money_market_fund_cash_sidelines_study.py's identical
    convention for the same FRED H.6 series family).
  - outputs/markets/cache/spy_gex_daily.csv (SPX level, 2011-05+) for prices,
    forward returns, forward realized vol.
  Usable sample: 2011-05 to ~2026-07 (bounded by the SPX series and by the
  36-month rolling-z warmup within that bound).

CRITICAL lookahead-snap guard (same bug family already flagged for
consumer_sentiment_extremes / senior_loan_officer_lending_standards /
tic_foreign_equity_flows): M2SL history runs back to 1959 while
spy_gex_daily.csv starts 2011-05-02. Filter signal_date >= SPX-series-min
BEFORE merge_asof(direction='forward'), never after, or every pre-2011
month silently snaps to the single earliest SPX date and manufactures a
spurious mechanical PASS from duplicated non-independent rows.

Pre-registered hypotheses (fixed before computing any results):
  H1 level z-score quintiles: M2SL 36mo-trailing z-score, quintiles, vs
     forward 1m (21td) and forward 3m (63td) SPX return excess over the
     eligible sub-sample's own unconditional mean. Thesis: ambiguous a
     priori (could be contrarian dry-powder-bullish at high z, or
     risk-off-caution-bearish at high z) - test both directions via the
     quintile sort, no directional pre-commitment on sign. (10 cells)
  H2 YoY growth-rate z-score quintiles: M2SL 12-month % growth, 36mo-
     trailing z-score, quintiles, vs forward 1m and forward 3m return
     excess. Thesis (the program's PRIMARY pre-registered claim, per the
     queue's own "growth regime" framing): RISING M2 growth (q5, monetary
     expansion, classic monetarist asset-inflation channel) -> higher
     forward return; FALLING/contracting M2 growth (q1, monetary
     tightening) -> lower forward return. (10 cells)
  H3 extreme events: growth-rate z-score >= +1.5 (extreme M2 expansion
     shock, e.g. 2020-2021 QE) and <= -1.5 (extreme M2 contraction shock,
     e.g. 2023's unprecedented outright YoY decline) vs forward 3m return
     excess and forward 3m realized-vol excess. (4 cells)

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >= 2.0
full sample AND same sign in both chronological halves. NW lag = 1 for
forward-1m cells (non-overlapping monthly sampling) and 2 for forward-3m
cells (up to 2-month overlap between consecutive monthly signals) - same
convention as consumer_sentiment_extremes_study.py / money_market_fund_
cash_sidelines_study.py. Bonferroni m = number of cells with a computable
NW t-stat and n>=20; bonf_p = min(1, raw_p * m). PASS requires bonf_p < 0.10
AND both-halves sign agreement. PARTIAL = clears t but fails Bonferroni or
one half disagrees. FAIL otherwise.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/m2_money_supply_growth_regime_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
ZWIN = 36  # months, trailing rolling window for z-score (no lookahead)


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

    m2 = pd.read_csv(f'{REPO}/outputs/markets/cache/m2_money_supply.csv', parse_dates=['date'])
    m2 = m2.sort_values('date').reset_index(drop=True)
    # conservative no-lookahead proxy: signal date = reference month + 1 calendar month
    m2['pub_date'] = m2['date'] + pd.DateOffset(months=1)

    # trailing, no-lookahead 36mo rolling z-score of the level
    roll_mean = m2['m2sl'].rolling(ZWIN).mean()
    roll_std = m2['m2sl'].rolling(ZWIN).std()
    m2['level_z'] = (m2['m2sl'] - roll_mean) / roll_std

    # YoY growth rate, then z-scored the same trailing no-lookahead way
    m2['yoy_growth'] = m2['m2sl'] / m2['m2sl'].shift(12) - 1.0
    g_mean = m2['yoy_growth'].rolling(ZWIN).mean()
    g_std = m2['yoy_growth'].rolling(ZWIN).std()
    m2['growth_z'] = (m2['yoy_growth'] - g_mean) / g_std

    spx_small = spx[['date', 'fwd21', 'fwd63', 'fwd63_rv']].sort_values('date')
    # CRITICAL: filter before merging to avoid the lookahead-snap bug
    # (M2SL starts 1959, spy_gex_daily.csv starts 2011-05-02)
    m2 = m2[m2['pub_date'] >= spx_small['date'].min()].reset_index(drop=True)
    merged = pd.merge_asof(m2.sort_values('pub_date'), spx_small, left_on='pub_date', right_on='date',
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
    df = df.dropna(subset=['signal_trading_date', 'fwd63']).reset_index(drop=True)
    print(f'n={len(df)} months, {df["date"].min().date()} -> {df["date"].max().date()} '
          f'(reference month); signal dates {df["pub_date"].min().date()} -> {df["pub_date"].max().date()}')

    rows = []

    # ---- H1: level 36mo-trailing z-score quintiles
    sub_all = df.dropna(subset=['level_z']).reset_index(drop=True)
    if len(sub_all) >= 30:
        sub_all = sub_all.copy()
        uncond_fwd21_h1 = sub_all['fwd21'].mean()
        uncond_fwd63_h1 = sub_all['fwd63'].mean()
        h1_1, h1_2 = half_split(sub_all)
        sub_all['q'] = pd.qcut(sub_all['level_z'], 5, labels=['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest'], duplicates='drop')
        for q in sub_all['q'].cat.categories:
            sub = sub_all[sub_all['q'] == q]
            dates_q = set(sub['date'])
            s1 = h1_1[h1_1['date'].isin(dates_q)]
            s2 = h1_2[h1_2['date'].isin(dates_q)]
            if len(sub) < 15:
                continue
            rows.append(test_cell(f'H1_levelz_{q}_fwd1m', 'H1_level', 1,
                                   sub['fwd21'] - uncond_fwd21_h1,
                                   s1['fwd21'] - uncond_fwd21_h1 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd21'] - uncond_fwd21_h1 if len(s2) else pd.Series(dtype=float)))
            rows.append(test_cell(f'H1_levelz_{q}_fwd3m', 'H1_level', 2,
                                   sub['fwd63'] - uncond_fwd63_h1,
                                   s1['fwd63'] - uncond_fwd63_h1 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd63'] - uncond_fwd63_h1 if len(s2) else pd.Series(dtype=float)))

    # ---- H2: YoY growth-rate 36mo-trailing z-score quintiles (primary thesis)
    sub_all = df.dropna(subset=['growth_z']).reset_index(drop=True)
    if len(sub_all) >= 30:
        sub_all = sub_all.copy()
        uncond_fwd21_h2 = sub_all['fwd21'].mean()
        uncond_fwd63_h2 = sub_all['fwd63'].mean()
        h2_1, h2_2 = half_split(sub_all)
        sub_all['q'] = pd.qcut(sub_all['growth_z'], 5, labels=['q1_contracting_most', 'q2', 'q3', 'q4', 'q5_expanding_most'], duplicates='drop')
        for q in sub_all['q'].cat.categories:
            sub = sub_all[sub_all['q'] == q]
            dates_q = set(sub['date'])
            s1 = h2_1[h2_1['date'].isin(dates_q)]
            s2 = h2_2[h2_2['date'].isin(dates_q)]
            if len(sub) < 15:
                continue
            rows.append(test_cell(f'H2_growthz_{q}_fwd1m', 'H2_growth', 1,
                                   sub['fwd21'] - uncond_fwd21_h2,
                                   s1['fwd21'] - uncond_fwd21_h2 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd21'] - uncond_fwd21_h2 if len(s2) else pd.Series(dtype=float)))
            rows.append(test_cell(f'H2_growthz_{q}_fwd3m', 'H2_growth', 2,
                                   sub['fwd63'] - uncond_fwd63_h2,
                                   s1['fwd63'] - uncond_fwd63_h2 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd63'] - uncond_fwd63_h2 if len(s2) else pd.Series(dtype=float)))

    # ---- H3: extreme growth-z-score shock events
    g_valid = df.dropna(subset=['growth_z']).reset_index(drop=True)
    uncond_fwd63_h3 = g_valid['fwd63'].mean() if len(g_valid) else np.nan
    uncond_fwd63_rv_h3 = g_valid['fwd63_rv'].mean() if len(g_valid) else np.nan
    h3_1, h3_2 = half_split(g_valid) if len(g_valid) >= 30 else (pd.DataFrame(), pd.DataFrame())
    contraction_shock = df[df['growth_z'] <= -1.5]
    expansion_shock = df[df['growth_z'] >= 1.5]
    for ev, tag in [(contraction_shock, 'H3_contraction_shock'), (expansion_shock, 'H3_expansion_shock')]:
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
        else:
            print(f'{tag}: n={len(ev)} below n>=15 minimum, skipped')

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
    res.to_csv(f'{OUT}/m2_money_supply_growth_regime_results.csv', index=False)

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
    lines.append('# FRED M2SL (M2 Money Stock) growth/level regime vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} monthly observations, reference months {df["date"].min().date()} to '
                 f'{df["date"].max().date()}, signal (1-month-lag publication proxy) dates '
                 f'{df["pub_date"].min().date()} to {df["pub_date"].max().date()}. Limited to 2011-05+ by '
                 'spy_gex_daily.csv price history start plus the 36-month rolling-z warmup. See script docstring '
                 'for pre-registered H1-H3 and the classic monetarist-decline skeptical prior. All features are '
                 'trailing no-lookahead 36-month rolling z-scores (never raw-dollar-level quintiles) to avoid a '
                 'mechanical scale-growth confound (M2SL grew from ~$8.8T to ~$22T over the 2011-2026 study window).')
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
                 'agreement). Neither the level z-score test, the YoY growth-rate z-score test (the program\'s '
                 'primary pre-registered claim), nor the extreme expansion/contraction shock events show a stable '
                 'forward-return or forward-vol signature in SPX 2011-2026 at monthly sampling. Confirms the '
                 'pre-registered skeptical prior that simple M2-growth equity-timing models do not survive this '
                 'repo\'s discipline, consistent with the program\'s broader pattern that monthly-frequency macro/'
                 'flow variables are underpowered against the Bonferroni-corrected bar.')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - '
                 'treat as noise until an independent holdout or additional data confirms it. Not moved to '
                 'backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives AND both halves agree). Flag for '
                 'backtest_strategy stage before any further action.')
    lines.append(tail)

    with open(f'{OUT}/m2_money_supply_growth_regime_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/m2_money_supply_growth_regime_summary.md')


if __name__ == '__main__':
    main()
