#!/usr/bin/env python3
"""
Pre-registered study: Treasury International Capital (TIC) monthly net
foreign purchases of U.S. corporate equities vs forward SPX return/vol.

Thesis (queue id=tic_foreign_equity_flows): foreign investor demand for US
equities is a flow-based "buyer/seller of marginal size" mechanism, distinct
from every closed domestic-flow family in this program - CFTC COT (domestic
futures speculators/dealers/asset-managers, all 3 cuts closed), margin debt
(domestic retail leverage, closed), insider transactions (domestic corporate
insiders, closed). This is the ONLY foreign-investor equity-demand channel
ever tested here. Literature (Warnock & others on foreign flows and returns;
Fed research on 2022 foreign-outflow episodes) frames foreign net buying as a
price-pressure/demand-continuation signal and large foreign net SELLING
shocks as a bearish overhang/contrarian-reversal candidate - both
pre-registered below.

CAVEAT pre-registered up front: monthly frequency is the same statistical-
power limitation that has repeatedly hurt this program's recent macro series
(margin_debt FAIL, consumer_sentiment PARTIAL/noise, ERP FAIL, NFCI
PARTIAL/noise). ~185 usable months (2011-05+, bounded by spy_gex_daily.csv)
is the same order of magnitude as those studies.

SCALE CONFOUND GUARD: nominal dollar flow magnitudes have grown mechanically
over 1978-2026 as US equity market cap grew by >50x - a raw-dollar quintile
sort would trivially correlate with calendar time (and therefore with
whatever SPX did over that same multi-decade uptrend), which is not a real
edge. To avoid this we NEVER sort on raw dollar flow; every feature is a
TRAILING, NO-LOOKAHEAD z-score (36-month rolling mean/std, using only data
up to and including the current month) before quintiling - the same
normalize-before-sorting discipline margin_debt_leverage_cycle's leverage-
ratio arm and rv_forecast's vol-regime work already use.

Data:
  - outputs/markets/cache/tic_foreign_equity_flows.csv (fetchTicForeignEquityFlows.py,
    Treasury TIC monthly press-release history, 1978-2026, release_date =
    month-end + 50 calendar days, a conservative no-lookahead proxy that
    exceeds every observed 2023-2026 release lag).
  - outputs/markets/cache/spy_gex_daily.csv (SPX level, 2011-05+) for prices,
    forward returns, forward realized vol.
  Usable sample: 2011-05 to ~2026-07 (bounded by the SPX series and by the
  36-month rolling-z warmup within that bound).

Pre-registered hypotheses (fixed before computing any results):
  H1 flow-level z-score quintiles: total_equity_net 36mo-trailing z-score,
     quintiles, vs forward 1m (21td) and forward 3m (63td) SPX return excess
     over the eligible sub-sample's own unconditional mean. Thesis: HIGH
     foreign net buying (q5) -> higher forward return (demand/price-pressure
     continuation), LOW/negative (q1, net selling) -> lower forward return.
     (10 cells)
  H2 flow-momentum (3-month rolling sum) z-score quintiles: same demand-
     continuation thesis but on the persistence/trend of flows rather than
     the single-month level, vs forward 1m and forward 3m return excess.
     (10 cells)
  H3 extreme events: flow-level z-score <= -1.5 (extreme foreign SELLING
     shock) and >= +1.5 (extreme foreign BUYING shock) vs forward 3m return
     excess and forward 3m realized-vol excess. Thesis: a selling shock is a
     bearish-overhang / elevated-uncertainty signal (lower fwd return, higher
     fwd vol); a buying shock is a demand-continuation signal (higher fwd
     return). (4 cells)

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >= 2.0
full sample AND same sign in both chronological halves. NW lag = 1 for
forward-1m cells (non-overlapping monthly sampling) and 2 for forward-3m
cells (up to 2-month overlap between consecutive monthly signals) - same
convention as consumer_sentiment_extremes_study.py / margin_debt_leverage_cycle_study.py.
Bonferroni m = number of cells with a computable NW t-stat and n>=20;
bonf_p = min(1, raw_p * m). PASS requires bonf_p < 0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/tic_foreign_equity_flows_study.py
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

    tic = pd.read_csv(f'{REPO}/outputs/markets/cache/tic_foreign_equity_flows.csv', parse_dates=['month_end_date', 'release_date'])
    tic = tic.sort_values('month_end_date').reset_index(drop=True)

    # trailing, no-lookahead 36mo rolling z-score of the monthly flow level
    roll_mean = tic['total_equity_net'].rolling(ZWIN).mean()
    roll_std = tic['total_equity_net'].rolling(ZWIN).std()
    tic['flow_z'] = (tic['total_equity_net'] - roll_mean) / roll_std

    # 3-month rolling sum (persistence/momentum of flows), then z-scored the
    # same trailing no-lookahead way over its own 36mo window
    tic['flow_sum3'] = tic['total_equity_net'].rolling(3).sum()
    mom_mean = tic['flow_sum3'].rolling(ZWIN).mean()
    mom_std = tic['flow_sum3'].rolling(ZWIN).std()
    tic['flow_mom_z'] = (tic['flow_sum3'] - mom_mean) / mom_std

    spx_small = spx[['date', 'fwd21', 'fwd63', 'fwd63_rv']].sort_values('date')
    # CRITICAL lookahead-snap guard (same pattern caught in consumer_sentiment_extremes):
    # a release_date earlier than the first available SPX date would wrongly
    # snap to that first SPX date under merge_asof(direction='forward').
    # TIC history runs back to 1978 while spy_gex_daily.csv starts 2011-05-02,
    # so filter before merging.
    tic = tic[tic['release_date'] >= spx_small['date'].min()].reset_index(drop=True)
    merged = pd.merge_asof(tic.sort_values('release_date'), spx_small, left_on='release_date', right_on='date',
                            direction='forward', suffixes=('', '_signal'))
    merged = merged.rename(columns={'date': 'signal_trading_date'})
    return merged


def half_split(df):
    mid = df['month_end_date'].iloc[len(df) // 2]
    return df[df['month_end_date'] < mid], df[df['month_end_date'] >= mid]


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
    print(f'n={len(df)} months, {df["month_end_date"].min().date()} -> {df["month_end_date"].max().date()} '
          f'(reference month-end); release/signal dates {df["release_date"].min().date()} -> {df["release_date"].max().date()}')

    rows = []

    # ---- H1: flow-level 36mo-trailing z-score quintiles
    sub_all = df.dropna(subset=['flow_z']).reset_index(drop=True)
    if len(sub_all) >= 30:
        sub_all = sub_all.copy()
        uncond_fwd21_h1 = sub_all['fwd21'].mean()
        uncond_fwd63_h1 = sub_all['fwd63'].mean()
        h1_1, h1_2 = half_split(sub_all)
        sub_all['q'] = pd.qcut(sub_all['flow_z'], 5, labels=['q1_heaviest_selling', 'q2', 'q3', 'q4', 'q5_heaviest_buying'], duplicates='drop')
        for q in sub_all['q'].cat.categories:
            sub = sub_all[sub_all['q'] == q]
            dates_q = set(sub['month_end_date'])
            s1 = h1_1[h1_1['month_end_date'].isin(dates_q)]
            s2 = h1_2[h1_2['month_end_date'].isin(dates_q)]
            if len(sub) < 15:
                continue
            rows.append(test_cell(f'H1_flowz_{q}_fwd1m', 'H1_level', 1,
                                   sub['fwd21'] - uncond_fwd21_h1,
                                   s1['fwd21'] - uncond_fwd21_h1 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd21'] - uncond_fwd21_h1 if len(s2) else pd.Series(dtype=float)))
            rows.append(test_cell(f'H1_flowz_{q}_fwd3m', 'H1_level', 2,
                                   sub['fwd63'] - uncond_fwd63_h1,
                                   s1['fwd63'] - uncond_fwd63_h1 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd63'] - uncond_fwd63_h1 if len(s2) else pd.Series(dtype=float)))

    # ---- H2: 3-month flow-momentum z-score quintiles
    sub_all = df.dropna(subset=['flow_mom_z']).reset_index(drop=True)
    if len(sub_all) >= 30:
        sub_all = sub_all.copy()
        uncond_fwd21_h2 = sub_all['fwd21'].mean()
        uncond_fwd63_h2 = sub_all['fwd63'].mean()
        h2_1, h2_2 = half_split(sub_all)
        sub_all['q'] = pd.qcut(sub_all['flow_mom_z'], 5, labels=['q1_selling_momentum', 'q2', 'q3', 'q4', 'q5_buying_momentum'], duplicates='drop')
        for q in sub_all['q'].cat.categories:
            sub = sub_all[sub_all['q'] == q]
            dates_q = set(sub['month_end_date'])
            s1 = h2_1[h2_1['month_end_date'].isin(dates_q)]
            s2 = h2_2[h2_2['month_end_date'].isin(dates_q)]
            if len(sub) < 15:
                continue
            rows.append(test_cell(f'H2_flowmomz_{q}_fwd1m', 'H2_momentum', 1,
                                   sub['fwd21'] - uncond_fwd21_h2,
                                   s1['fwd21'] - uncond_fwd21_h2 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd21'] - uncond_fwd21_h2 if len(s2) else pd.Series(dtype=float)))
            rows.append(test_cell(f'H2_flowmomz_{q}_fwd3m', 'H2_momentum', 2,
                                   sub['fwd63'] - uncond_fwd63_h2,
                                   s1['fwd63'] - uncond_fwd63_h2 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd63'] - uncond_fwd63_h2 if len(s2) else pd.Series(dtype=float)))

    # ---- H3: extreme flow-level z-score shock events
    z_valid = df.dropna(subset=['flow_z']).reset_index(drop=True)
    uncond_fwd63_h3 = z_valid['fwd63'].mean() if len(z_valid) else np.nan
    uncond_fwd63_rv_h3 = z_valid['fwd63_rv'].mean() if len(z_valid) else np.nan
    h3_1, h3_2 = half_split(z_valid) if len(z_valid) >= 30 else (pd.DataFrame(), pd.DataFrame())
    selling_shock = df[df['flow_z'] <= -1.5]
    buying_shock = df[df['flow_z'] >= 1.5]
    for ev, tag in [(selling_shock, 'H3_selling_shock'), (buying_shock, 'H3_buying_shock')]:
        dates_ev = set(ev['month_end_date'])
        e1 = h3_1[h3_1['month_end_date'].isin(dates_ev)] if len(h3_1) else pd.DataFrame()
        e2 = h3_2[h3_2['month_end_date'].isin(dates_ev)] if len(h3_2) else pd.DataFrame()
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
    res.to_csv(f'{OUT}/tic_foreign_equity_flows_results.csv', index=False)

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
    lines.append('# Treasury TIC monthly net foreign purchases of US corporate equities vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} monthly observations, reference months {df["month_end_date"].min().date()} to '
                  f'{df["month_end_date"].max().date()}, signal (release-date, 50-day publication-lag proxy) dates '
                  f'{df["release_date"].min().date()} to {df["release_date"].max().date()}. Limited to 2011-05+ by '
                  'spy_gex_daily.csv price history start plus the 36-month rolling-z warmup. See script docstring '
                  'for pre-registered H1-H3. All features are trailing no-lookahead 36-month rolling z-scores of '
                  'the raw dollar flow (never raw-dollar quintiles) to avoid a mechanical scale-growth confound '
                  '(nominal US equity market cap grew >50x over the TIC series\' full 1978-2026 history).')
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
                 'agreement). Neither the flow-level z-score test, the 3-month flow-momentum z-score test, nor '
                 'the extreme selling/buying shock events show a stable forward-return or forward-vol signature '
                 'in SPX 2011-2026 at monthly sampling. The foreign-investor demand channel does not show a '
                 'usable edge here, consistent with this program\'s broader pattern that monthly-frequency '
                 'flow/macro variables are underpowered against the Bonferroni-corrected discipline.')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - '
                 'treat as noise until an independent holdout or additional data confirms it. Not moved to '
                 'backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives AND both halves agree). Flag for '
                 'backtest_strategy stage before any further action.')
    lines.append(tail)

    with open(f'{OUT}/tic_foreign_equity_flows_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/tic_foreign_equity_flows_summary.md')


if __name__ == '__main__':
    main()
