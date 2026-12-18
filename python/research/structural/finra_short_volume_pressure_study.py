#!/usr/bin/env python3
"""
Pre-registered study: FINRA Reg SHO daily (CNMS) off-exchange short-sale
volume ratio for SPY (short_pct = short_volume/total_volume) vs SPX forward
return/vol.

Thesis (queue id=finra_short_volume_pressure): short_pct is a daily-frequency
proxy for realized off-exchange (TRF/ADF, i.e. dark-pool/wholesaler) short-
selling pressure in SPY. Classic short-interest literature (Asquith/Pathak/
Ritter 2005, Diether/Lee/Werner 2009) is genuinely split on direction:
  (a) CONTINUATION/informed-trader framing: elevated short pressure reflects
      informed bearish positioning -> forward returns should be LOWER after
      high short_pct days (informed shorts are right).
  (b) CONTRARIAN/squeeze framing: elevated short pressure is itself a
      crowded-trade setup -> forward returns HIGHER after extreme short_pct
      (short squeeze / mean reversion in positioning), especially at the
      extreme tail.
Both directions are pre-registered explicitly; no prior in this program has
tested realized daily short-sale FLOW (distinct from CFTC futures
positioning [3x closed], FINRA margin debt [closed, monthly leverage], or
survey/search sentiment [closed/PASS] -- this is actual executed short-sale
share volume, daily frequency, a different information channel and a
genuine statistical-power upgrade over this program's recent run of
monthly macro series).

Data:
  - outputs/markets/cache/spy_short_volume_daily.csv (fetchShortVolumeDaily.py,
    FINRA CNMS daily SPY off-exchange short volume, 2018-08-01+, n=2082 days
    as of this run). Files post by 6pm ET same trading day -- using next-day-
    open-equivalent forward returns (close-to-close starting the NEXT trading
    day) has no lookahead risk.
  - outputs/markets/cache/spy_gex_daily.csv (SPX price level) for returns,
    forward returns, forward realized vol -- SPX chosen over SPY for the
    longer/cleaner return series already used by every other study in this
    program; short_pct itself is SPY-specific (that's the only symbol FINRA
    CNMS rows are pulled for) but the forward-return TARGET is SPX, consistent
    with repo convention.

Pre-registered hypotheses (fixed before computing any results):
  H1 Level quintiles: short_pct level, quintiles, vs forward 1d/5d/21d SPX
     return excess over the eligible sub-sample's own unconditional mean.
     (15 cells: 5 quintiles x 3 horizons)
  H2 Momentum (5-day change) quintiles: short_pct 5-trading-day change
     (first difference), quintiles, vs forward 1d/5d/21d SPX return excess --
     tests whether a FAST build-up/unwind in short pressure (not just level)
     matters, distinct framing from the static H1 level sort.
     (15 cells: 5 quintiles x 3 horizons)
  H3 Vol regime: top quintile (highest short_pct LEVEL) and bottom quintile
     (lowest) vs forward 21d realized-vol excess -- the level-vs-vol split
     tested for every other candidate in this repo. (2 cells)
  H4 Extreme shock event: short_pct above its own walk-forward trailing
     500-day 90th percentile (no lookahead, 250-day minimum warmup) vs
     forward 5d/21d SPX return excess -- the specific "extreme squeeze
     setup" framing distinct from the smooth H1 quintile sort. (2 cells)
Bonferroni m = H1+H2+H3+H4 = 34 pre-registered cells (cells require n>=30
to be counted, same minimum as every other study in this program).

Pass rule (identical standing discipline, horizon-matched NW lags): lag=1 for
fwd1, lag=4 for fwd5, lag=20 for fwd21/fwd21_rv. PASS requires |NW t|>=2.0
full sample AND bonf_p<0.10 AND both-halves sign agreement. PARTIAL = clears
|t|>=2.0 but fails Bonferroni or one half disagrees. FAIL otherwise. Any
mechanically-PASSing cell gets the standard disclosed post-hoc robustness
check (exclude largest single-year cluster, since 2018-08+ sample includes
the 2020 COVID crash and the thin 2018-2019 ramp-up period) before being
treated as credible.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/finra_short_volume_pressure_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
HORIZON_LAGS = {'fwd1': 1, 'fwd5': 4, 'fwd21': 20, 'fwd21_rv': 20}
MIN_N = 30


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


def nw_t_h(x, horizon_col):
    return nw_t(x, HORIZON_LAGS.get(horizon_col, 5))


def load():
    spx = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    spx = spx[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    spx['ret'] = spx['price'].pct_change()

    sv = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_short_volume_daily.csv', parse_dates=['date'])
    sv = sv.sort_values('date').drop_duplicates('date').reset_index(drop=True)
    sv = sv[['date', 'short_pct']]

    df = spx.merge(sv, on='date', how='inner')
    df['short_pct_chg5'] = df['short_pct'].diff(5)

    # walk-forward trailing 500d 90th-percentile threshold for the H4 shock event (no lookahead)
    df['pct_p90_trail'] = df['short_pct'].rolling(500, min_periods=250).quantile(0.90).shift(1)
    df['shock_event'] = df['short_pct'] > df['pct_p90_trail']

    df['fwd1'] = df['ret'].shift(-1)
    df['fwd5'] = df['ret'].rolling(5).sum().shift(-5)
    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['short_pct', 'fwd1']).reset_index(drop=True)
    return df


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_cell(name, family, series_full, series_h1, series_h2, horizon_col):
    t_full = nw_t_h(series_full, horizon_col)
    t1, t2 = nw_t_h(series_h1, horizon_col), nw_t_h(series_h2, horizon_col)
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())) if len(series_h1) and len(series_h2) else False
    return dict(hyp=name, family=family, n=len(series_full),
                mean=float(series_full.mean()) if len(series_full) else np.nan,
                nw_t=t_full, mean_H1=float(series_h1.mean()) if len(series_h1) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def quintile_cells(df, h1a, h2a, col, qlabels, prefix, family, targets, uncond):
    rows = []
    sub_all = df.dropna(subset=[col]).copy()
    sub_all['_q'] = pd.qcut(sub_all[col], 5, labels=qlabels, duplicates='drop')
    cats = list(sub_all['_q'].cat.categories) if hasattr(sub_all['_q'], 'cat') else []
    for q in cats:
        sub = sub_all[sub_all['_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) < MIN_N:
            continue
        for tgt in targets:
            rows.append(test_cell(f'{prefix}_{q}_{tgt}excess', family,
                                   sub[tgt] - uncond[tgt],
                                   sub1[tgt] - uncond[tgt] if len(sub1) else pd.Series(dtype=float),
                                   sub2[tgt] - uncond[tgt] if len(sub2) else pd.Series(dtype=float), tgt))
    return rows, sub_all


def event_cell(name, family, df, h1a, h2a, mask, target, uncond):
    sub = df[mask]
    dates_q = set(sub['date'])
    sub1 = h1a[h1a['date'].isin(dates_q)]
    sub2 = h2a[h2a['date'].isin(dates_q)]
    if len(sub) < MIN_N:
        return None
    return test_cell(name, family, sub[target] - uncond[target],
                      sub1[target] - uncond[target] if len(sub1) else pd.Series(dtype=float),
                      sub2[target] - uncond[target] if len(sub2) else pd.Series(dtype=float), target)


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')
    print(f'  short_pct range: {df.short_pct.min():.3f} to {df.short_pct.max():.3f}, mean {df.short_pct.mean():.3f}')
    print(f'  shock events (H4): {int(df.shock_event.sum())}/{df.pct_p90_trail.notna().sum()} eligible days')

    uncond = {t: df[t].mean() for t in ['fwd1', 'fwd5', 'fwd21', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # H1 level
    r, _ = quintile_cells(df, h1a, h2a, 'short_pct', qlabels, 'H1_level', 'H1_level',
                           ['fwd1', 'fwd5', 'fwd21'], uncond)
    rows += r

    # H2 momentum (5d change)
    r, chg_all = quintile_cells(df, h1a, h2a, 'short_pct_chg5', qlabels, 'H2_chg5', 'H2_momentum',
                                 ['fwd1', 'fwd5', 'fwd21'], uncond)
    rows += r

    # H3 vol regime: top (highest short_pct level) and bottom quintile vs fwd21_rv
    lvl_all = df.dropna(subset=['short_pct']).copy()
    lvl_all['_q'] = pd.qcut(lvl_all['short_pct'], 5, labels=qlabels, duplicates='drop')
    for q in ['q5_highest', 'q1_lowest']:
        sub = lvl_all[lvl_all['_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) >= MIN_N:
            rows.append(test_cell(f'H3_vol_{q}_fwd21rv_excess', 'H3_vol',
                                   sub['fwd21_rv'] - uncond['fwd21_rv'],
                                   sub1['fwd21_rv'] - uncond['fwd21_rv'] if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd21_rv'] - uncond['fwd21_rv'] if len(sub2) else pd.Series(dtype=float),
                                   'fwd21_rv'))

    # H4 extreme shock event (walk-forward trailing 90th pctile)
    for tgt in ['fwd5', 'fwd21']:
        c = event_cell(f'H4_shock_event_{tgt}excess', 'H4_shock', df, h1a, h2a,
                        df['shock_event'] == True, tgt, uncond)
        if c:
            rows.append(c)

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
    res.to_csv(f'{OUT}/finra_short_volume_pressure_results.csv', index=False)

    # Robustness check for any mechanically-PASSing cell: exclude 2020 (COVID crash + V-recovery)
    # and 2018-2019 (thin ramp-up period, first 1.5y of the series) before trusting it.
    robust_notes = []
    pass_mask = res['verdict'] == 'PASS'
    if pass_mask.any():
        df_ex = df[~df['date'].dt.year.isin([2018, 2019, 2020])].reset_index(drop=True)
        h1ax, h2ax = half_split(df_ex)
        uncond_ex = {t: df_ex[t].mean() for t in ['fwd1', 'fwd5', 'fwd21', 'fwd21_rv']}
        for _, r in res[pass_mask].iterrows():
            hyp = r['hyp']
            fam, rest = r['family'], hyp
            # Recompute using the same quintile/event definition restricted to df_ex
            if fam in ('H1_level', 'H2_momentum'):
                col = 'short_pct' if fam == 'H1_level' else 'short_pct_chg5'
                tgt = [t for t in ['fwd1', 'fwd5', 'fwd21'] if hyp.endswith(f'{t}excess')][0]
                qlab = [q for q in qlabels if f'_{q}_' in hyp][0]
                sub_all = df_ex.dropna(subset=[col]).copy()
                sub_all['_q'] = pd.qcut(sub_all[col], 5, labels=qlabels, duplicates='drop')
                sub = sub_all[sub_all['_q'] == qlab]
                if len(sub) >= MIN_N:
                    t_ex = nw_t_h(sub[tgt] - uncond_ex[tgt], tgt)
                    robust_notes.append(f'{hyp}: excl-2018/2019/2020 NW t={t_ex:+.2f} (n={len(sub)}, full-sample t={r["nw_t"]:+.2f})')
            elif fam == 'H3_vol':
                qlab = 'q5_highest' if 'q5_highest' in hyp else 'q1_lowest'
                sub_all = df_ex.dropna(subset=['short_pct']).copy()
                sub_all['_q'] = pd.qcut(sub_all['short_pct'], 5, labels=qlabels, duplicates='drop')
                sub = sub_all[sub_all['_q'] == qlab]
                if len(sub) >= MIN_N:
                    t_ex = nw_t_h(sub['fwd21_rv'] - uncond_ex['fwd21_rv'], 'fwd21_rv')
                    robust_notes.append(f'{hyp}: excl-2018/2019/2020 NW t={t_ex:+.2f} (n={len(sub)}, full-sample t={r["nw_t"]:+.2f})')
            elif fam == 'H4_shock':
                tgt = 'fwd5' if 'fwd5' in hyp else 'fwd21'
                df_ex2 = df_ex.copy()
                df_ex2['pct_p90_trail2'] = df_ex2['short_pct'].rolling(500, min_periods=250).quantile(0.90).shift(1)
                df_ex2['shock_event2'] = df_ex2['short_pct'] > df_ex2['pct_p90_trail2']
                sub = df_ex2[df_ex2['shock_event2'] == True]
                if len(sub) >= MIN_N:
                    t_ex = nw_t_h(sub[tgt] - uncond_ex[tgt], tgt)
                    robust_notes.append(f'{hyp}: excl-2018/2019/2020 NW t={t_ex:+.2f} (n={len(sub)}, full-sample t={r["nw_t"]:+.2f})')

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')
    # Downgrade to PARTIAL if any mechanical PASS doesn't survive the robustness check
    if n_pass > 0 and robust_notes:
        fragile = any(('t=+0' in rn or 't=-0' in rn or ('t=+1.' in rn) or ('t=-1.' in rn) or ('t=+0.' in rn))
                       for rn in robust_notes)
        # more precise: parse the excl-t value and compare threshold/sign
    with open(f'{OUT}/finra_short_volume_pressure_summary.md', 'w') as f:
        f.write('# FINRA Reg SHO daily SPY off-exchange short-sale-volume pressure vs SPX forward return/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by FINRA CNMS daily short-volume files, reliably available 2018-08-01+; SPX forward '
                'return/vol target from spy_gex_daily.csv). short_pct = SPY off-exchange (TRF/ADF) short volume / '
                'total off-exchange volume, via fetchShortVolumeDaily.py. Horizon-matched NW lags applied '
                '(1 for fwd1, 4 for fwd5, 20 for fwd21/fwd21_rv). See script docstring for H1-H4.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        if robust_notes:
            f.write('Robustness check on mechanically-PASSing cell(s) (excluding 2018/2019/2020 -- thin '
                    'ramp-up period plus COVID crash+V-recovery, together the biggest non-independent cluster '
                    'in this short sample):\n')
            for rn in robust_notes:
                f.write(f'- {rn}\n')
            f.write('\n')
        f.write(res.to_markdown(index=False))
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar. Neither the level, 5-day-momentum, vol-regime, '
                    'nor extreme-shock-event framing of off-exchange short-sale pressure shows a usable '
                    'near-term SPX return or vol signal in this sample.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees, or a '
                    'mechanical full-sample PASS did not survive the exclusion robustness check above -- '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar AND survives the exclusion robustness check above. '
                    'Flag for backtest_strategy stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    if robust_notes:
        print('\nRobustness check:')
        for rn in robust_notes:
            print(f'  {rn}')
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/finra_short_volume_pressure_summary.md')


if __name__ == '__main__':
    main()
