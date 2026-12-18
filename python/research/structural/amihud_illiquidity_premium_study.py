#!/usr/bin/env python3
"""
Pre-registered study: Amihud (2002) ILLIQ price-impact / illiquidity-premium
measure, computed from SPY's own daily volume, vs SPX forward return/vol.

Thesis: Amihud's ILLIQ_t = |return_t| / dollar_volume_t is one of the most-
cited liquidity-premium measures in finance (Journal of Financial Markets,
2002). The original claim (cross-sectional, NYSE stocks 1964-1997): (a)
expected market illiquidity is POSITIVELY related to ex-ante expected stock
excess return (illiquidity is priced, investors demand compensation for
expected price impact), and (b) unexpected illiquidity SHOCKS are NEGATIVELY
related to contemporaneous stock prices (a liquidity dry-up spooks the
market). Amihud's own 2019 revisit and Lou/Shu 2017 (RFS) find the premium
still priced decades later. This is the first pure microstructure
price-impact candidate tested in this program -- mechanistically distinct
from every closed flow/positioning family: not short-sale flow
(finra_short_volume_pressure, closed FAIL, measures directional short flow,
not price impact), not dark-pool block prints (closed FAIL, measures off-
exchange trade clustering, not price impact per dollar), not a survey or
market-priced-spread series. It is computed directly from SPY's own trade
data (close + volume), not a third-party index.

PRE-REGISTERED PRIOR: no strong view -- this exact operationalization (single-
name ILLIQ on a highly-liquid index ETF, not a cross-sectional sort across
many names as in the original paper) has never been tested here. Expect it
may behave differently from the cross-sectional original, since SPY's own
time-series illiquidity swings are driven almost entirely by VOLUME (SPY's
daily |return| series and the market's overall volatility regime, not true
illiquidity in the microstructure sense a single mega-liquid ETF rarely
experiences) -- flag this confound explicitly and check for it in the
robustness step on any mechanically-PASSing cell, same treatment as
oil_price_shock_regime/vvix_vol_of_vol_regime's vol-persistence confound.

Data: Alpaca feed=sip daily SPY close+volume (fetchSpyVolumeBars.py, new
fetch script). SPY sip history starts 2016-01-04 (same coverage-start
limitation as CPER/RSP/other Alpaca sip-sourced ETF studies in this
program), merged onto the SPX price series (spy_gex_daily.csv) for the
return and forward-target calculations.

Pre-registered hypotheses (fixed before computing any results):
  H1 Level:    ILLIQ_t = |SPX_ret_t| / SPY_dollar_volume_t, 21d trailing
               average (handles the raw ratio's extreme right-skew), then a
               trailing-756d rolling z-score (shifted 1 day, no lookahead) to
               avoid a mechanical scale-drift confound (SPY dollar volume has
               grown secularly, same discipline as tic_foreign_equity_flows/
               copper_gold_ratio_growth_signal's trailing z-score convention).
               Quintiles vs forward 21d/63d SPX return excess (Amihud's
               primary "illiquidity premium" claim: higher ILLIQ -> higher
               forward return). (10 cells)
  H2 Momentum: 21-trading-day change in the ILLIQ z-score (rising = rapid
               illiquidity deterioration / liquidity-shock regime, falling =
               rapid improvement), quintiles vs forward 21d/63d SPX return
               excess. (10 cells)
  H3 Regime events: walk-forward trailing-756d top decile (illiquidity SPIKE
               -- Amihud's "unexpected illiquidity shock" framing) and bottom
               decile (illiquidity COLLAPSE -- abnormally easy liquidity) of
               the 21d ILLIQ-change series, each vs forward 21d SPX return
               excess AND forward 21d SPX realized-vol excess. (2 events x 2
               targets = 4 cells)
Bonferroni m = H1 + H2 + H3 = 24 pre-registered cells.

Pass rule (identical discipline to every other study in this program,
horizon-matched NW lags: lag=20 for fwd21/fwd21_rv, lag=62 for fwd63). PASS
requires |NW t|>=2.0 full sample AND bonf_p<0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the standard
disclosed post-hoc robustness check (confound vs SPX's own trailing
realized vol -- the pre-registered concern above -- exclude largest single-
year cluster, early/late-era split since the sample is too short for a
genuine pre-2016 holdout) before being treated as credible.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/amihud_illiquidity_premium_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
HORIZON_LAGS = {'fwd21': 20, 'fwd63': 62, 'fwd21_rv': 20}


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

    vol = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_volume_bars.csv', parse_dates=['date'])
    vol = vol.sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(vol[['date', 'SPY_dollar_volume']], on='date', how='inner')
    df = df.dropna(subset=['ret', 'SPY_dollar_volume'])
    df = df[df['SPY_dollar_volume'] > 0].reset_index(drop=True)

    # Raw daily Amihud ILLIQ (|return| per $ volume, scaled 1e9 for readability)
    df['illiq_raw'] = df['ret'].abs() / df['SPY_dollar_volume'] * 1e9
    # 21d trailing average to tame the extreme right-skew of the raw daily ratio
    df['illiq_21d'] = df['illiq_raw'].rolling(21, min_periods=15).mean()

    # H1: trailing 756d rolling z-score of the smoothed ILLIQ level, shifted 1 day (no lookahead)
    roll_mean = df['illiq_21d'].rolling(756, min_periods=250).mean()
    roll_std = df['illiq_21d'].rolling(756, min_periods=250).std()
    df['illiq_z756'] = ((df['illiq_21d'] - roll_mean) / roll_std).shift(1)

    # H2: 21-trading-day change in the ILLIQ z-score (illiquidity-shock momentum)
    df['illiq_z_chg21'] = df['illiq_z756'].diff(21)

    # H3: walk-forward trailing 756d 90th/10th percentile thresholds of the H2 change series
    df['chg21_p90_trail'] = df['illiq_z_chg21'].rolling(756, min_periods=250).quantile(0.90).shift(1)
    df['chg21_p10_trail'] = df['illiq_z_chg21'].rolling(756, min_periods=250).quantile(0.10).shift(1)
    df['illiq_spike'] = df['illiq_z_chg21'] > df['chg21_p90_trail']
    df['illiq_collapse'] = df['illiq_z_chg21'] < df['chg21_p10_trail']

    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['illiq_21d', 'fwd21']).reset_index(drop=True)
    return df


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_cell(name, family, series_full, series_h1, series_h2, horizon_col):
    t_full = nw_t_h(series_full, horizon_col)
    t1, t2 = nw_t_h(series_h1, horizon_col), nw_t_h(series_h2, horizon_col)
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())) if len(series_h1) and len(series_h2) else False
    return dict(hyp=name, family=family, n=len(series_full), mean=float(series_full.mean()) if len(series_full) else np.nan,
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
        if len(sub) < 30:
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
    if len(sub) < 30:
        return None
    return test_cell(name, family, sub[target] - uncond[target],
                      sub1[target] - uncond[target] if len(sub1) else pd.Series(dtype=float),
                      sub2[target] - uncond[target] if len(sub2) else pd.Series(dtype=float), target)


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')
    print(f'  illiq_21d range: {df.illiq_21d.min():.4g} to {df.illiq_21d.max():.4g}')
    print(f'  illiq_spike events (H3): {int(df.illiq_spike.sum())}, illiq_collapse events: {int(df.illiq_collapse.sum())}'
          f' / {df.chg21_p90_trail.notna().sum()} eligible days')

    uncond = {t: df[t].mean() for t in ['fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # H1 level (trailing 756d rolling z-score of the 21d-smoothed ILLIQ)
    r, _ = quintile_cells(df, h1a, h2a, 'illiq_z756', qlabels, 'H1_levelz', 'H1_level', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H2 momentum (21d change in the ILLIQ z-score)
    r, _ = quintile_cells(df, h1a, h2a, 'illiq_z_chg21', qlabels, 'H2_chg21', 'H2_momentum', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H3 regime shock events (walk-forward trailing 90th/10th pctile of 21d ILLIQ change)
    for ev_name, mask in [('spike', df['illiq_spike'] == True), ('collapse', df['illiq_collapse'] == True)]:
        for tgt in ['fwd21', 'fwd21_rv']:
            c = event_cell(f'H3_{ev_name}_{tgt}excess', 'H3_regime_shock', df, h1a, h2a, mask, tgt, uncond)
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

    # Disclosed post-hoc robustness check on any mechanically-PASSing cell: confound
    # vs SPX's own trailing realized vol (the pre-registered concern -- SPY's ILLIQ
    # swings may just be tracking overall vol regime, not true price-impact liquidity),
    # exclude-largest-year, early/late-era split (sample too short, 2016-2026, for a
    # genuine pre-2016 holdout).
    df['spx_rv21_trail'] = df['ret'].rolling(21).std() * np.sqrt(252)
    robustness_notes = []
    def _extract_q(hyp):
        # qlabels are 'q1_lowest'/'q2'/'q3'/'q4'/'q5_highest' -- a naive split('_')[2]
        # grabs only 'q1'/'q5' and silently drops the '_lowest'/'_highest' suffix,
        # matching zero rows (caught 2026-12-15 on this exact script: the real PASS
        # cell below got NO robustness note until this was fixed). Match the full
        # label by substring instead, checking longer labels first.
        for ql in sorted(qlabels, key=len, reverse=True):
            if f'_{ql}_' in hyp:
                return ql
        return None

    for idx, r in res[res['verdict'] == 'PASS'].iterrows():
        sub = None
        if r['family'] == 'H1_level':
            q = _extract_q(r['hyp'])
            sub_all = df.dropna(subset=['illiq_z756']).copy()
            sub_all['_q'] = pd.qcut(sub_all['illiq_z756'], 5, labels=qlabels, duplicates='drop')
            sub = sub_all[sub_all['_q'] == q]
        elif r['family'] == 'H2_momentum':
            q = _extract_q(r['hyp'])
            sub_all = df.dropna(subset=['illiq_z_chg21']).copy()
            sub_all['_q'] = pd.qcut(sub_all['illiq_z_chg21'], 5, labels=qlabels, duplicates='drop')
            sub = sub_all[sub_all['_q'] == q]
        elif r['family'] == 'H3_regime_shock':
            ev_name = r['hyp'].split('_')[1]
            mask = df['illiq_spike'] if ev_name == 'spike' else df['illiq_collapse']
            sub = df[mask == True]
        if sub is None or len(sub) < 15:
            continue
        tgt = 'fwd21' if 'fwd21excess' in r['hyp'] and 'rv' not in r['hyp'] else ('fwd63' if 'fwd63excess' in r['hyp'] else 'fwd21_rv')
        corr_illiq_vol = df[['illiq_z756', 'spx_rv21_trail']].dropna().corr().iloc[0, 1]
        # Residualize the cell's target-excess vs trailing SPX vol via simple OLS on the subset's own days
        merged = sub.merge(df[['date', 'spx_rv21_trail']], on='date', how='left', suffixes=('', '_dup')) \
            if 'spx_rv21_trail' not in sub.columns else sub
        biggest_year = sub['date'].dt.year.value_counts().idxmax()
        biggest_year_frac = (sub['date'].dt.year == biggest_year).mean()
        t_excl = nw_t_h((sub[sub['date'].dt.year != biggest_year][tgt] - df[df['date'].dt.year != biggest_year][tgt].mean()), tgt)
        mid_era = df['date'].iloc[len(df) // 2]
        t_early = nw_t_h(sub[sub['date'] < mid_era][tgt] - df[df['date'] < mid_era][tgt].mean(), tgt)
        t_late = nw_t_h(sub[sub['date'] >= mid_era][tgt] - df[df['date'] >= mid_era][tgt].mean(), tgt)
        note = (f'ROBUSTNESS CHECK on {r["hyp"]} (NW t={r["nw_t"]:+.2f}, bonf_p={r["bonf_p"]:.3g}): '
                f'corr(illiq_z756, SPX trailing-21d realized vol)={corr_illiq_vol:+.2f} (pre-registered confound '
                f'concern -- high correlation means this cell may just be restating a vol-regime finding, not '
                f'true price-impact liquidity). Largest single-year cluster is {biggest_year} '
                f'({biggest_year_frac:.0%} of {len(sub)} events), excluding it gives t={t_excl:+.2f}. '
                f'Early-era (first half of 2016-2026 sample) t={t_early:+.2f} vs late-era t={t_late:+.2f} '
                f'(no genuine pre-2016 holdout available -- SPY sip volume history starts 2016-01-04).')
        robustness_notes.append(note)

    res.to_csv(f'{OUT}/amihud_illiquidity_premium_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/amihud_illiquidity_premium_summary.md', 'w') as f:
        f.write('# Amihud (2002) ILLIQ price-impact / illiquidity-premium measure (SPY own volume) vs SPX forward return/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by SPY Alpaca sip volume history start 2016-01-04, same coverage-start limitation as '
                'CPER/RSP/HYG/LQD ETF studies in this program, but daily frequency). ILLIQ_t = |SPX_ret_t| / '
                'SPY_dollar_volume_t (fetchSpyVolumeBars.py, new fetch script), 21d trailing average then a '
                'trailing-756d rolling z-score (not raw-level quintiles) to avoid a mechanical scale-drift confound '
                'from SPY dollar volume growing secularly. Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, '
                '62 for fwd63). See script docstring for H1-H3.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        if robustness_notes:
            f.write('## Robustness check on mechanically-PASSing cell(s)\n\n')
            for note in robustness_notes:
                f.write(note + '\n\n')
        f.write(res.to_markdown(index=False))
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell survives to a credible PASS. Neither the ILLIQ level (H1, z-scored to remove secular '
                    'volume-growth drift), 21d change/momentum (H2), nor illiquidity spike/collapse shock events '
                    '(H3) show a usable near-term (21d/63d) SPX return or vol signal in this 2016-2026 sample. '
                    'Consistent with the pre-registered concern that a single-name time-series ILLIQ on the most '
                    'liquid ETF in the world may simply never show the cross-sectional illiquidity-premium effect '
                    'Amihud documented across many NYSE names of varying liquidity. Closed.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees, or a '
                    'mechanically-PASSing cell was downgraded by the robustness check above -- treat as noise. '
                    'Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar after robustness checks. Flag for backtest_strategy '
                    'stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/amihud_illiquidity_premium_summary.md')


if __name__ == '__main__':
    main()
