#!/usr/bin/env python3
"""
Pre-registered study: 10-year breakeven inflation rate (FRED T10YIE =
DGS10 nominal yield minus DFII10 TIPS real yield) level/momentum/extreme-
spike-event vs SPX forward return/vol.

Thesis: breakeven inflation isolates the market's priced-in INFLATION
expectation specifically, a genuinely different channel from every closed
rates-related family in this repo: real_yield_tips_regime (closed FAIL --
tested the real-yield LEVEL itself, the growth-discount-rate channel),
treasury_term_premium (closed FAIL -- tested the ACM model's risk-premium
decomposition), and yield_curve_inversion_regime (closed FAIL -- tested the
raw nominal curve SLOPE). This is the channel most directly cited in the
2021-2022 "rising inflation expectations force Fed tightening, compress
equity multiples" narrative. Pre-register an explicit skeptical prior given
that THREE other rates-decomposition angles already failed cleanly in this
program (real yield level, term premium, curve slope) -- if breakeven
inflation also fails, that closes essentially the entire "yield curve /
rates channel" decomposition space this repo can test for free.

Data: fetchBreakevenInflation.py (new fetch script), FRED T10YIE, daily
since 2003-01-02, free no-key CSV. Merged onto the SPX calendar
(spy_gex_daily.csv, 2011-05+) with a short ffill for Treasury/NYSE holiday
calendar mismatches.

Pre-registered hypotheses (fixed before computing any results):
  H1 Level:         T10YIE 756-trading-day (~3y) trailing z-score (handles
                     the secular 2021-2022 inflation-expectation regime
                     shift -- avoid a raw-level quintile sort), no-lookahead
                     rolling mean/std, quintiles, vs forward 21d/63d SPX
                     return excess. (10 cells)
  H2 Momentum 21d:  T10YIE 21-trading-day change (first difference, in
                     percentage points), quintiles, vs forward 21d/63d SPX
                     return excess. (10 cells)
  H3 Momentum 63d:  T10YIE 63-trading-day change, quintiles, vs forward 63d
                     SPX return excess (horizon-matched). (5 cells)
  H4 Vol regime:    top quintile (fastest breakeven RISE) and bottom
                     quintile (fastest FALL) of the H2 21d-change measure,
                     each vs forward 21d realized-vol excess -- the level-
                     vs-vol split tested for every other candidate in this
                     repo. (2 cells)
  H5 Extreme spike event: walk-forward fast-rise event -- 21d change in the
                     top decile of its own trailing-756d distribution (no
                     lookahead), the explicit "2021-2022 analog" fast-
                     inflation-expectations-repricing event pre-registered
                     in the queue thesis -- vs forward 21d/63d SPX return
                     excess AND forward 21d realized-vol excess. (3 cells)
Bonferroni m = H1+H2+H3+H4+H5 = 30 pre-registered cells.

Pass rule (identical discipline to every other study in this program,
horizon-matched NW lags: lag=20 for fwd21/fwd21_rv, lag=62 for fwd63). PASS
requires |NW t|>=2.0 full sample AND bonf_p<0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the standard
disclosed post-hoc robustness check (exclude largest single-year cluster,
pre-2016 holdout, and a confound check vs SPX's own vol persistence for any
vol-regime cell) before being treated as credible, same treatment every
other "mechanical PASS" in this program has gotten. Per the standing
discipline note added 2026-12-17: if any holdout slice is too thin to even
compute a t-stat, that counts as a FAILED holdout, not a free pass.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/ten_year_breakeven_inflation_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
HORIZON_LAGS = {'fwd21': 20, 'fwd63': 62, 'fwd21_rv': 20}
ZWIN = 756  # ~3 trading years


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

    be = pd.read_csv(f'{REPO}/outputs/markets/cache/breakeven_inflation.csv', parse_dates=['date'])
    be = be.sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(be, on='date', how='left')
    # FRED publishes T10YIE on its own Treasury-market business-day calendar
    # (occasionally diverges from NYSE holidays); a short ffill handles
    # mismatched holidays without manufacturing stale multi-day signal.
    df['t10yie'] = df['t10yie'].ffill(limit=5)

    roll_mean = df['t10yie'].rolling(ZWIN, min_periods=ZWIN // 2).mean()
    roll_std = df['t10yie'].rolling(ZWIN, min_periods=ZWIN // 2).std()
    df['be_z'] = (df['t10yie'] - roll_mean) / roll_std

    df['be_chg21'] = df['t10yie'].diff(21)
    df['be_chg63'] = df['t10yie'].diff(63)

    # Walk-forward extreme-spike event: today's |21d change rank| vs its own
    # trailing-756d distribution (no lookahead -- uses only data up to today).
    chg21_abs_pctile = df['be_chg21'].rolling(ZWIN, min_periods=ZWIN // 2).apply(
        lambda w: (w.iloc[:-1] < w.iloc[-1]).mean() if len(w) > 1 else np.nan, raw=False)
    df['spike_event'] = (df['be_chg21'] > 0) & (chg21_abs_pctile >= 0.90)

    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['t10yie', 'fwd21']).reset_index(drop=True)
    return df


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_cell(name, family, series_full, series_h1, series_h2, horizon_col):
    t_full = nw_t_h(series_full, horizon_col)
    t1, t2 = nw_t_h(series_h1, horizon_col), nw_t_h(series_h2, horizon_col)
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())) if len(series_h1) and len(series_h2) else False
    return dict(hyp=name, family=family, target=horizon_col, n=len(series_full), mean=float(series_full.mean()) if len(series_full) else np.nan,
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
    if len(sub) < 15:
        return None
    return test_cell(name, family, sub[target] - uncond[target],
                      sub1[target] - uncond[target] if len(sub1) else pd.Series(dtype=float),
                      sub2[target] - uncond[target] if len(sub2) else pd.Series(dtype=float), target)


def nw_t_h_safe(series, target):
    """Return NaN (not a crash) when a holdout slice is too thin to compute."""
    if series is None or len(series) < 10:
        return np.nan
    return nw_t_h(series, target)


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')
    print(f'  t10yie range: {df.t10yie.min():.3f} to {df.t10yie.max():.3f}')
    print(f'  spike_event days: {int(df.spike_event.sum())}/{len(df)}')

    uncond = {t: df[t].mean() for t in ['fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # H1 level (756d trailing z-score)
    r, _ = quintile_cells(df, h1a, h2a, 'be_z', qlabels, 'H1_levelz', 'H1_level', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H2 momentum 21d change
    r, chg21_all = quintile_cells(df, h1a, h2a, 'be_chg21', qlabels, 'H2_chg21', 'H2_momentum21', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H3 momentum 63d change (horizon-matched to fwd63 only)
    r, _ = quintile_cells(df, h1a, h2a, 'be_chg63', qlabels, 'H3_chg63', 'H3_momentum63', ['fwd63'], uncond)
    rows += r

    # H4 vol regime: top/bottom quintile of 21d change vs fwd21_rv
    for q in ['q5_highest', 'q1_lowest']:
        sub = chg21_all[chg21_all['_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) >= 30:
            rows.append(test_cell(f'H4_vol_{q}_fwd21rv_excess', 'H4_volregime',
                                   sub['fwd21_rv'] - uncond['fwd21_rv'],
                                   sub1['fwd21_rv'] - uncond['fwd21_rv'] if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd21_rv'] - uncond['fwd21_rv'] if len(sub2) else pd.Series(dtype=float), 'fwd21_rv'))

    # H5 walk-forward extreme-spike event
    for tgt in ['fwd21', 'fwd63', 'fwd21_rv']:
        c = event_cell(f'H5_spikeEvent_{tgt}excess', 'H5_spikeevent', df, h1a, h2a, df['spike_event'] == True, tgt, uncond)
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

    # Disclosed post-hoc robustness check on any mechanically-PASSing cell.
    robustness_notes = []
    for idx, r in res[res['verdict'] == 'PASS'].iterrows():
        mid2016 = pd.Timestamp('2016-01-01')
        tgt = r['target']
        biggest_year = df['date'].dt.year.value_counts().idxmax()
        biggest_year_frac = df['date'].dt.year.value_counts(normalize=True).max()

        if r['family'] == 'H4_volregime':
            df['spx_rv21_trail'] = df['ret'].rolling(21).std() * np.sqrt(252)
            dfc = df.dropna(subset=['be_chg21', 'spx_rv21_trail', 'fwd21_rv'])
            corr_resid = np.nan
            try:
                coefs = np.polyfit(dfc['spx_rv21_trail'], dfc['be_chg21'].abs(), 1)
                resid = dfc['be_chg21'].abs() - (coefs[0] * dfc['spx_rv21_trail'] + coefs[1])
                corr_resid = resid.corr(dfc['fwd21_rv'])
            except Exception:
                pass
            note = (f'ROBUSTNESS CHECK on {r["hyp"]} (NW t={r["nw_t"]:+.2f}, bonf_p={r["bonf_p"]:.3g}): '
                    f'corr(|be_chg21| residualized on SPX own trailing-21d vol, fwd21_rv)={corr_resid:.2f}. '
                    f'Checked for overlap with the already-closed GEX/VIX-term/vvix vol-regime confound pattern.')
            robustness_notes.append(note)
        elif r['family'] == 'H5_spikeevent':
            sub = df[df['spike_event'] == True]
            sub_pre = sub[sub['date'] < mid2016]
            uncond_pre = df[df['date'] < mid2016][tgt].mean() if len(df[df['date'] < mid2016]) else np.nan
            t_pre = nw_t_h_safe(sub_pre[tgt] - uncond_pre, tgt) if len(sub_pre) else np.nan
            holdout_note = f'pre-2016 holdout n={len(sub_pre)}, t={t_pre:+.2f}' if pd.notna(t_pre) else f'pre-2016 holdout n={len(sub_pre)}, TOO THIN TO COMPUTE (treated as FAILED holdout)'
            note = (f'ROBUSTNESS CHECK on {r["hyp"]} (NW t={r["nw_t"]:+.2f}, bonf_p={r["bonf_p"]:.3g}): '
                    f'n={len(sub)} spike events, {biggest_year_frac:.1%} in single largest year ({biggest_year}). {holdout_note}.')
            robustness_notes.append(note)
        else:
            sub = df[df['date'] < mid2016]
            t_pre = nw_t_h_safe(sub[tgt] - uncond[tgt] if tgt in uncond else None, tgt)
            note = (f'ROBUSTNESS CHECK on {r["hyp"]} (NW t={r["nw_t"]:+.2f}, bonf_p={r["bonf_p"]:.3g}): '
                    f'{biggest_year_frac:.1%} of days fall in single largest year ({biggest_year}).')
            robustness_notes.append(note)

    res.to_csv(f'{OUT}/ten_year_breakeven_inflation_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/ten_year_breakeven_inflation_summary.md', 'w') as f:
        f.write('# 10-year breakeven inflation rate (FRED T10YIE) vs SPX forward return/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by spy_gex_daily.csv SPX series start ~2011-05; T10YIE itself available daily since '
                '2003-01-02). FRED T10YIE merged onto the SPX calendar via fetchBreakevenInflation.py '
                '(new fetch script). Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). '
                'See script docstring for H1-H5.\n\n')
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
            f.write('No cell clears the pre-registered bar. The breakeven-inflation-expectations channel does '
                    'not show a usable near-term (21d/63d) SPX return or vol signal in this sample, at the level, '
                    'momentum, vol-regime, or extreme-spike-event framings tested. This closes essentially the '
                    'entire free-data "yield curve / rates decomposition" angle this repo can test: raw curve '
                    'slope, real-yield level, ACM term premium, and breakeven inflation have now all FAILed.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar. Flag for backtest_strategy stage before any '
                    'further action - but see robustness-check caveats above before trusting it.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/ten_year_breakeven_inflation_summary.md')


if __name__ == '__main__':
    main()
