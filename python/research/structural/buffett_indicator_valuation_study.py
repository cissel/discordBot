#!/usr/bin/env python3
"""
Pre-registered study: "Buffett Indicator" (total US corporate equity
market value / nominal GDP) vs forward SPX returns/vol.

Thesis (queue id=buffett_indicator_valuation): Buffett Indicator =
FRED NCBEILQ027S (Nonfinancial Corporate Business; Corporate Equities;
Liability, Level - the Z.1 Financial Accounts market-value-of-equity
series FRED still maintains after discontinuing Wilshire 5000 in 2024)
divided by FRED GDP (nominal GDP, SAAR), x100. This is the program's
SECOND valuation-based candidate (after equity_risk_premium_fed_model,
closed FAIL) but a structurally different construction: a pure
price-to-economic-output ratio with NO interest-rate term at all, so
it is not simply a re-derivation of the Fed Model. Pre-register the
same skeptical prior that motivated testing it anyway: if the Fed
Model's FAIL was partly driven by its rates term, a pure price/GDP
ratio could behave differently - or could equally fail for the
program's recurring "valuation levels don't time short-horizon returns"
reason. Famous metric (Buffett's own 2001 Fortune essay framing it as
"probably the best single measure of where valuations stand").

CAVEAT pre-registered up front: quarterly frequency is the same
statistical-power limitation that hurt margin_debt_leverage_cycle,
consumer_sentiment_extremes, equity_risk_premium_fed_model, and
gdpnow_growth_nowcast (all closed FAIL/PARTIAL partly on power grounds).
Buffett Indicator data itself goes back to 1947 (304 quarters), but the
usable sample is bounded by spy_gex_daily.csv's SPX start (2011-05),
giving ~61 quarters - close to gdpnow_growth_nowcast's n=60, the
thinnest regular-frequency sample in the program.

SCALE-CONFOUND GUARD (pre-registered in the queue thesis itself): the
raw Buffett ratio has a strong multi-decade secular uptrend (roughly
50% in the 1950s-1970s to 250%+ by 2025-2026, driven partly by real
structural shifts - more public-company profit share of GDP, falling
real rates supporting higher multiples, more overseas revenue embedded
in US-listed equities - not purely "stocks getting more expensive"
apples-to-apples every decade). Raw level quintiles would therefore be
heavily time-trend-dominated (recent quarters mechanically fall in the
top quintile). Per the standing scale-confound-guard discipline used in
m2_money_supply_growth_regime/tic_foreign_equity_flows/money_market_
fund_cash_sidelines, this script uses a TRAILING z-score (40-quarter /
10-year rolling mean+std, no lookahead) as the primary level feature,
not the raw ratio.

No-lookahead handling: Z.1 Financial Accounts (which NCBEILQ027S is
sourced from) is released roughly 9-11 weeks after quarter-end per the
Fed's own release calendar (e.g. Q1 data released in early-to-mid
June); nominal GDP's advance estimate is faster (~1 month) but the Z.1
release is the binding constraint since both series must be available
to compute the ratio. Use a conservative signal_date = quarter_end +
90 calendar days, consistent with this repo's other fixed-day-offset
publication-lag proxies (gdpnow +30d, margin_debt +18d of following
month, FINRA Reg SHO T+1).

Pre-registered hypotheses (fixed before computing any results):
  H1 Buffett-ratio trailing z-score (40q/10y rolling) level quintiles:
     vs forward 1-quarter (fwd63) and forward 2-quarter (fwd126) SPX
     return excess over the eligible sub-sample's own unconditional
     mean. Thesis: HIGH z (q5, unusually expensive vs own trailing
     history) -> LOWER forward return; LOW z (q1, unusually cheap) ->
     HIGHER forward return. (10 cells)
  H2 Buffett-ratio QoQ change (level_t - level_t-1) quintiles: vs
     fwd63 and fwd126 return excess. Thesis distinct from H1's static
     level test - ratio RISING fastest (q5) could either mean
     "momentum/re-rating continues" or "getting more overextended",
     no directional sign pre-committed beyond testing for any stable
     effect. (10 cells)
  H3 extreme z-score events: z >= +1.5 (unusually overvalued vs own
     40q trailing history) and z <= -1.5 (unusually undervalued) vs
     forward 2-quarter (fwd126) return excess and forward 2-quarter
     realized-vol excess. (4 cells)
Total m = 24 cells (same count as equity_risk_premium_fed_model for a
direct apples-to-apples comparison of the two valuation-based tests).

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >=
2.0 full sample AND same sign in both chronological halves. NW LAG
CONVENTION: signal is quarterly (not daily), so lag is measured in
SAMPLES per sp500_aggregate_buyback_dollars_study.py's corrected
convention: lag=1 for a 1-quarter-ahead (fwd63) target (~0 quarters of
forward-window overlap between adjacent quarterly signals), lag=2 for
a 2-quarter-ahead (fwd126) target (~1 quarter of overlap). Bonferroni
m = number of cells with a computable NW t-stat and n>=12 (lower than
the usual n=15/30 given the quarterly power ceiling - n=60/5 quintiles
leaves ~12/cell, same n_min convention as gdpnow_growth_nowcast);
bonf_p = min(1, raw_p * m). PASS requires bonf_p <
0.10 AND both-halves sign agreement. PARTIAL = clears |t|>=2.0 but
fails Bonferroni or one half disagrees. FAIL otherwise.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/buffett_indicator_valuation_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
ZWIN = 40  # quarters (10 years), trailing rolling window for z-score
N_MIN = 12  # lower than the usual n=15/30 (same quarterly-quintile power limit as gdpnow_growth_nowcast: n=60 / 5 quintiles ~= 12/cell)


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
    spx['fwd126_rv'] = spx['ret'].rolling(126).std().shift(-126) * np.sqrt(252)

    bi = pd.read_csv(f'{REPO}/outputs/markets/cache/buffett_indicator.csv', parse_dates=['date'])
    bi = bi.sort_values('date').reset_index(drop=True)
    bi = bi.rename(columns={'date': 'quarter_start'})
    # quarter_end = next quarter's start minus 1 day; for the last row, approximate
    # with +3 months (irrelevant, it gets dropped by the forward-return dropna
    # since it is the most-recent/in-progress quarter with no fwd target yet).
    bi['next_q_start'] = bi['quarter_start'].shift(-1)
    bi.loc[bi.index[-1], 'next_q_start'] = bi['quarter_start'].iloc[-1] + pd.DateOffset(months=3)
    bi['quarter_end'] = bi['next_q_start'] - pd.Timedelta(days=1)
    bi['signal_date'] = bi['quarter_end'] + pd.Timedelta(days=90)

    bi['chg_qoq'] = bi['buffett_ratio'].diff(1)
    bi['roll_mean'] = bi['buffett_ratio'].rolling(ZWIN).mean()
    bi['roll_std'] = bi['buffett_ratio'].rolling(ZWIN).std()
    bi['z'] = (bi['buffett_ratio'] - bi['roll_mean']) / bi['roll_std']

    spx_small = spx[['date', 'fwd63', 'fwd126', 'fwd126_rv']].sort_values('date')
    # Guard against the merge_asof(direction='forward') lookahead-snap bug
    # documented repeatedly in this program (consumer_sentiment_extremes,
    # equity_risk_premium_fed_model, senior_loan_officer_lending_standards):
    # buffett_indicator.csv history (1947+) vastly predates spy_gex_daily.csv's
    # SPX start (2011-05-02), so filter BEFORE merging, not after.
    bi = bi[bi['signal_date'] >= spx_small['date'].min()].reset_index(drop=True)
    merged = pd.merge_asof(bi.sort_values('signal_date'), spx_small, left_on='signal_date', right_on='date',
                            direction='forward')
    merged = merged.rename(columns={'date': 'signal_trading_date'})
    return merged


def half_split(df):
    idx_mid = len(df) // 2
    return df.iloc[:idx_mid].copy(), df.iloc[idx_mid:].copy()


def test_cell(name, family, lags, series_full, series_h1, series_h2, n_min=N_MIN):
    if len(series_full.dropna()) < n_min:
        return None
    t_full = nw_t(series_full, lags)
    t1 = nw_t(series_h1, lags) if len(series_h1.dropna()) >= 4 else np.nan
    t2 = nw_t(series_h2, lags) if len(series_h2.dropna()) >= 4 else np.nan
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())) if len(series_h1.dropna()) and len(series_h2.dropna()) else False
    return dict(hyp=name, family=family, n=int(series_full.dropna().shape[0]),
                mean=float(series_full.mean()) if len(series_full) else np.nan,
                nw_t=t_full,
                mean_H1=float(series_h1.mean()) if len(series_h1.dropna()) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2.dropna()) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def main():
    df = load()
    df = df.dropna(subset=['signal_trading_date', 'fwd126']).reset_index(drop=True)
    print(f'n={len(df)} quarters, reference dates {df["quarter_start"].min().date()} -> '
          f'{df["quarter_end"].max().date()}, signal dates {df["signal_date"].min().date()} -> {df["signal_date"].max().date()}')

    rows = []

    # ---- H1: Buffett-ratio trailing z-score level quintiles
    sub = df.dropna(subset=['z']).reset_index(drop=True)
    uncond_fwd63_h1 = sub['fwd63'].mean()
    uncond_fwd126_h1 = sub['fwd126'].mean()
    try:
        sub['level_q'] = pd.qcut(sub['z'], 5, labels=False, duplicates='drop') + 1
    except Exception:
        sub['level_q'] = pd.qcut(sub['z'].rank(method='first'), 5, labels=False) + 1
    h1a, h1b = half_split(sub)
    for q in sorted(sub['level_q'].dropna().unique()):
        mask_fn = lambda d, q=q: d['level_q'] == q
        s = sub[mask_fn(sub)]
        s1 = h1a[mask_fn(h1a)] if 'level_q' in h1a.columns else pd.Series(dtype=float)
        s2 = h1b[mask_fn(h1b)] if 'level_q' in h1b.columns else pd.Series(dtype=float)
        r = test_cell(f'H1_zlevel_q{int(q)}_fwd63ret', 'H1_level', 1,
                      s['fwd63'] - uncond_fwd63_h1, s1['fwd63'] - uncond_fwd63_h1 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63'] - uncond_fwd63_h1 if len(s2) else pd.Series(dtype=float))
        if r:
            rows.append(r)
        r = test_cell(f'H1_zlevel_q{int(q)}_fwd126ret', 'H1_level', 2,
                      s['fwd126'] - uncond_fwd126_h1, s1['fwd126'] - uncond_fwd126_h1 if len(s1) else pd.Series(dtype=float),
                      s2['fwd126'] - uncond_fwd126_h1 if len(s2) else pd.Series(dtype=float))
        if r:
            rows.append(r)

    # ---- H2: QoQ change quintiles
    sub2 = df.dropna(subset=['chg_qoq']).reset_index(drop=True)
    uncond_fwd63_h2 = sub2['fwd63'].mean()
    uncond_fwd126_h2 = sub2['fwd126'].mean()
    try:
        sub2['chg_q'] = pd.qcut(sub2['chg_qoq'], 5, labels=False, duplicates='drop') + 1
    except Exception:
        sub2['chg_q'] = pd.qcut(sub2['chg_qoq'].rank(method='first'), 5, labels=False) + 1
    h2a, h2b = half_split(sub2)
    for q in sorted(sub2['chg_q'].dropna().unique()):
        mask_fn = lambda d, q=q: d['chg_q'] == q
        s = sub2[mask_fn(sub2)]
        s1 = h2a[mask_fn(h2a)] if 'chg_q' in h2a.columns else pd.Series(dtype=float)
        s2 = h2b[mask_fn(h2b)] if 'chg_q' in h2b.columns else pd.Series(dtype=float)
        r = test_cell(f'H2_qoqchg_q{int(q)}_fwd63ret', 'H2_momentum', 1,
                      s['fwd63'] - uncond_fwd63_h2, s1['fwd63'] - uncond_fwd63_h2 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63'] - uncond_fwd63_h2 if len(s2) else pd.Series(dtype=float))
        if r:
            rows.append(r)
        r = test_cell(f'H2_qoqchg_q{int(q)}_fwd126ret', 'H2_momentum', 2,
                      s['fwd126'] - uncond_fwd126_h2, s1['fwd126'] - uncond_fwd126_h2 if len(s1) else pd.Series(dtype=float),
                      s2['fwd126'] - uncond_fwd126_h2 if len(s2) else pd.Series(dtype=float))
        if r:
            rows.append(r)

    # ---- H3: extreme z-score events
    z_valid = df.dropna(subset=['z']).reset_index(drop=True)
    uncond_fwd126_h3 = z_valid['fwd126'].mean() if len(z_valid) else np.nan
    uncond_fwd126_rv_h3 = z_valid['fwd126_rv'].mean() if len(z_valid) else np.nan
    h3a, h3b = half_split(z_valid) if len(z_valid) >= 20 else (pd.DataFrame(), pd.DataFrame())
    overvalued = df[df['z'] >= 1.5]    # unusually EXPENSIVE vs own 40q trailing history
    undervalued = df[df['z'] <= -1.5]  # unusually CHEAP vs own 40q trailing history
    for ev, tag in [(overvalued, 'H3_extreme_overvalued'), (undervalued, 'H3_extreme_undervalued')]:
        dates_ev = set(ev['signal_date'])
        e1 = h3a[h3a['signal_date'].isin(dates_ev)] if len(h3a) else pd.DataFrame()
        e2 = h3b[h3b['signal_date'].isin(dates_ev)] if len(h3b) else pd.DataFrame()
        r = test_cell(f'{tag}_fwd126_ret', 'H3_extreme', 2,
                      ev['fwd126'] - uncond_fwd126_h3, e1['fwd126'] - uncond_fwd126_h3 if len(e1) else pd.Series(dtype=float),
                      e2['fwd126'] - uncond_fwd126_h3 if len(e2) else pd.Series(dtype=float))
        if r:
            rows.append(r)
        r = test_cell(f'{tag}_fwd126_rv', 'H3_extreme', 2,
                      ev['fwd126_rv'] - uncond_fwd126_rv_h3, e1['fwd126_rv'] - uncond_fwd126_rv_h3 if len(e1) else pd.Series(dtype=float),
                      e2['fwd126_rv'] - uncond_fwd126_rv_h3 if len(e2) else pd.Series(dtype=float))
        if r:
            rows.append(r)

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
    res.to_csv(f'{OUT}/buffett_indicator_valuation_results.csv', index=False)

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
    lines.append('# Buffett Indicator (total US corporate equity market value / nominal GDP) vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} quarterly observations, signal dates (quarter_end + 90-day publication-lag proxy) '
                  f'{df["signal_date"].min().date()} to {df["signal_date"].max().date()}. Limited to 2011-05+ by '
                  'spy_gex_daily.csv SPX price history start, same binding constraint as every other '
                  'monthly/quarterly macro study in this program. **Pre-registered power caveat: quarterly '
                  f'frequency gives only n={len(df)}, near gdpnow_growth_nowcast\'s n=60 (the thinnest regular-'
                  'frequency sample in the program before this one).** Buffett ratio z-scored vs its own 40-'
                  'quarter (10y) trailing mean/std to guard against the secular-uptrend scale confound (queue '
                  'thesis\'s own pre-registered discipline). See script docstring for pre-registered H1-H3.')
    lines.append('')
    lines.append(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                  f'({m} had a computable NW t-stat, Bonferroni m={m}).')
    lines.append('')
    lines.append(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                  f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                  f'verdict={best["verdict"]}.')
    lines.append('')
    lines.append(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_markdown(index=False))
    lines.append('')
    lines.append('')
    tail = f'OVERALL VERDICT: {overall}. '
    if overall == 'FAIL':
        tail += ('No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves sign '
                 f'agreement). Given the n={len(df)} quarterly ceiling, treat this as "not demonstrated with '
                 'available data" rather than strong evidence against the mechanism, consistent with every '
                 'other quarterly/monthly macro-valuation test in this program (margin_debt_leverage_cycle, '
                 'consumer_sentiment_extremes, equity_risk_premium_fed_model, gdpnow_growth_nowcast, senior_'
                 'loan_officer_lending_standards). A pure price/GDP ratio shows no more usable near-term SPX '
                 'signal than the rates-relative Fed Model ERP construction already closed - confirms the '
                 'program\'s broader pattern that valuation LEVEL does not time short-horizon (1-2 quarter) '
                 'SPX returns regardless of how the valuation ratio is constructed. Closed.')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - '
                 'treat as noise given the severe quarterly power ceiling. Not moved to backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives AND both halves agree) DESPITE the '
                 f'n={len(df)} quarterly power ceiling - unusually strong signal to clear that bar this thin. '
                 'Flag for backtest_strategy stage before any further action, and note the small sample '
                 'prominently when flagging James.')
    lines.append(tail)

    with open(f'{OUT}/buffett_indicator_valuation_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/buffett_indicator_valuation_summary.md')


if __name__ == '__main__':
    main()
