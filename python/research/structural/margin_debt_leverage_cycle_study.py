#!/usr/bin/env python3
"""
Pre-registered study: FINRA aggregate customer margin debt (Minsky-style
leverage cycle) vs forward SPX returns/vol.

Thesis (queue id=margin_debt_leverage_cycle): Minsky financial-instability
literature and market folklore (2000, 2007, 2021 episodes) hold that extreme
margin-debt growth marks late-cycle leverage buildup, and that a ROLLOVER in
that growth (debt growth decelerating from a high level) precedes drawdowns
more reliably than the level itself. This is mechanistically distinct from
every closed family in PRIOR_FINDINGS.md: it is retail/prime-broker credit
leverage, not options-dealer hedging (GEX/VIX-term), futures speculator
positioning (COT), FX/earnings-translation flow (dollar regime), or corporate
calendar mechanics.

CRITICAL DESIGN NOTE: raw margin debt is mechanically correlated with the
SPX level itself (position values rise with prices even with zero new
buying, and share count grows with buybacks/issuance), so a naive "margin
debt YoY growth -> forward return" test mostly re-discovers price momentum,
not a leverage signal. To isolate the leverage mechanism we ALSO test a
price-normalized "leverage ratio" = debt_balances_mm / SPX price level,
whose YoY growth measures whether debt-financed demand is growing FASTER
than the index itself (true re-leveraging), not just tracking it.

Data:
  - outputs/markets/cache/margin_debt.csv (fetchMarginDebt.py, FINRA Rule
    4521(d) aggregate, monthly since 1997-01, 357 months through 2026-09).
    FINRA publishes in the THIRD WEEK of the month following the reference
    month (verified via finra.org FAQ, Oct 2026) - a figure is 4-7 weeks old
    when public. SIGNAL DATE used throughout is an approximated publication
    date (reference month-end + 1 month, day 18 = mid third-week), NEVER the
    reference month-end itself, to avoid lookahead. The first available
    SPX trading day on/after that approximate publication date is the
    effective signal day; forward returns are computed strictly AFTER that
    day (same rolling/shift convention as every other script in this repo).
  - outputs/markets/cache/spy_gex_daily.csv (SPX level, 2011-05+) for prices,
    forward returns, and forward realized vol.
  Because SPX price history here starts 2011-05, the usable sample is
  2011-05 to 2026-09 (~185 months), not the full 1997+ margin-debt history.

Pre-registered hypotheses (fixed before computing any results):
  H1 raw-growth continuation (mechanical-correlation check, expected to
     mostly reflect price momentum, not leverage per se): margin debt YoY
     growth, quintiles, vs forward 1m (21td) and forward 3m (63td) SPX
     return excess over unconditional mean. (10 cells)
  H2 leverage-ratio growth (the real re-leveraging test, net of price
     level): YoY change in log(debt_balances_mm / SPX price), quintiles,
     vs forward 1m and forward 3m return excess. (10 cells)
  H3 extreme leverage events: leverage-ratio z-score (36-month trailing
     rolling mean/std of the log leverage ratio) >= +1.5 ("froth"/over-
     leveraged) and <= -1.5 ("deleveraging") vs forward 3m return excess
     and forward 3m realized-vol excess. (4 cells)
  H4 Minsky rollover: leverage z-score has fallen by >=0.75 from its own
     trailing 6-month max while that max was itself >=1.0 (the classic
     "growth decelerating from a high" rollover signature) vs forward 3m
     return excess. (1 cell)

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >= 2.0
full sample AND same sign in both chronological halves. NW lag = 1 for
forward-1m cells (non-overlapping monthly sampling) and 2 for forward-3m
cells (up to 2-month overlap between consecutive monthly signals).
Bonferroni m = number of cells with a computable NW t-stat and n>=30;
bonf_p = min(1, raw_p * m). PASS requires bonf_p < 0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/margin_debt_leverage_cycle_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
ZWIN = 36  # months, trailing rolling window for leverage z-score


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

    md = pd.read_csv(f'{REPO}/outputs/markets/cache/margin_debt.csv', parse_dates=['date'])
    md = md.sort_values('date').reset_index(drop=True)
    # approximate publication date: reference month-end + 1 month, 18th (mid third-week)
    md['pub_date'] = md['date'] + pd.DateOffset(months=1, day=18)

    # SPX price at the reference month itself (contemporaneous, no lookahead -
    # month-end price is public knowledge by the time debt data for that
    # month is even collected, let alone published) for the leverage ratio.
    ref_price = pd.merge_asof(md[['date']].sort_values('date'), spx[['date', 'price']].sort_values('date'),
                               on='date', direction='backward')
    md['spx_ref_price'] = ref_price['price'].values

    md['debt_yoy'] = md['debit_balances_mm'] / md['debit_balances_mm'].shift(12) - 1.0
    md['lev_ratio'] = md['debit_balances_mm'] / md['spx_ref_price']
    md['log_lev'] = np.log(md['lev_ratio'])
    md['lev_yoy'] = md['log_lev'] - md['log_lev'].shift(12)
    md['lev_roll_mean'] = md['log_lev'].rolling(ZWIN).mean()
    md['lev_roll_std'] = md['log_lev'].rolling(ZWIN).std()
    md['lev_z'] = (md['log_lev'] - md['lev_roll_mean']) / md['lev_roll_std']
    md['lev_z_max6'] = md['lev_z'].rolling(6).max()
    md['lev_z_max6_prior'] = md['lev_z_max6'].shift(1)  # the max BEFORE this month, avoid self-inclusion quirks
    md['rollover'] = (md['lev_z_max6_prior'] >= 1.0) & ((md['lev_z_max6_prior'] - md['lev_z']) >= 0.75)

    # map pub_date -> next available SPX trading day, carry forward returns from there
    spx_small = spx[['date', 'fwd21', 'fwd63', 'fwd63_rv']].sort_values('date')
    merged = pd.merge_asof(md.sort_values('pub_date'), spx_small, left_on='pub_date', right_on='date',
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
    # usable sample: needs fwd63 (drops last 3 months), lev_z (drops first 36+12 months
    # for YoY + rolling window), and a matched signal trading day
    df = df.dropna(subset=['signal_trading_date', 'fwd63']).reset_index(drop=True)
    print(f'n={len(df)} months, {df["date"].min().date()} -> {df["date"].max().date()} '
          f'(reference month); signal dates {df["pub_date"].min().date()} -> {df["pub_date"].max().date()}')

    rows = []

    # NOTE on unconditional means: each family computes its own eligible
    # sub-sample's unconditional mean as the baseline for "excess" (NOT the
    # full 1997-2026 sample mean). lev_yoy/lev_z/rollover are only populated
    # from ~2012 onward (SPX price history start + rolling lookback), a
    # materially stronger-return sub-period than the full 1997-2026 history
    # (which includes the dot-com bust and 2008 crash). Comparing a recent-
    # period-only quintile mean against a FULL-sample unconditional mean
    # would make every quintile look like it has "positive excess" simply
    # because the recent sub-period outperformed the full history - a
    # baseline-mismatch artifact, not a real cross-sectional quintile effect.

    # NOTE on half-splits: debt_yoy is available back to 1998 (full history),
    # but lev_yoy/lev_z/rollover need SPX price history (2011-05+) plus a
    # 12-36 month rolling lookback, so they are only populated from ~2014
    # onward. A single GLOBAL half-split of the full 1997-2026 sample would
    # put almost none of the H2/H3/H4 observations in the first half (pure
    # artifact of feature availability, not a real stability check). Each
    # family therefore computes its OWN chronological half-split over its
    # own eligible sub-sample.

    # ---- H1: raw margin debt YoY growth quintiles (mechanical-correlation check)
    sub_all = df.dropna(subset=['debt_yoy']).reset_index(drop=True)
    if len(sub_all) >= 30:
        sub_all = sub_all.copy()
        uncond_fwd21_h1 = sub_all['fwd21'].mean()
        uncond_fwd63_h1 = sub_all['fwd63'].mean()
        h1_1, h1_2 = half_split(sub_all)
        sub_all['q'] = pd.qcut(sub_all['debt_yoy'], 5, labels=['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest'], duplicates='drop')
        for q in sub_all['q'].cat.categories:
            sub = sub_all[sub_all['q'] == q]
            dates_q = set(sub['date'])
            s1 = h1_1[h1_1['date'].isin(dates_q)]
            s2 = h1_2[h1_2['date'].isin(dates_q)]
            if len(sub) < 20:
                continue
            rows.append(test_cell(f'H1_debtYoY_{q}_fwd1m', 'H1_raw_growth', 1,
                                   sub['fwd21'] - uncond_fwd21_h1,
                                   s1['fwd21'] - uncond_fwd21_h1 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd21'] - uncond_fwd21_h1 if len(s2) else pd.Series(dtype=float)))
            rows.append(test_cell(f'H1_debtYoY_{q}_fwd3m', 'H1_raw_growth', 2,
                                   sub['fwd63'] - uncond_fwd63_h1,
                                   s1['fwd63'] - uncond_fwd63_h1 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd63'] - uncond_fwd63_h1 if len(s2) else pd.Series(dtype=float)))

    # ---- H2: leverage-ratio YoY change quintiles (price-normalized, the real test)
    sub_all = df.dropna(subset=['lev_yoy']).reset_index(drop=True)
    if len(sub_all) >= 30:
        sub_all = sub_all.copy()
        uncond_fwd21_h2 = sub_all['fwd21'].mean()
        uncond_fwd63_h2 = sub_all['fwd63'].mean()
        h2_1, h2_2 = half_split(sub_all)
        sub_all['q'] = pd.qcut(sub_all['lev_yoy'], 5, labels=['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest'], duplicates='drop')
        for q in sub_all['q'].cat.categories:
            sub = sub_all[sub_all['q'] == q]
            dates_q = set(sub['date'])
            s1 = h2_1[h2_1['date'].isin(dates_q)]
            s2 = h2_2[h2_2['date'].isin(dates_q)]
            if len(sub) < 20:
                continue
            rows.append(test_cell(f'H2_levYoY_{q}_fwd1m', 'H2_leverage_growth', 1,
                                   sub['fwd21'] - uncond_fwd21_h2,
                                   s1['fwd21'] - uncond_fwd21_h2 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd21'] - uncond_fwd21_h2 if len(s2) else pd.Series(dtype=float)))
            rows.append(test_cell(f'H2_levYoY_{q}_fwd3m', 'H2_leverage_growth', 2,
                                   sub['fwd63'] - uncond_fwd63_h2,
                                   s1['fwd63'] - uncond_fwd63_h2 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd63'] - uncond_fwd63_h2 if len(s2) else pd.Series(dtype=float)))

    # ---- H3: extreme leverage z-score events (eligible sample = lev_z non-null)
    lev_z_valid = df.dropna(subset=['lev_z']).reset_index(drop=True)
    uncond_fwd63_h3 = lev_z_valid['fwd63'].mean() if len(lev_z_valid) else np.nan
    uncond_fwd63_rv_h3 = lev_z_valid['fwd63_rv'].mean() if len(lev_z_valid) else np.nan
    h3_1, h3_2 = half_split(lev_z_valid) if len(lev_z_valid) >= 30 else (pd.DataFrame(), pd.DataFrame())
    froth = df[df['lev_z'] >= 1.5]
    delever = df[df['lev_z'] <= -1.5]
    for ev, tag in [(froth, 'H3_froth'), (delever, 'H3_delever')]:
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

    # ---- H4: Minsky rollover (leverage decelerating from a high); eligible = rollover flag non-null
    rollover_valid = df.dropna(subset=['rollover']).reset_index(drop=True)
    uncond_fwd63_h4 = rollover_valid['fwd63'].mean() if len(rollover_valid) else np.nan
    h4_1, h4_2 = half_split(rollover_valid) if len(rollover_valid) >= 30 else (pd.DataFrame(), pd.DataFrame())
    roll = df[df['rollover'] == True]  # noqa: E712
    dates_r = set(roll['date'])
    r1 = h4_1[h4_1['date'].isin(dates_r)] if len(h4_1) else pd.DataFrame()
    r2 = h4_2[h4_2['date'].isin(dates_r)] if len(h4_2) else pd.DataFrame()
    if len(roll) >= 15:
        rows.append(test_cell('H4_rollover_fwd3m_ret', 'H4_rollover', 2,
                               roll['fwd63'] - uncond_fwd63_h4,
                               r1['fwd63'] - uncond_fwd63_h4 if len(r1) else pd.Series(dtype=float),
                               r2['fwd63'] - uncond_fwd63_h4 if len(r2) else pd.Series(dtype=float)))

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
    res.to_csv(f'{OUT}/margin_debt_leverage_cycle_results.csv', index=False)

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
    lines.append('# FINRA aggregate margin debt (Minsky leverage cycle) vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} monthly observations, reference months {df["date"].min().date()} to '
                  f'{df["date"].max().date()}, signal (publication) dates {df["pub_date"].min().date()} to '
                  f'{df["pub_date"].max().date()}. Limited to 2011-05+ by spy_gex_daily.csv price history start. '
                  'See script docstring for pre-registered H1-H4 and the leverage-ratio price-normalization '
                  'design rationale.')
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
                 'sign agreement). Neither raw margin-debt growth (mechanically correlated with price '
                 'momentum) nor the price-normalized leverage-ratio growth, nor extreme leverage z-score '
                 'events, nor the Minsky rollover signature show a stable forward-return or forward-vol '
                 "signature in SPX 2011-2026 at monthly sampling. Consistent with this repo's broader "
                 'finding that macro/positioning-level regime variables (COT, dollar regime, implied '
                 'correlation) rarely translate into a clean forward-return edge even when a plausible '
                 'mechanism exists.')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in '
                 'sign - treat as noise until an independent holdout or additional data confirms it. Not '
                 'moved to backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives AND both halves agree). '
                 'Flag for backtest_strategy stage before any further action.')
    lines.append(tail)

    with open(f'{OUT}/margin_debt_leverage_cycle_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/margin_debt_leverage_cycle_summary.md')


if __name__ == '__main__':
    main()
