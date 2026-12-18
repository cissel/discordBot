#!/usr/bin/env python3
"""
Pre-registered study: S&P 500 "Fed Model" Equity Risk Premium (ERP) vs
forward SPX returns/vol.

Thesis (queue id=equity_risk_premium_fed_model): ERP = S&P 500 trailing-12m
earnings yield (E/P) minus the 10-year Treasury yield (DGS10). This is the
program's FIRST valuation-based candidate - every other closed/tested family
is flow, positioning, calendar, or vol-regime. Classic Fed Model logic: a
LOW (or negative) ERP means equities are expensive relative to bonds on a
yield basis -> should predict WEAKER forward equity returns; a HIGH ERP
means equities are cheap relative to bonds -> should predict STRONGER
forward returns. The Fed Model itself is a contested, often-criticized
metric (works reasonably in-sample 1980s-2000s per several practitioner
studies, breaks down as a pure level predictor post-2008 per academic
critiques e.g. Asness 2003 "Fight the Fed Model") - pre-registering that
critique explicitly rather than assuming the metric works.

CAVEAT pre-registered up front: monthly frequency is the same statistical-
power limitation that hurt margin_debt_leverage_cycle (closed FAIL) and
consumer_sentiment_extremes (closed PARTIAL/noise) - both partly failed
for lack of independent monthly observations. ERP is bounded to spy_gex_
daily.csv's SPX start (2011-05), giving ~185 usable months, same order of
magnitude as those two prior monthly studies.

No-lookahead handling: multpl.com's trailing-12m earnings yield already
embeds real reporting lag (S&P aggregates reported quarterly EPS, itself
delayed ~45 days past quarter-end), but to be conservative and consistent
with this program's standing convention for monthly macro series (margin
debt, consumer sentiment), apply an ADDITIONAL 1-calendar-month publication-
lag proxy (signal date = reference month-start + 1 month) before mapping to
the next available SPX trading day. DGS10 is matched forward (no lookahead)
inside fetchEquityRiskPremium.py already.

Data:
  - outputs/markets/cache/equity_risk_premium.csv (fetchEquityRiskPremium.py,
    multpl.com earnings yield [1871+] x FRED DGS10, merged monthly).
  - outputs/markets/cache/spy_gex_daily.csv (SPX level, 2011-05+) for prices,
    forward returns, forward realized vol.
  Usable sample: 2011-05 to ~2026-09 (~185 months), bounded by the SPX series
  (same binding constraint as every other monthly study in this program).

Pre-registered hypotheses (fixed before computing any results):
  H1 ERP level quintiles: vs forward 1m (21td) and forward 3m (63td) SPX
     return excess over the eligible sub-sample's own unconditional mean.
     Thesis: LOW ERP (q1, equities expensive) -> LOWER forward return;
     HIGH ERP (q5, equities cheap) -> HIGHER forward return. (10 cells)
  H2 ERP 6-month momentum (change) quintiles: vs forward 1m and forward 3m
     return excess. Thesis: ERP WIDENING (q5, risk premium cheapening
     further / bond yields falling relative to earnings yield) -> higher
     forward return, distinct from the static level test in H1. (10 cells)
  H3 extreme z-score events: ERP z-score (60-month trailing rolling
     mean/std, no lookahead) <= -1.5 (unusually expensive vs own history)
     and >= +1.5 (unusually cheap) vs forward 3m return excess and forward
     3m realized-vol excess. (4 cells)

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >= 2.0
full sample AND same sign in both chronological halves. NW lag = 1 for
forward-1m cells (non-overlapping monthly sampling) and 2 for forward-3m
cells (up to 2-month overlap between consecutive monthly signals).
Bonferroni m = number of cells with a computable NW t-stat and n>=15;
bonf_p = min(1, raw_p * m). PASS requires bonf_p < 0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/equity_risk_premium_fed_model_study.py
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

    erp = pd.read_csv(f'{REPO}/outputs/markets/cache/equity_risk_premium.csv', parse_dates=['date'])
    erp = erp.sort_values('date').reset_index(drop=True)
    # conservative no-lookahead proxy: signal date = reference month + 1 calendar month
    # (same convention as consumer_sentiment_extremes_study.py / margin_debt_leverage_cycle_study.py)
    erp['pub_date'] = erp['date'] + pd.DateOffset(months=1)

    erp['chg6'] = erp['erp'] - erp['erp'].shift(6)
    erp['roll_mean'] = erp['erp'].rolling(ZWIN).mean()
    erp['roll_std'] = erp['erp'].rolling(ZWIN).std()
    erp['z'] = (erp['erp'] - erp['roll_mean']) / erp['roll_std']

    spx_small = spx[['date', 'fwd21', 'fwd63', 'fwd63_rv']].sort_values('date')
    # Guard against the merge_asof(direction='forward') lookahead-snap bug
    # documented in consumer_sentiment_extremes_study.py: ERP history (1871+)
    # vastly predates spy_gex_daily.csv's SPX start (2011-05-02), so filter
    # BEFORE merging, not after, or every pre-2011 month would wrongly snap
    # to the single earliest SPX anchor date.
    erp = erp[erp['pub_date'] >= spx_small['date'].min()].reset_index(drop=True)
    merged = pd.merge_asof(erp.sort_values('pub_date'), spx_small, left_on='pub_date', right_on='date',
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

    # NOTE on unconditional means: each family computes its own eligible
    # sub-sample's unconditional mean as the "excess" baseline (never a
    # longer/different-period global mean), per the margin_debt_leverage_cycle
    # lesson re-applied here from the start.

    # ---- H1: ERP level quintiles
    sub_all = df.dropna(subset=['erp']).reset_index(drop=True)
    if len(sub_all) >= 30:
        sub_all = sub_all.copy()
        uncond_fwd21_h1 = sub_all['fwd21'].mean()
        uncond_fwd63_h1 = sub_all['fwd63'].mean()
        h1_1, h1_2 = half_split(sub_all)
        sub_all['q'] = pd.qcut(sub_all['erp'], 5, labels=['q1_lowest_expensive', 'q2', 'q3', 'q4', 'q5_highest_cheap'], duplicates='drop')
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
        sub_all['q'] = pd.qcut(sub_all['chg6'], 5, labels=['q1_shrinking_most', 'q2', 'q3', 'q4', 'q5_widening_most'], duplicates='drop')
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
    expensive = df[df['z'] <= -1.5]   # ERP unusually LOW vs own history -> unusually expensive
    cheap = df[df['z'] >= 1.5]        # ERP unusually HIGH vs own history -> unusually cheap
    for ev, tag in [(expensive, 'H3_extreme_expensive'), (cheap, 'H3_extreme_cheap')]:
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
    res.to_csv(f'{OUT}/equity_risk_premium_fed_model_results.csv', index=False)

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
    lines.append('# S&P 500 "Fed Model" Equity Risk Premium (earnings yield - DGS10) vs SPX forward returns/vol')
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
                 'sign agreement). Neither the static ERP level test, the 6-month ERP-change momentum '
                 'test, nor the extreme z-score expensive/cheap events show a stable forward-return or '
                 "forward-vol signature in SPX 2011-2026 at monthly sampling. Consistent with the Fed "
                 "Model's own contested literature (Asness 2003 and others argue it breaks down as a "
                 'pure level predictor post-2008) and with this program\'s broader pattern that monthly-'
                 'frequency macro/valuation regime variables are underpowered against this repo\'s '
                 'Bonferroni-corrected discipline (margin_debt_leverage_cycle, consumer_sentiment_'
                 'extremes both showed the same thing).')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in '
                 'sign - treat as noise until an independent holdout or additional data confirms it. Not '
                 'moved to backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives AND both halves agree). '
                 'Flag for backtest_strategy stage before any further action.')
    lines.append(tail)

    with open(f'{OUT}/equity_risk_premium_fed_model_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/equity_risk_premium_fed_model_summary.md')


if __name__ == '__main__':
    main()
