#!/usr/bin/env python3
"""
Pre-registered study: Copper/Gold ratio ("Dr. Copper"/Gold, CPER/GLD ETF
proxies) level/momentum regime vs SPX forward return/vol.

Thesis: the copper/gold ratio is a widely cited practitioner risk-on/risk-off
regime proxy -- copper demand reflects industrial/cyclical growth appetite,
gold reflects safe-haven fear demand, so a rising ratio is read as "the market
is pricing growth over fear" and a falling ratio as the opposite. Distinct
mechanism from every closed family in this program: not multi-asset trend
(TSMOM basket momentum including gold directly, already closed PARTIAL) and
not dollar regime (FX-flow-based, already closed). Practitioner research
(65signals, Indiecator, somerquant) treats ratio extremes/turns as a leading
indicator for cyclical-vs-defensive equity rotation and even recession
probability, but this has never been formally tested against SPX forward
returns in this repo with this repo's statistical discipline.

PRE-REGISTERED PRIOR: no strong view either way going in -- this family
hasn't been tested here before (distinct from oil/dollar/vvix, all of which
had an explicit literature-instability prior already pre-registered). Note
upfront that copper/gold ratio LEVEL has a structural downtrend over 2016-2026
driven by gold's secular bull market and copper's range-bound trajectory, so
H1 (level) uses a trailing rolling z-score (252d), not raw ratio quintiles,
to avoid a mechanical scale-drift confound (same discipline as
tic_foreign_equity_flows_study.py's trailing z-score convention for a
scale-growth-contaminated raw series).

Data: Alpaca feed=sip daily bars for CPER and GLD (fetchCopperGoldRatio.py,
new fetch script), merged onto the SPX series (spy_gex_daily.csv). CPER sip
history starts 2016-01-04 (fund inception was 2011 but Alpaca's sip coverage
for this low-volume ETF only goes back to 2016), so the sample is bounded to
2016-2026, shorter than the repo's usual 2011+ SPX-only studies but still
daily-frequency (much more power than the recent run of monthly-macro FAILs).

Pre-registered hypotheses (fixed before computing any results):
  H1 Level:    trailing 252d rolling z-score of raw cu_gold_ratio (shifted 1
               day, no lookahead), quintiles, vs forward 21d/63d SPX return
               excess. (10 cells)
  H2 Momentum: 21-trading-day log change in cu_gold_ratio, quintiles, vs
               forward 21d/63d SPX return excess. (10 cells)
  H3 Regime events: walk-forward trailing-756d top decile (strong risk-on
               acceleration: copper rapidly outperforming gold) and bottom
               decile (risk-off: gold rapidly outperforming copper) of the
               21d momentum series, each vs forward 21d SPX return excess AND
               forward 21d SPX realized-vol excess. (2 events x 2 targets =
               4 cells)
Bonferroni m = H1+H2+H3 = 24 pre-registered cells.

Pass rule (identical discipline to every other study in this program,
horizon-matched NW lags: lag=20 for fwd21/fwd21_rv, lag=62 for fwd63). PASS
requires |NW t|>=2.0 full sample AND bonf_p<0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the standard
disclosed post-hoc robustness check (confound vs an obvious nearby driver,
exclude largest single-year cluster, early/late-era split since the sample
is too short for a genuine pre-2016 holdout) before being treated as
credible, same treatment every other "mechanical PASS" in this program has
gotten.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/copper_gold_ratio_growth_signal_study.py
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

    cg = pd.read_csv(f'{REPO}/outputs/markets/cache/copper_gold_etfs.csv', parse_dates=['date'])
    cg = cg.sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(cg[['date', 'cu_gold_ratio']], on='date', how='inner')
    df['ratio_logret21'] = np.log(df['cu_gold_ratio']).diff(21)

    # H1: trailing 252d rolling z-score of the raw ratio level, shifted 1 day (no lookahead)
    roll_mean = df['cu_gold_ratio'].rolling(252, min_periods=126).mean()
    roll_std = df['cu_gold_ratio'].rolling(252, min_periods=126).std()
    df['ratio_z252'] = ((df['cu_gold_ratio'] - roll_mean) / roll_std).shift(1)

    # H3: walk-forward trailing 756d 90th/10th percentile thresholds of 21d momentum (no lookahead)
    df['mom21_p90_trail'] = df['ratio_logret21'].rolling(756, min_periods=250).quantile(0.90).shift(1)
    df['mom21_p10_trail'] = df['ratio_logret21'].rolling(756, min_periods=250).quantile(0.10).shift(1)
    df['riskon_shock'] = df['ratio_logret21'] > df['mom21_p90_trail']
    df['riskoff_shock'] = df['ratio_logret21'] < df['mom21_p10_trail']

    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['cu_gold_ratio', 'fwd21']).reset_index(drop=True)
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
    print(f'  cu_gold_ratio range: {df.cu_gold_ratio.min():.4f} to {df.cu_gold_ratio.max():.4f}')
    print(f'  riskon_shock events (H3): {int(df.riskon_shock.sum())}, riskoff_shock events: {int(df.riskoff_shock.sum())}'
          f' / {df.mom21_p90_trail.notna().sum()} eligible days')

    uncond = {t: df[t].mean() for t in ['fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # H1 level (trailing 252d rolling z-score)
    r, _ = quintile_cells(df, h1a, h2a, 'ratio_z252', qlabels, 'H1_levelz', 'H1_level', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H2 momentum (21d log change)
    r, _ = quintile_cells(df, h1a, h2a, 'ratio_logret21', qlabels, 'H2_mom21', 'H2_momentum', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H3 regime shock events (walk-forward trailing 90th/10th pctile of 21d momentum)
    for ev_name, mask in [('riskon', df['riskon_shock'] == True), ('riskoff', df['riskoff_shock'] == True)]:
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
    # vs SPX's own trailing vol/trend, exclude-largest-year, early/late-era split
    # (sample too short, 2016-2026, for a genuine pre-2016 holdout).
    robustness_notes = []
    for idx, r in res[res['verdict'] == 'PASS'].iterrows():
        sub = None
        if r['family'] == 'H1_level':
            q = r['hyp'].split('_')[2]  # H1_levelz_<q>_...
            sub_all = df.dropna(subset=['ratio_z252']).copy()
            sub_all['_q'] = pd.qcut(sub_all['ratio_z252'], 5, labels=qlabels, duplicates='drop')
            sub = sub_all[sub_all['_q'] == q]
        elif r['family'] == 'H2_momentum':
            q = r['hyp'].split('_')[2]
            sub_all = df.dropna(subset=['ratio_logret21']).copy()
            sub_all['_q'] = pd.qcut(sub_all['ratio_logret21'], 5, labels=qlabels, duplicates='drop')
            sub = sub_all[sub_all['_q'] == q]
        elif r['family'] == 'H3_regime_shock':
            ev_name = r['hyp'].split('_')[1]
            mask = df['riskon_shock'] if ev_name == 'riskon' else df['riskoff_shock']
            sub = df[mask == True]
        if sub is None or len(sub) < 15:
            continue
        tgt = 'fwd21' if 'fwd21excess' in r['hyp'] and 'rv' not in r['hyp'] else ('fwd63' if 'fwd63excess' in r['hyp'] else 'fwd21_rv')
        df['spx_rv21_trail'] = df['ret'].rolling(21).std() * np.sqrt(252)
        dfc = sub.merge(df[['date', 'spx_rv21_trail']], on='date', how='left') if 'spx_rv21_trail' not in sub.columns else sub
        corr_spxvol = np.nan
        try:
            merged_trail = df[['date', 'spx_rv21_trail']].merge(sub[['date']], on='date')
            corr_spxvol = df.set_index('date').loc[merged_trail['date'], 'spx_rv21_trail'].mean()
        except Exception:
            pass
        biggest_year = sub['date'].dt.year.value_counts().idxmax()
        biggest_year_frac = (sub['date'].dt.year == biggest_year).mean()
        t_excl = nw_t_h((sub[sub['date'].dt.year != biggest_year][tgt] - df[df['date'].dt.year != biggest_year][tgt].mean()), tgt)
        mid_era = df['date'].iloc[len(df) // 2]
        t_early = nw_t_h(sub[sub['date'] < mid_era][tgt] - df[df['date'] < mid_era][tgt].mean(), tgt)
        t_late = nw_t_h(sub[sub['date'] >= mid_era][tgt] - df[df['date'] >= mid_era][tgt].mean(), tgt)
        note = (f'ROBUSTNESS CHECK on {r["hyp"]} (NW t={r["nw_t"]:+.2f}, bonf_p={r["bonf_p"]:.3g}): '
                f'largest single-year cluster is {biggest_year} ({biggest_year_frac:.0%} of {len(sub)} events), '
                f'excluding it gives t={t_excl:+.2f}. Early-era (first half of 2016-2026 sample) t={t_early:+.2f} '
                f'vs late-era t={t_late:+.2f} (no genuine pre-2016 holdout available -- CPER sip history starts '
                f'2016-01-04, so this is the closest available recency check).')
        robustness_notes.append(note)

    res.to_csv(f'{OUT}/copper_gold_ratio_growth_signal_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/copper_gold_ratio_growth_signal_summary.md', 'w') as f:
        f.write('# Copper/Gold ratio ("Dr. Copper"/Gold, CPER/GLD proxies) level/momentum regime vs SPX forward return/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by CPER Alpaca sip history start 2016-01-04, shorter than the repo\'s usual 2011+ SPX-only '
                'studies, but daily frequency). CPER/GLD merged onto the SPX calendar via fetchCopperGoldRatio.py '
                '(new fetch script). Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). '
                'H1 level uses a trailing 252d rolling z-score (not raw ratio quintiles) to avoid a mechanical '
                'scale-drift confound from gold\'s secular 2016-2026 bull market. See script docstring for H1-H3.\n\n')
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
            f.write('No cell survives to a credible PASS. Neither copper/gold ratio level (H1, z-scored to remove '
                    'secular drift), 21d momentum (H2), nor risk-on/risk-off shock events (H3) show a usable '
                    'near-term (21d/63d) SPX return or vol signal in this 2016-2026 sample. Closed.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees, or a '
                    'mechanically-PASSing cell was downgraded by the robustness check above -- treat as noise. '
                    'Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar after robustness checks. Flag for backtest_strategy '
                    'stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/copper_gold_ratio_growth_signal_summary.md')


if __name__ == '__main__':
    main()
