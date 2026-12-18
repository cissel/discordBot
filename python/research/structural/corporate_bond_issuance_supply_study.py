#!/usr/bin/env python3
"""
Pre-registered study: US corporate bond net issuance (FRED Z.1 Financial
Accounts BOGZ1FA893063005Q) vs forward SPX returns/vol.

Thesis (queue id=corporate_bond_issuance_supply): corporate bond issuance
requires dealer/underwriter balance sheets to warehouse new-issue risk
before it is distributed, and syndicate pricing concessions during heavy-
issuance periods can spill into secondary-market credit spreads and,
per practitioner research, equity volatility. Structurally parallel to the
already-closed treasury_auction_cycle test (government-bond supply
absorption, FAIL - 0/12 cells, best |t|=1.26) but testing the CORPORATE
bond primary market instead, a different balance-sheet-absorption channel
(corporate credit desks, not Treasury primary dealers specifically).
Pre-registered skeptical prior: treasury_auction_cycle already failed
cleanly for the analogous government-bond-supply framing at DAILY
frequency with precise event dates; if corporate issuance also fails here
(at a necessarily coarser quarterly frequency, since no free daily/weekly
corporate issuance series exists), that further confirms primary-market
supply-absorption is not a short-horizon SPX timing signal in either
sovereign or corporate credit.

DATA SOURCE PIVOT (see fetchCorporateBondIssuance.py docstring for full
detail): the queue's original SIFMA xlsx source turned out to be a thin
rolling snapshot (13 months, 9 quarters, 11 years of history only) -
nowhere near this program's n=60ish quarterly floor, and Wayback Machine
only has 3 snapshots of that exact URL (all from 2026), so stitching
wasn't viable. Pivoted to FRED's own Z.1 Financial Accounts "Net issues"
series for corporate and foreign bonds (BOGZ1FA893063005Q, free, no-key,
not WAF-blocked, 1945-Q4 to present, 300+ quarters), which is NET of
maturities/calls -- arguably a cleaner measure of the same primary-market
supply-absorption mechanism the queue thesis describes (true net new
supply the market must absorb, not gross issuance).

CAVEAT pre-registered up front: quarterly frequency is the same power
limitation as margin_debt_leverage_cycle / consumer_sentiment_extremes /
equity_risk_premium_fed_model / gdpnow_growth_nowcast / senior_loan_
officer_lending_standards / buffett_indicator_valuation (all closed FAIL/
PARTIAL partly on power grounds). Usable sample bounded by spy_gex_daily.csv
SPX history start (2011-05), giving ~61 quarters.

SCALE-CONFOUND GUARD: raw net issuance is a highly volatile flow series
(ranges from roughly -$420bn to +$2.2tn per quarter in the 2010-2026
window, no clean secular trend the way Buffett-ratio LEVEL has, but still
noisy enough that a rolling z-score -- not the raw level -- is used as the
primary feature, per the standing scale-confound-guard discipline used
throughout this program's quarterly/monthly macro studies). Trailing
window = 20 quarters (5y), computed on the FULL 1951-2026 FRED history
BEFORE filtering to the SPX-bound sample (same convention as
buffett_indicator_valuation_study.py), so the z-score is already mature by
2011 and no usable quarters are lost to warmup within the final sample.

No-lookahead handling: the Z.1 release is published roughly 10 weeks (70
calendar days) after quarter-end per the Fed's own release calendar;
confirmed empirically here too (fetched 2026-12-13, latest available
quarter is 2026-Q3 i.e. quarter-end 2026-09-30, ~75 days prior). Use
signal_date = quarter_end + 75 calendar days.

Pre-registered hypotheses (fixed before computing any results):
  H1 issuance-z (20q trailing) level quintiles: vs forward 1-quarter
     (fwd63) return excess and forward 1-quarter realized-vol excess over
     the eligible sub-sample's own unconditional mean. Primary pre-
     registered thesis is the VOL channel (heavy issuance -> dealer
     absorption pressure -> elevated forward vol); return tested as a
     secondary, non-directional check. (10 cells)
  H2 QoQ change in issuance-z (surge/retreat momentum): vs fwd63 return
     excess and fwd63 realized-vol excess. No directional sign pre-
     committed. (10 cells)
  H3 extreme events: heaviest-issuance quarter (z >= +1.5) and lightest/
     most-negative-net-issuance quarter (z <= -1.5) vs forward 2-quarter
     (fwd126) return excess and forward 2-quarter realized-vol excess,
     same framing as buffett_indicator_valuation's H3. (4 cells)
Total m = 24 cells (same count as buffett_indicator_valuation/senior_loan/
m2_money for a direct apples-to-apples comparison of this program's recent
quarterly-macro tests).

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >=
2.0 full sample AND same sign in both chronological halves. NW LAG
CONVENTION: signal is quarterly, lag measured in SAMPLES per the standing
convention: lag=1 for a 1-quarter-ahead (fwd63) target, lag=2 for a
2-quarter-ahead (fwd126) target. Bonferroni m = number of cells with a
computable NW t-stat and n>=N_MIN (12, same quarterly-quintile power
floor as buffett_indicator_valuation/gdpnow_growth_nowcast); bonf_p =
min(1, raw_p * m). PASS requires bonf_p < 0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/corporate_bond_issuance_supply_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
ZWIN = 20  # quarters (5y), trailing rolling window for z-score
N_MIN = 12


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
    spx['fwd63_rv'] = spx['ret'].rolling(63).std().shift(-63) * np.sqrt(252)
    spx['fwd126'] = spx['ret'].rolling(126).sum().shift(-126)
    spx['fwd126_rv'] = spx['ret'].rolling(126).std().shift(-126) * np.sqrt(252)

    cb = pd.read_csv(f'{REPO}/outputs/markets/cache/corporate_bond_net_issuance.csv', parse_dates=['date'])
    cb = cb.sort_values('date').reset_index(drop=True)
    cb = cb.rename(columns={'date': 'quarter_start'})
    cb['next_q_start'] = cb['quarter_start'].shift(-1)
    cb.loc[cb.index[-1], 'next_q_start'] = cb['quarter_start'].iloc[-1] + pd.DateOffset(months=3)
    cb['quarter_end'] = cb['next_q_start'] - pd.Timedelta(days=1)
    cb['signal_date'] = cb['quarter_end'] + pd.Timedelta(days=75)

    # z-score + QoQ change computed on the FULL 1951-2026 history, before
    # filtering to the SPX-bound sample, so warmup is already absorbed.
    cb['roll_mean'] = cb['net_issues_mm'].rolling(ZWIN).mean()
    cb['roll_std'] = cb['net_issues_mm'].rolling(ZWIN).std()
    cb['z'] = (cb['net_issues_mm'] - cb['roll_mean']) / cb['roll_std']
    cb['chg_z_qoq'] = cb['z'].diff(1)

    spx_small = spx[['date', 'fwd63', 'fwd63_rv', 'fwd126', 'fwd126_rv']].sort_values('date')
    # Guard against the merge_asof(direction='forward') lookahead-snap bug
    # documented repeatedly in this program: filter BEFORE merging, not after.
    cb = cb[cb['signal_date'] >= spx_small['date'].min()].reset_index(drop=True)
    merged = pd.merge_asof(cb.sort_values('signal_date'), spx_small, left_on='signal_date', right_on='date',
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

    # ---- H1: issuance-z level quintiles (primary thesis: vol channel)
    sub = df.dropna(subset=['z']).reset_index(drop=True)
    uncond_fwd63_h1 = sub['fwd63'].mean()
    uncond_fwd63rv_h1 = sub['fwd63_rv'].mean()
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
        r = test_cell(f'H1_issz_q{int(q)}_fwd63ret', 'H1_level', 1,
                      s['fwd63'] - uncond_fwd63_h1, s1['fwd63'] - uncond_fwd63_h1 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63'] - uncond_fwd63_h1 if len(s2) else pd.Series(dtype=float))
        if r:
            rows.append(r)
        r = test_cell(f'H1_issz_q{int(q)}_fwd63rv', 'H1_level', 1,
                      s['fwd63_rv'] - uncond_fwd63rv_h1, s1['fwd63_rv'] - uncond_fwd63rv_h1 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63_rv'] - uncond_fwd63rv_h1 if len(s2) else pd.Series(dtype=float))
        if r:
            rows.append(r)

    # ---- H2: QoQ change in issuance-z quintiles (momentum)
    sub2 = df.dropna(subset=['chg_z_qoq']).reset_index(drop=True)
    uncond_fwd63_h2 = sub2['fwd63'].mean()
    uncond_fwd63rv_h2 = sub2['fwd63_rv'].mean()
    try:
        sub2['chg_q'] = pd.qcut(sub2['chg_z_qoq'], 5, labels=False, duplicates='drop') + 1
    except Exception:
        sub2['chg_q'] = pd.qcut(sub2['chg_z_qoq'].rank(method='first'), 5, labels=False) + 1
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
        r = test_cell(f'H2_qoqchg_q{int(q)}_fwd63rv', 'H2_momentum', 1,
                      s['fwd63_rv'] - uncond_fwd63rv_h2, s1['fwd63_rv'] - uncond_fwd63rv_h2 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63_rv'] - uncond_fwd63rv_h2 if len(s2) else pd.Series(dtype=float))
        if r:
            rows.append(r)

    # ---- H3: extreme issuance-z events
    z_valid = df.dropna(subset=['z']).reset_index(drop=True)
    uncond_fwd126_h3 = z_valid['fwd126'].mean() if len(z_valid) else np.nan
    uncond_fwd126rv_h3 = z_valid['fwd126_rv'].mean() if len(z_valid) else np.nan
    h3a, h3b = half_split(z_valid) if len(z_valid) >= 20 else (pd.DataFrame(), pd.DataFrame())
    heavy = df[df['z'] >= 1.5]    # unusually HEAVY net issuance vs own 20q trailing history
    light = df[df['z'] <= -1.5]   # unusually LIGHT / negative net issuance vs own 20q trailing history
    for ev, tag in [(heavy, 'H3_extreme_heavy_issuance'), (light, 'H3_extreme_light_issuance')]:
        dates_ev = set(ev['signal_date'])
        e1 = h3a[h3a['signal_date'].isin(dates_ev)] if len(h3a) else pd.DataFrame()
        e2 = h3b[h3b['signal_date'].isin(dates_ev)] if len(h3b) else pd.DataFrame()
        r = test_cell(f'{tag}_fwd126_ret', 'H3_extreme', 2,
                      ev['fwd126'] - uncond_fwd126_h3, e1['fwd126'] - uncond_fwd126_h3 if len(e1) else pd.Series(dtype=float),
                      e2['fwd126'] - uncond_fwd126_h3 if len(e2) else pd.Series(dtype=float))
        if r:
            rows.append(r)
        r = test_cell(f'{tag}_fwd126_rv', 'H3_extreme', 2,
                      ev['fwd126_rv'] - uncond_fwd126rv_h3, e1['fwd126_rv'] - uncond_fwd126rv_h3 if len(e1) else pd.Series(dtype=float),
                      e2['fwd126_rv'] - uncond_fwd126rv_h3 if len(e2) else pd.Series(dtype=float))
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
    res.to_csv(f'{OUT}/corporate_bond_issuance_supply_results.csv', index=False)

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
    lines.append('# US corporate bond net issuance (dealer/underwriter supply-absorption channel) vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} quarterly observations, signal dates (quarter_end + 75-day Z.1 publication-lag proxy) '
                  f'{df["signal_date"].min().date()} to {df["signal_date"].max().date()}. Limited to 2011-05+ by '
                  'spy_gex_daily.csv SPX price history start, same binding constraint as every other '
                  'monthly/quarterly macro study in this program. Data source pivoted from the queue\'s original '
                  'SIFMA xlsx (too thin, see fetchCorporateBondIssuance.py docstring) to FRED Z.1 '
                  'BOGZ1FA893063005Q net issues. See script docstring for pre-registered H1-H3.')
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
                 'other quarterly macro-supply test in this program. Confirms the pre-registered skeptical '
                 'prior that primary-market supply-absorption pressure does not show up as a short-horizon '
                 'SPX timing signal in corporate credit either, matching treasury_auction_cycle\'s clean FAIL '
                 'for the analogous government-bond framing. Closed.')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - '
                 'treat as noise given the quarterly power ceiling. Not moved to backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives AND both halves agree) DESPITE the '
                 f'n={len(df)} quarterly power ceiling - unusually strong signal to clear that bar this thin. '
                 'Flag for backtest_strategy stage before any further action, and note the small sample '
                 'prominently when flagging James.')
    lines.append(tail)

    with open(f'{OUT}/corporate_bond_issuance_supply_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/corporate_bond_issuance_supply_summary.md')


if __name__ == '__main__':
    main()
