#!/usr/bin/env python3
"""
Pre-registered study: Chicago Fed National Financial Conditions Index (NFCI)
+ 3 subindices (Leverage, Credit, Risk) vs SPX forward return/vol.

Thesis: NFCI is a weekly, broad composite of ~105 indicators spanning money
markets, debt/equity markets, and traditional+shadow banking leverage - a
systemic financial-stress regime signal. Distinct from every closed family:
broader/more composite than repo_funding_stress (SOFR-specific, closed),
credit_equity_leadership (HYG/LQD price ratio only, closed), and EPU/ADS
(survey/activity-based, not financial-plumbing-based, both closed). The
3 subindices (Leverage, Credit, Risk) give additional distinct cuts at the
same weekly release that the headline index alone wouldn't test.
Weekly frequency (vs the recent run of monthly-macro FAILs: margin debt,
consumer sentiment, ERP) gives meaningfully more statistical power -
pre-registered as the reason this family is worth testing despite the
crowded liquidity/financial-stress space.

No-lookahead handling: NFCI for week ending Friday is released the following
Thursday (6 calendar days) per the Chicago Fed's own release calendar -
fetchNfci.py computes release_date = week_end_date + 6 days, and that is the
date used to forward-fill the weekly series onto the SPX daily calendar
(merge_asof backward on release_date).

Pre-registered hypotheses (fixed before computing any results):
  H1 Level (headline NFCI):        level quintiles vs fwd21/fwd63 SPX return
                                    excess. (10 cells)
  H2 Level (3 subindices):         Leverage/Credit/Risk level quintiles vs
                                    fwd21 SPX return excess only (to limit
                                    multiplicity - the headline gets the full
                                    fwd21+fwd63 treatment in H1, subindices
                                    get a single horizon each). (15 cells)
  H3 Momentum (headline, 21d chg): quintiles of 21-trading-day first-
                                    difference in NFCI vs fwd21 return excess
                                    -- tests whether RAPIDLY TIGHTENING/EASING
                                    conditions matter, not just level. (5 cells)
  H4 Vol regime:                   top-quintile (tightest conditions, headline
                                    level) and bottom-quintile (loosest) vs
                                    fwd21 realized-vol excess -- the level-vs-
                                    vol split tested for every other candidate
                                    in this repo. (2 cells)
  H5 Extreme stress event:         headline NFCI above its own walk-forward
                                    trailing 500-day 90th percentile (acute
                                    stress episode, e.g. 2020, 2008-style)
                                    vs fwd21/fwd63 return excess and fwd21 rv
                                    excess. (3 cells)
Bonferroni m = H1+H2+H3+H4+H5 = 10+15+5+2+3 = 35 pre-registered cells.

Pass rule (identical discipline to every other study in this program).
Horizon-matched NW lags: lag=20 for fwd21/fwd21_rv, lag=62 for fwd63 (signal
itself is merged onto the daily SPX calendar via forward-fill, so the
day-count NW rule applies per PRIOR_FINDINGS.md's standing discipline note -
this is NOT a native-frequency-matched case like the quarterly buyback study,
because the TARGET (forward SPX return) is sampled daily regardless of how
often the underlying NFCI print updates). PASS requires |NW t|>=2.0 full
sample AND bonf_p<0.10 AND both-halves sign agreement. PARTIAL = clears
|t|>=2.0 but fails Bonferroni or one half disagrees. FAIL otherwise. Any
mechanically-PASSing cell gets the standard disclosed post-hoc robustness
check (exclude largest single-year cluster, pre-2016 holdout) before being
treated as credible.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/chicago_fed_nfci_financial_conditions_study.py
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

    nfci = pd.read_csv(f'{REPO}/outputs/markets/cache/nfci.csv', parse_dates=['week_end_date', 'release_date'])
    nfci = nfci.sort_values('release_date').drop_duplicates('release_date').reset_index(drop=True)
    nfci = nfci.dropna(subset=['nfci'])

    df = pd.merge_asof(spx, nfci[['release_date', 'nfci', 'nfci_leverage', 'nfci_credit', 'nfci_risk']],
                        left_on='date', right_on='release_date', direction='backward')
    # guard against the merge_asof lookahead-snap bug (PRIOR_FINDINGS.md note):
    # drop any row where release_date is NaT or AFTER the SPX date (shouldn't happen with
    # direction='backward' but asserted explicitly per the discipline note), and require the
    # NFCI series to actually have started by this date (no snapping to an out-of-range match).
    df = df[df['release_date'].notna() & (df['release_date'] <= df['date'])].reset_index(drop=True)

    df['nfci_chg21'] = df['nfci'].diff(21)

    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    # walk-forward trailing 500d 90th-percentile threshold for the H5 shock event (no lookahead)
    df['nfci_p90_trail'] = df['nfci'].rolling(500, min_periods=250).quantile(0.90).shift(1)
    df['stress_event'] = df['nfci'] > df['nfci_p90_trail']

    df = df.dropna(subset=['nfci', 'fwd21']).reset_index(drop=True)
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
    print(f'  nfci range: {df.nfci.min():.2f} to {df.nfci.max():.2f}')
    print(f'  stress events (H5): {int(df.stress_event.sum())}/{df.nfci_p90_trail.notna().sum()} eligible days')

    uncond = {t: df[t].mean() for t in ['fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # H1 headline level, fwd21 + fwd63
    r, nfci_q = quintile_cells(df, h1a, h2a, 'nfci', qlabels, 'H1_level', 'H1_level', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H2 subindex levels, fwd21 only
    for col, label in [('nfci_leverage', 'H2_leverage'), ('nfci_credit', 'H2_credit'), ('nfci_risk', 'H2_risk')]:
        r, _ = quintile_cells(df, h1a, h2a, col, qlabels, label, 'H2_subindex', ['fwd21'], uncond)
        rows += r

    # H3 momentum (21d change in headline), fwd21 only
    r, chg_q = quintile_cells(df, h1a, h2a, 'nfci_chg21', qlabels, 'H3_chg21', 'H3_momentum', ['fwd21'], uncond)
    rows += r

    # H4 vol regime: top quintile (tightest/most stressed) and bottom quintile (loosest) vs fwd21_rv
    for q in ['q5_highest', 'q1_lowest']:
        sub = nfci_q[nfci_q['_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) >= 30:
            rows.append(test_cell(f'H4_vol_{q}_fwd21rv_excess', 'H4_vol',
                                   sub['fwd21_rv'] - uncond['fwd21_rv'],
                                   sub1['fwd21_rv'] - uncond['fwd21_rv'] if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd21_rv'] - uncond['fwd21_rv'] if len(sub2) else pd.Series(dtype=float), 'fwd21_rv'))

    # H5 extreme stress event (walk-forward trailing 90th pctile)
    for tgt in ['fwd21', 'fwd63', 'fwd21_rv']:
        c = event_cell(f'H5_stress_event_{tgt}excess', 'H5_stress', df, h1a, h2a, df['stress_event'] == True, tgt, uncond)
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

    # --- post-hoc robustness check on any mechanically-PASSing cell, per PRIOR_FINDINGS.md's
    # standing discipline (dollar_regime_fx, ads_business_conditions, vvix_vol_of_vol, etc all
    # got this before being treated as credible): exclude largest single-year cluster of event
    # days, and check a pre-2016 holdout window.
    robustness_notes = []
    downgrades = {}
    event_masks = {
        'H4_vol_q1_lowest_fwd21rv_excess': (nfci_q[nfci_q['_q'] == 'q1_lowest'], 'fwd21_rv'),
        'H4_vol_q5_highest_fwd21rv_excess': (nfci_q[nfci_q['_q'] == 'q5_highest'], 'fwd21_rv'),
        'H5_stress_event_fwd21excess': (df[df['stress_event'] == True], 'fwd21'),
        'H5_stress_event_fwd63excess': (df[df['stress_event'] == True], 'fwd63'),
        'H5_stress_event_fwd21_rvexcess': (df[df['stress_event'] == True], 'fwd21_rv'),
    }
    for _, rrow in res[res['verdict'] == 'PASS'].iterrows():
        hyp = rrow['hyp']
        if hyp not in event_masks:
            continue
        sub, tgt = event_masks[hyp]
        sub = sub.copy()
        sub['year'] = sub['date'].dt.year
        biggest_year = sub['year'].value_counts().idxmax()
        biggest_year_frac = sub['year'].value_counts(normalize=True).max()
        excl = sub[sub['year'] != biggest_year]
        t_excl = nw_t_h(excl[tgt] - uncond[tgt], tgt)
        holdout = sub[sub['date'] < pd.Timestamp('2016-01-01')]
        t_holdout = nw_t_h(holdout[tgt] - uncond[tgt], tgt) if len(holdout) >= 10 else np.nan
        full_sign = np.sign(rrow['nw_t'])
        credible = (abs(t_excl) >= 2.0 and np.sign(t_excl) == full_sign and
                    abs(t_holdout) >= 2.0 and np.sign(t_holdout) == full_sign) if pd.notna(t_holdout) else False
        downgrades[hyp] = not credible
        robustness_notes.append(
            f'{hyp}: full NW t={rrow["nw_t"]:+.2f}. Excluding largest single-year cluster '
            f'({biggest_year}, {biggest_year_frac:.0%} of {len(sub)} events) -> NW t={t_excl:+.2f}. '
            f'Pre-2016 holdout (n={len(holdout)}) -> NW t={t_holdout:+.2f}. '
            f'{"CREDIBLE" if credible else "DOWNGRADED to not-credible"} (both checks must hold |t|>=2.0 same sign).'
        )

    res['verdict'] = res.apply(
        lambda r: ('PASS_downgraded' if downgrades.get(r['hyp'], False) else r['verdict']), axis=1)

    res.to_csv(f'{OUT}/chicago_fed_nfci_financial_conditions_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_downgraded = res['verdict'].eq('PASS_downgraded').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if (n_partial > 0 or n_downgraded > 0) else 'FAIL')

    with open(f'{OUT}/chicago_fed_nfci_financial_conditions_summary.md', 'w') as f:
        f.write('# Chicago Fed NFCI (+ Leverage/Credit/Risk subindices) vs SPX forward return/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by spy_gex_daily.csv SPX series start ~2011-05; NFCI itself available back to 1971-01). '
                'FRED NFCI/NFCILEVERAGE/NFCICREDIT/NFCIRISK merged onto the SPX calendar via fetchNfci.py (new fetch '
                'script), publication lag = week_end_date + 6 calendar days (release_date), merge_asof backward so '
                'no lookahead. Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). '
                'See script docstring for H1-H5.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_downgraded} mechanically-PASSing-but-downgraded, '
                f'{n_fail} FAIL out of {len(res)} cells ({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        f.write(res.to_markdown(index=False))
        if robustness_notes:
            f.write('\n\n## Post-hoc robustness check on mechanically-PASSing cells\n\n')
            for note in robustness_notes:
                f.write(f'- {note}\n')
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar. The broad financial-conditions-composite channel '
                    '(headline NFCI and all 3 subindices) does not show a usable near-term (21d/63d) SPX return '
                    'or vol signal in this sample, at the level, momentum, vol-regime, or stress-event framings '
                    'tested.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees, OR a '
                    'cell that mechanically cleared Bonferroni was downgraded by the post-hoc robustness check '
                    '(see above) - treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar. Flag for backtest_strategy stage before any '
                    'further action - but see robustness-check caveats above before trusting it.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    if robustness_notes:
        print('\nRobustness checks on PASS cells:')
        for note in robustness_notes:
            print(f'  {note}')
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/chicago_fed_nfci_financial_conditions_summary.md')


if __name__ == '__main__':
    main()
