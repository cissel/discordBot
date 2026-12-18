#!/usr/bin/env python3
"""
Pre-registered study: FRED RMFSL (Retail Money Market Funds, "cash on the
sidelines") level and growth-rate regime vs forward SPX return/vol.

Thesis (queue id=money_market_fund_cash_sidelines): the 2023-2025 financial-
media "$6-7 trillion cash on the sidelines" narrative argues record money-
market-fund balances represent latent dry powder that eventually rotates
into equities (bullish, contrarian-level framing), while MMF OUTFLOWS
(balances declining, i.e. cash actually leaving MMFs) are argued to be a
coincident/leading risk-on signal as that cash rotates into risk assets
(bearish-for-level-growth / bullish-for-level-decline framing). Distinct
mechanism from every closed flow family: net_liquidity (already PASSed/
closed) measures Fed balance-sheet reserves minus RRP minus TGA, a monetary-
plumbing quantity; vol_control_flow (closed) measures trailing realized-vol-
targeting flow, not aggregate cash allocation. This is retail/institutional
CASH ALLOCATION specifically, never tested in this program.

SCOPE CAVEAT pre-registered up front: RMFSL is the RETAIL-only component of
M2 money funds (~$3.1T as of 2026-09), not the full ~$6-7T retail+
institutional total the media narrative usually cites (the weekly
retail/institutional split WRMFSL/WIMFSL was discontinued Feb 2021; ICI's
own total-AUM figure was already found non-scrapable with sufficient free
history per the closed ici_fund_flows investigation). RMFSL is used as the
best free, long-history, no-key proxy per the queue's explicit instruction.
MONTHLY FREQUENCY CAVEAT (same repeated limitation that hurt margin_debt,
consumer_sentiment, ERP, NFCI in this program): ~180 usable months is a real
statistical-power ceiling.

SCALE CONFOUND GUARD: nominal RMFSL dollar levels have grown mechanically
from ~$900B (2011) to ~$3085B (2026-09), a >3x secular increase over the
study window driven by population/economy/industry growth and the 2022-2024
rate-hiking cycle pulling bank deposits into MMFs, not by a stationary
"dry powder" regime. A raw-dollar-level quintile sort would trivially
correlate with calendar time. Per this program's standing discipline
(established in tic_foreign_equity_flows_study.py / margin_debt's leverage-
ratio arm), we NEVER sort on the raw dollar level - every feature is a
TRAILING, NO-LOOKAHEAD 36-month rolling z-score (level z-score and YoY-
growth-rate z-score) computed using only data up to and including the
current month, before quintiling.

Data:
  - outputs/markets/cache/money_market_fund_cash.csv (fetchMoneyMarketFundCash.py,
    FRED RMFSL, monthly SA, 1973-11 to 2026-09). Signal date = reference
    month-end + 1 calendar month (conservative no-lookahead proxy; actual
    H.6 release is the 4th Tuesday of the following month, ~24-28 calendar
    days after month-end, so +1 month is at least as conservative as
    consumer_sentiment_extremes_study.py's identical convention for the
    same monthly-FRED-series pattern).
  - outputs/markets/cache/spy_gex_daily.csv (SPX level, 2011-05+) for prices,
    forward returns, forward realized vol.
  Usable sample: 2011-05 to ~2026-06 (bounded by the SPX series and by the
  36-month rolling-z warmup within that bound).

Pre-registered hypotheses (fixed before computing any results):
  H1 level z-score quintiles: RMFSL 36mo-trailing z-score, quintiles, vs
     forward 1m (21td) and forward 3m (63td) SPX return excess over the
     eligible sub-sample's own unconditional mean. Thesis: HIGH z-score
     (q5, record dry powder relative to recent trend) -> higher forward
     return (contrarian capital-rotation-into-equities thesis); LOW z-score
     (q1) -> lower forward return. (10 cells)
  H2 YoY growth-rate z-score quintiles: RMFSL 12-month % growth, 36mo-
     trailing z-score, quintiles, vs forward 1m and forward 3m return
     excess. Thesis: RISING MMF growth (q5, cash actively accumulating,
     risk-off caution) -> lower forward return; FALLING/negative growth
     (q1, cash actively leaving MMFs into risk assets) -> higher forward
     return (opposite sign from H1's static-level framing, since this is
     the FLOW/momentum version not the level version). (10 cells)
  H3 extreme events: level z-score >= +1.5 (extreme cash-pile accumulation
     shock) and <= -1.5 (extreme cash-pile drawdown shock) vs forward 3m
     return excess and forward 3m realized-vol excess. (4 cells)

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >= 2.0
full sample AND same sign in both chronological halves. NW lag = 1 for
forward-1m cells (non-overlapping monthly sampling) and 2 for forward-3m
cells (up to 2-month overlap between consecutive monthly signals) - same
convention as consumer_sentiment_extremes_study.py / tic_foreign_equity_flows_study.py.
Bonferroni m = number of cells with a computable NW t-stat and n>=20;
bonf_p = min(1, raw_p * m). PASS requires bonf_p < 0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/money_market_fund_cash_sidelines_study.py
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

    mmf = pd.read_csv(f'{REPO}/outputs/markets/cache/money_market_fund_cash.csv', parse_dates=['date'])
    mmf = mmf.sort_values('date').reset_index(drop=True)
    # conservative no-lookahead proxy: signal date = reference month + 1 calendar month
    mmf['pub_date'] = mmf['date'] + pd.DateOffset(months=1)

    # trailing, no-lookahead 36mo rolling z-score of the level
    roll_mean = mmf['rmfsl'].rolling(ZWIN).mean()
    roll_std = mmf['rmfsl'].rolling(ZWIN).std()
    mmf['level_z'] = (mmf['rmfsl'] - roll_mean) / roll_std

    # YoY growth rate, then z-scored the same trailing no-lookahead way
    mmf['yoy_growth'] = mmf['rmfsl'] / mmf['rmfsl'].shift(12) - 1.0
    g_mean = mmf['yoy_growth'].rolling(ZWIN).mean()
    g_std = mmf['yoy_growth'].rolling(ZWIN).std()
    mmf['growth_z'] = (mmf['yoy_growth'] - g_mean) / g_std

    spx_small = spx[['date', 'fwd21', 'fwd63', 'fwd63_rv']].sort_values('date')
    # CRITICAL lookahead-snap guard (same pattern caught in consumer_sentiment_extremes
    # and tic_foreign_equity_flows): a pub_date earlier than the first available SPX
    # date would wrongly snap to that first SPX date under merge_asof(direction='forward').
    # RMFSL history runs back to 1973 while spy_gex_daily.csv starts 2011-05-02, so
    # filter before merging.
    mmf = mmf[mmf['pub_date'] >= spx_small['date'].min()].reset_index(drop=True)
    merged = pd.merge_asof(mmf.sort_values('pub_date'), spx_small, left_on='pub_date', right_on='date',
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
        sub_all['q'] = pd.qcut(sub_all['level_z'], 5, labels=['q1_lowest', 'q2', 'q3', 'q4', 'q5_record_cashpile'], duplicates='drop')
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

    # ---- H2: YoY growth-rate 36mo-trailing z-score quintiles
    sub_all = df.dropna(subset=['growth_z']).reset_index(drop=True)
    if len(sub_all) >= 30:
        sub_all = sub_all.copy()
        uncond_fwd21_h2 = sub_all['fwd21'].mean()
        uncond_fwd63_h2 = sub_all['fwd63'].mean()
        h2_1, h2_2 = half_split(sub_all)
        sub_all['q'] = pd.qcut(sub_all['growth_z'], 5, labels=['q1_shrinking_most', 'q2', 'q3', 'q4', 'q5_growing_most'], duplicates='drop')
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

    # ---- H3: extreme level-z-score shock events
    z_valid = df.dropna(subset=['level_z']).reset_index(drop=True)
    uncond_fwd63_h3 = z_valid['fwd63'].mean() if len(z_valid) else np.nan
    uncond_fwd63_rv_h3 = z_valid['fwd63_rv'].mean() if len(z_valid) else np.nan
    h3_1, h3_2 = half_split(z_valid) if len(z_valid) >= 30 else (pd.DataFrame(), pd.DataFrame())
    drawdown_shock = df[df['level_z'] <= -1.5]
    accumulation_shock = df[df['level_z'] >= 1.5]
    for ev, tag in [(drawdown_shock, 'H3_drawdown_shock'), (accumulation_shock, 'H3_accumulation_shock')]:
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
    res.to_csv(f'{OUT}/money_market_fund_cash_sidelines_results.csv', index=False)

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
    lines.append('# FRED RMFSL (Retail Money Market Funds, "cash on the sidelines") vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} monthly observations, reference months {df["date"].min().date()} to '
                  f'{df["date"].max().date()}, signal (1-month-lag publication proxy) dates '
                  f'{df["pub_date"].min().date()} to {df["pub_date"].max().date()}. Limited to 2011-05+ by '
                  'spy_gex_daily.csv price history start plus the 36-month rolling-z warmup. See script docstring '
                  'for pre-registered H1-H3 and the RMFSL retail-only scope caveat. All features are trailing '
                  'no-lookahead 36-month rolling z-scores (never raw-dollar-level quintiles) to avoid a mechanical '
                  'scale-growth confound (RMFSL grew >3x nominal, $900B->$3085B, over the 2011-2026 study window).')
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
                 'agreement). Neither the level z-score test, the YoY growth-rate z-score test, nor the extreme '
                 'accumulation/drawdown shock events show a stable forward-return or forward-vol signature in SPX '
                 '2011-2026 at monthly sampling. The "cash on the sidelines" dry-powder narrative does not show a '
                 'usable edge via this retail-only proxy, consistent with this program\'s broader pattern that '
                 'monthly-frequency macro/flow variables are underpowered against the Bonferroni-corrected '
                 'discipline.')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - '
                 'treat as noise until an independent holdout or additional data confirms it. Not moved to '
                 'backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives AND both halves agree). Flag for '
                 'backtest_strategy stage before any further action.')
    lines.append(tail)

    with open(f'{OUT}/money_market_fund_cash_sidelines_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/money_market_fund_cash_sidelines_summary.md')


if __name__ == '__main__':
    main()
