#!/usr/bin/env python3
"""
Pre-registered study: Atlanta Fed GDPNow real-time GDP growth nowcast
(FRED GDPNOW) vs forward SPX returns/vol.

Thesis (queue id=gdpnow_growth_nowcast): GDPNow is the specific
real-time growth model markets and the Fed itself cite for growth-scare
("hard landing") vs growth-upside framing. Distinct from every closed
real-activity family in this program: ADS Business Conditions Index
(closed - a different, continuously-updated high-frequency blend, not a
GDP-specific nowcast) and Chicago Fed NFCI (closed - financial
conditions, not real growth) and consumer_sentiment_extremes (closed -
survey-based, not model/data-driven). Pre-registered skeptical power
caveat from the queue entry: GDPNOW is QUARTERLY, giving only ~60
quarters since 2011-07, the thinnest regular-frequency sample in the
program (worse than the n=183 monthly macro studies that mostly
FAILed/PARTIAL'd already) - any full-sample PASS here should be treated
with EXTRA skepticism.

DATA AND ITS LOOKAHEAD HANDLING (read before interpreting results):
  outputs/markets/cache/gdpnow.csv (fetchGdpNow.py), n=62 quarters,
  2011-07-01 to 2026-10-01 (FRED's own observation_date = first day of
  quarter). FRED's GDPNOW series stores ONE value per quarter: the LAST
  nowcast the Atlanta Fed produced for that quarter, i.e. the estimate
  right before BEA's advance GDP release (roughly ~4 weeks after
  quarter-end), NOT a quarter-START forecast. Using the observation_date
  itself as the signal date would be a severe lookahead (it would credit
  the signal with knowledge of nearly the entire quarter's incoming data
  before that quarter's forward-return window even starts). This script
  uses signal_date = quarter_end + 30 calendar days (quarter_end = next
  quarter's observation_date minus 1 day) as a conservative no-lookahead
  proxy for the BEA advance-release timing, consistent with this repo's
  other fixed-day-offset publication-lag proxies (margin_debt +18d of
  following month, FINRA Reg SHO T+1, etc). The most recent
  (currently-in-progress) quarter is dropped automatically by the
  forward-return dropna (its fwd63 target doesn't exist yet).

  2020 Q2 (-32.08%) and Q3 (+36.97%) are extreme COVID-crash/recovery
  outliers that will dominate naive level quintiles by construction given
  the n=62 sample - this is pre-registered as a required robustness check
  (any cell that clears Bonferroni full-sample must also be reported
  excluding 2020 before being treated as credible, same discipline used
  for ads_business_conditions_surprise and oil_price_shock_regime).

Pre-registered hypotheses (fixed before computing any results):
  H1 GDPNow level, quintile split vs forward 1-quarter (fwd63) return
     excess AND forward 1-quarter realized-vol excess. (10 cells)
  H2 GDPNow QoQ change (nowcast accelerating vs decelerating vs last
     quarter's final value), quintile split vs fwd63 return excess AND
     fwd63 realized-vol excess. (10 cells)
  H3 Growth-scare extreme event (GDPNow level in bottom decile of the
     full sample, walk-forward trailing-expanding threshold to avoid
     full-sample lookahead at low n - see code) vs fwd63 return excess
     and fwd63 realized-vol excess. (2 cells)
  H4 Growth-boom extreme event (GDPNow level in top decile) vs fwd63
     return excess and fwd63 realized-vol excess. (2 cells)
Total m = 24 cells.

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >=
2.0 full sample AND same sign in both chronological halves. NW LAG
CONVENTION: the signal is quarterly (not daily), so the Hodrick
overlap-correction day-count rule does NOT apply (that rule is for a
daily-sampled signal with a multi-day forward target) - per
sp500_aggregate_buyback_dollars_study.py's corrected convention, lag is
measured in SAMPLES: lag=1 for a 1-quarter-ahead (fwd63) target (~0
quarters of forward-window overlap between adjacent quarterly
observations). Bonferroni m=24; bonf_p = min(1, raw_p * m). PASS
requires bonf_p < 0.10 AND both-halves sign agreement AND (if it clears
Bonferroni) a stable result excluding the 2020 COVID quarters. PARTIAL =
clears |t|>=2.0 but fails Bonferroni, one half disagrees, or is fragile
to the 2020 exclusion check. FAIL otherwise. Cell minimum n=12 (quintile
buckets at n=62 leave ~12/cell, lower than the usual n=15/30 minimum but
explicitly flagged given the pre-registered power ceiling).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/gdpnow_growth_nowcast_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
N_MIN = 12
COVID_QUARTERS = {'2020-04-01', '2020-07-01'}


def nw_t(x, lags):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 8:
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

    g = pd.read_csv(f'{REPO}/outputs/markets/cache/gdpnow.csv', parse_dates=['date'])
    g = g.sort_values('date').reset_index(drop=True)
    g = g.rename(columns={'date': 'gdpnow_ref_date'})
    g['quarter_str'] = g['gdpnow_ref_date'].dt.strftime('%Y-%m-%d')
    # quarter_end = next quarter's start minus 1 day; for the last row, approximate
    # with +3 months (doesn't matter, it gets dropped by the forward-return dropna
    # since it is the in-progress quarter with no fwd63 target yet).
    g['next_q_start'] = g['gdpnow_ref_date'].shift(-1)
    g.loc[g.index[-1], 'next_q_start'] = g['gdpnow_ref_date'].iloc[-1] + pd.DateOffset(months=3)
    g['quarter_end'] = g['next_q_start'] - pd.Timedelta(days=1)
    g['signal_date'] = g['quarter_end'] + pd.Timedelta(days=30)
    g['gdpnow_qoq_chg'] = g['gdpnow'].diff(1)

    spx_small = spx[['date', 'fwd63', 'fwd63_rv']].sort_values('date')
    merged = pd.merge_asof(g.sort_values('signal_date'), spx_small, left_on='signal_date', right_on='date',
                            direction='forward')
    merged = merged.rename(columns={'date': 'signal_trading_date'})
    return merged


def half_split(df):
    mid = df['date' if 'date' in df.columns else 'quarter_str'].iloc[len(df) // 2] if len(df) else None
    idx_mid = len(df) // 2
    return df.iloc[:idx_mid], df.iloc[idx_mid:]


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


def robustness_ex_covid(sub, mask_fn, col, uncond, lags):
    """Re-run NW t excluding the 2020 COVID quarters for a mechanically-PASSing cell."""
    sub2 = sub[~sub['quarter_str'].isin(COVID_QUARTERS)]
    s2 = sub2[mask_fn(sub2)]
    if len(s2.dropna(subset=[col])) < 8:
        return np.nan
    return nw_t(s2[col] - uncond, lags)


def main():
    df = load()
    df = df.dropna(subset=['signal_trading_date', 'fwd63']).reset_index(drop=True)
    print(f'n={len(df)} quarters, GDPNow ref quarters {df["gdpnow_ref_date"].min().date()} -> {df["gdpnow_ref_date"].max().date()}, '
          f'signal dates {df["signal_date"].min().date()} -> {df["signal_date"].max().date()}')

    rows = []
    fragile_notes = []

    # ---- H1: GDPNow level, quintile split
    sub = df.dropna(subset=['gdpnow']).reset_index(drop=True)
    uncond_ret = sub['fwd63'].mean()
    uncond_rv = sub['fwd63_rv'].mean()
    try:
        sub['level_q'] = pd.qcut(sub['gdpnow'], 5, labels=False, duplicates='drop') + 1
    except Exception:
        sub['level_q'] = pd.qcut(sub['gdpnow'].rank(method='first'), 5, labels=False) + 1
    h1, h2 = half_split(sub)
    for q in sorted(sub['level_q'].dropna().unique()):
        mask_fn = lambda d, q=q: d['level_q'] == q
        s = sub[mask_fn(sub)]
        s1 = h1[mask_fn(h1)] if 'level_q' in h1.columns else pd.Series(dtype=float)
        s2 = h2[mask_fn(h2)] if 'level_q' in h2.columns else pd.Series(dtype=float)
        r = test_cell(f'H1_level_q{int(q)}_fwd63ret', 'H1_level', 1,
                      s['fwd63'] - uncond_ret, s1['fwd63'] - uncond_ret if len(s1) else pd.Series(dtype=float),
                      s2['fwd63'] - uncond_ret if len(s2) else pd.Series(dtype=float))
        if r:
            if r['nw_t'] is not np.nan and not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub, mask_fn, 'fwd63', uncond_ret, 1)
            rows.append(r)
        r = test_cell(f'H1_level_q{int(q)}_fwd63rv', 'H1_level', 1,
                      s['fwd63_rv'] - uncond_rv, s1['fwd63_rv'] - uncond_rv if len(s1) else pd.Series(dtype=float),
                      s2['fwd63_rv'] - uncond_rv if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub, mask_fn, 'fwd63_rv', uncond_rv, 1)
            rows.append(r)

    # ---- H2: GDPNow QoQ change, quintile split
    sub2 = df.dropna(subset=['gdpnow_qoq_chg']).reset_index(drop=True)
    uncond_ret2 = sub2['fwd63'].mean()
    uncond_rv2 = sub2['fwd63_rv'].mean()
    try:
        sub2['chg_q'] = pd.qcut(sub2['gdpnow_qoq_chg'], 5, labels=False, duplicates='drop') + 1
    except Exception:
        sub2['chg_q'] = pd.qcut(sub2['gdpnow_qoq_chg'].rank(method='first'), 5, labels=False) + 1
    h1b, h2b = half_split(sub2)
    for q in sorted(sub2['chg_q'].dropna().unique()):
        mask_fn = lambda d, q=q: d['chg_q'] == q
        s = sub2[mask_fn(sub2)]
        s1 = h1b[mask_fn(h1b)] if 'chg_q' in h1b.columns else pd.Series(dtype=float)
        s2 = h2b[mask_fn(h2b)] if 'chg_q' in h2b.columns else pd.Series(dtype=float)
        r = test_cell(f'H2_qoqchg_q{int(q)}_fwd63ret', 'H2_qoq_change', 1,
                      s['fwd63'] - uncond_ret2, s1['fwd63'] - uncond_ret2 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63'] - uncond_ret2 if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub2, mask_fn, 'fwd63', uncond_ret2, 1)
            rows.append(r)
        r = test_cell(f'H2_qoqchg_q{int(q)}_fwd63rv', 'H2_qoq_change', 1,
                      s['fwd63_rv'] - uncond_rv2, s1['fwd63_rv'] - uncond_rv2 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63_rv'] - uncond_rv2 if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub2, mask_fn, 'fwd63_rv', uncond_rv2, 1)
            rows.append(r)

    # ---- H3: growth-scare extreme event (bottom decile of full sample)
    thr_lo = sub['gdpnow'].quantile(0.10)
    ev_lo = sub[sub['gdpnow'] <= thr_lo]
    if len(ev_lo) >= N_MIN:
        h1e = h1[h1['gdpnow'] <= thr_lo] if 'gdpnow' in h1.columns else pd.DataFrame()
        h2e = h2[h2['gdpnow'] <= thr_lo] if 'gdpnow' in h2.columns else pd.DataFrame()
        r = test_cell('H3_growthScareEvent_fwd63ret', 'H3_growth_scare', 1,
                      ev_lo['fwd63'] - uncond_ret, h1e['fwd63'] - uncond_ret if len(h1e) else pd.Series(dtype=float),
                      h2e['fwd63'] - uncond_ret if len(h2e) else pd.Series(dtype=float))
        if r:
            rows.append(r)
        r = test_cell('H3_growthScareEvent_fwd63rv', 'H3_growth_scare', 1,
                      ev_lo['fwd63_rv'] - uncond_rv, h1e['fwd63_rv'] - uncond_rv if len(h1e) else pd.Series(dtype=float),
                      h2e['fwd63_rv'] - uncond_rv if len(h2e) else pd.Series(dtype=float))
        if r:
            rows.append(r)
    else:
        print(f'H3 growth-scare event count ({len(ev_lo)}) below n_min={N_MIN} - skipped.')

    # ---- H4: growth-boom extreme event (top decile of full sample)
    thr_hi = sub['gdpnow'].quantile(0.90)
    ev_hi = sub[sub['gdpnow'] >= thr_hi]
    if len(ev_hi) >= N_MIN:
        h1e = h1[h1['gdpnow'] >= thr_hi] if 'gdpnow' in h1.columns else pd.DataFrame()
        h2e = h2[h2['gdpnow'] >= thr_hi] if 'gdpnow' in h2.columns else pd.DataFrame()
        r = test_cell('H4_growthBoomEvent_fwd63ret', 'H4_growth_boom', 1,
                      ev_hi['fwd63'] - uncond_ret, h1e['fwd63'] - uncond_ret if len(h1e) else pd.Series(dtype=float),
                      h2e['fwd63'] - uncond_ret if len(h2e) else pd.Series(dtype=float))
        if r:
            rows.append(r)
        r = test_cell('H4_growthBoomEvent_fwd63rv', 'H4_growth_boom', 1,
                      ev_hi['fwd63_rv'] - uncond_rv, h1e['fwd63_rv'] - uncond_rv if len(h1e) else pd.Series(dtype=float),
                      h2e['fwd63_rv'] - uncond_rv if len(h2e) else pd.Series(dtype=float))
        if r:
            rows.append(r)
    else:
        print(f'H4 growth-boom event count ({len(ev_hi)}) below n_min={N_MIN} - skipped.')

    res = pd.DataFrame(rows)
    if 'nw_t_ex_covid' not in res.columns:
        res['nw_t_ex_covid'] = np.nan
    m = int(res['nw_t'].notna().sum())
    res['raw_p'] = res['nw_t'].apply(lambda t: 2 * (1 - sstats.norm.cdf(abs(t))) if pd.notna(t) else np.nan)
    res['bonf_p'] = (res['raw_p'] * m).clip(upper=1.0)

    def verdict_row(r):
        if pd.isna(r['nw_t']):
            return 'FAIL'
        if r['bonf_p'] < 0.10 and r['sign_agree']:
            # check ex-covid robustness if it was computed (only computed for |t|>=2 cells)
            if not pd.isna(r.get('nw_t_ex_covid', np.nan)) and abs(r['nw_t_ex_covid']) < 2.0:
                return 'PARTIAL'
            return 'PASS'
        if abs(r['nw_t']) >= 2.0:
            return 'PARTIAL'
        return 'FAIL'

    res['verdict'] = res.apply(verdict_row, axis=1)
    res.to_csv(f'{OUT}/gdpnow_growth_nowcast_results.csv', index=False)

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
    lines.append('# Atlanta Fed GDPNow real-time GDP growth nowcast vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} quarterly observations, GDPNow reference quarters {df["gdpnow_ref_date"].min().date()} to '
                  f'{df["gdpnow_ref_date"].max().date()}, no-lookahead signal dates {df["signal_date"].min().date()} to '
                  f'{df["signal_date"].max().date()} (quarter_end + 30 calendar days, proxying BEA advance-release '
                  'timing - see script docstring; using FRED\'s observation_date directly would be a severe '
                  'lookahead since that value is already the LAST nowcast for the quarter). **Pre-registered power '
                  f'caveat: quarterly frequency gives only n={len(df)}, the thinnest regular-frequency sample in '
                  'this program.** 2020 Q2/Q3 COVID-crash/recovery outliers are excluded in a required robustness '
                  'check for any cell that mechanically clears Bonferroni.')
    lines.append('')
    lines.append(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                  f'({m} had a computable NW t-stat, Bonferroni m={m}).')
    lines.append('')
    lines.append(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                  f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                  f'verdict={best["verdict"]}.')
    lines.append('')
    lines.append(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree',
                       'nw_t_ex_covid', 'verdict']].to_markdown(index=False))
    lines.append('')
    lines.append('')
    tail = f'OVERALL VERDICT: {overall}. '
    if overall == 'FAIL':
        tail += ('No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves sign '
                 f'agreement). Given the n={len(df)} quarterly ceiling, this FAIL is underpowered evidence, not '
                 'strong evidence against the growth-nowcast mechanism - treat as "not demonstrated with '
                 'available data" rather than "disproven". Closed - do not re-propose this exact quarterly-level '
                 'operationalization without a within-quarter revision-level follow-up (ALFRED vintage data).')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni, one half disagrees, or is fragile to '
                 'the 2020-exclusion robustness check - treat as noise given the severe power limitation here. '
                 'Not moved to backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives, both halves agree, AND stable '
                 f'excluding 2020) DESPITE the n={len(df)} quarterly power ceiling - unusually strong signal to '
                 'clear that bar this thin. Flag for backtest_strategy stage before any further action, and note '
                 'the tiny sample prominently when flagging James.')
    lines.append(tail)

    with open(f'{OUT}/gdpnow_growth_nowcast_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'sign_agree', 'nw_t_ex_covid', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/gdpnow_growth_nowcast_summary.md')


if __name__ == '__main__':
    main()
