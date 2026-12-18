#!/usr/bin/env python3
"""
Pre-registered study: FRED ICSA weekly initial unemployment claims level/
momentum regime vs SPX forward return/vol.

Thesis: initial claims is a real-time, high-frequency labor-market-health
signal. Mechanistically distinct from calendar_effects.py's already-closed
NFP-release-DAY reaction test (that measured the one-day volatility bump
around the monthly jobs report; this measures the WEEKLY claims series' own
level and momentum as a slower business-cycle health gauge, not an
event-day effect) and distinct from every closed macro family (ADS/NFCI/
GDPNow/consumer-sentiment/EPU all closed, none used claims). WEEKLY
frequency (since 1967, ~3100 obs) gives meaningfully more power than this
program's long run of underpowered monthly/quarterly macro FAILs (margin
debt, consumer sentiment, ERP, NFCI, TIC flows, MMF cash, GDPNow).

Pre-registered skeptical prior: claims are widely cited as one of the best
real-time recession-ONSET signals (Sahm-rule-adjacent), but that literature
is about multi-month recession timing, not short-horizon (21d/63d) equity
return timing specifically -- the same gap between "famous macro signal"
and "near-term SPX edge" that has sunk yield_curve_inversion_regime,
economic_policy_uncertainty, and real_yield_tips_regime in this program.

Normalization: raw ICSA level has a long secular trend (labor force growth,
population growth since 1967) so a raw-level quintile sort would mostly be
sorting by ERA, not regime -- same scale-confound risk flagged in
tic_foreign_equity_flows/money_market_fund_cash_sidelines. Use a 4-week
moving average (claims4wma, standard practitioner smoothing to kill weekly
noise, Sahm-rule convention) then a 756-trading-day (~3yr) TRAILING rolling
z-score of that MA for the level cut (no lookahead: trailing window ends at
the current observation, never uses future data).

Pre-registered hypotheses (fixed before computing any results):
  H1 Level:         756d-trailing z-score of claims4wma, quintiles, vs
                     forward 21d/63d SPX return excess. (10 cells)
  H2 Momentum:      13-week (91 calendar day) pct-change in claims4wma,
                     quintiles, vs forward 21d/63d SPX return excess --
                     tests whether claims ACCELERATION/deceleration matters
                     distinct from level. (10 cells)
  H3 Vol regime:    top-quintile (fastest claims RISE, H2) and bottom-
                     quintile (fastest claims FALL) vs forward 21d realized
                     vol excess -- the level-vs-vol split tested for every
                     other candidate in this repo. (2 cells)
  H4 Cycle-low-turns-up event: walk-forward -- claims4wma is within 5% of
                     its own trailing 104-week (2yr) minimum AND the 13-week
                     momentum (H2) has turned positive (claims rising off a
                     cycle low), vs fwd21/fwd63 return excess and fwd21 rv
                     excess -- the classic "claims trough then turn up"
                     recession-onset signature, computed walk-forward with
                     no lookahead. (3 cells)
Bonferroni m = H1+H2+H3+H4 = 10+10+2+3 = 25 pre-registered cells.

No-lookahead handling: the Unemployment Insurance Weekly Claims Report for
the week ending Saturday is released the following Thursday (5 calendar
days) per DOL's release calendar -- fetchJoblessClaims.py computes
release_date = week_end_date + 5 days, and that is the date used to
forward-fill the weekly series onto the SPX daily calendar (merge_asof
backward on release_date, same pattern as fetchNfci.py/chicago_fed_nfci
study).

Pass rule (identical discipline to every other study in this program).
Horizon-matched NW lags: lag=20 for fwd21/fwd21_rv, lag=62 for fwd63
(target is sampled daily regardless of the weekly signal's own update
frequency, same day-count rule chicago_fed_nfci_financial_conditions_study
used). PASS requires |NW t|>=2.0 full sample AND bonf_p<0.10 AND
both-halves sign agreement. PARTIAL = clears t but fails Bonferroni or one
half disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the
standard disclosed post-hoc robustness check (exclude largest single-year
cluster, pre-2016 holdout) before being treated as credible.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/initial_jobless_claims_regime_study.py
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

    jc = pd.read_csv(f'{REPO}/outputs/markets/cache/jobless_claims.csv',
                      parse_dates=['week_end_date', 'release_date'])
    jc = jc.sort_values('week_end_date').drop_duplicates('week_end_date').reset_index(drop=True)
    jc['claims4wma'] = jc['icsa'].rolling(4, min_periods=4).mean()
    jc['mom13'] = jc['claims4wma'].pct_change(13)
    jc['roll_mean756'] = jc['claims4wma'].rolling(156, min_periods=104).mean()
    jc['roll_std756'] = jc['claims4wma'].rolling(156, min_periods=104).std()
    jc['level_z'] = (jc['claims4wma'] - jc['roll_mean756']) / jc['roll_std756']
    jc['trail_min104'] = jc['claims4wma'].rolling(104, min_periods=52).min()
    jc['near_cycle_low'] = jc['claims4wma'] <= 1.05 * jc['trail_min104']
    jc['turning_up'] = jc['mom13'] > 0
    jc['cycle_low_turn_event'] = jc['near_cycle_low'] & jc['turning_up']

    jc = jc.sort_values('release_date').reset_index(drop=True)
    df = pd.merge_asof(spx, jc[['release_date', 'claims4wma', 'mom13', 'level_z', 'cycle_low_turn_event']],
                        left_on='date', right_on='release_date', direction='backward')
    # no-lookahead guard (PRIOR_FINDINGS.md standing discipline note): drop rows with no valid
    # backward match, or where the matched release_date is somehow after the SPX date.
    df = df[df['release_date'].notna() & (df['release_date'] <= df['date'])].reset_index(drop=True)

    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['claims4wma', 'fwd21']).reset_index(drop=True)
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
    print(f'  claims4wma range: {df.claims4wma.min():.0f} to {df.claims4wma.max():.0f}')
    print(f'  cycle-low-turn-up events (H4): {int(df.cycle_low_turn_event.sum())} days')

    uncond = {t: df[t].mean() for t in ['fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # H1 level (756d trailing z-score of claims4wma)
    r, level_q = quintile_cells(df, h1a, h2a, 'level_z', qlabels, 'H1_level', 'H1_level', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H2 momentum (13-week pct change in claims4wma)
    r, mom_q = quintile_cells(df, h1a, h2a, 'mom13', qlabels, 'H2_mom13', 'H2_momentum', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H3 vol regime: top quintile (claims rising fastest) and bottom quintile (falling fastest) vs fwd21_rv
    for q in ['q5_highest', 'q1_lowest']:
        sub = mom_q[mom_q['_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) >= 30:
            rows.append(test_cell(f'H3_vol_{q}_fwd21rv_excess', 'H3_vol',
                                   sub['fwd21_rv'] - uncond['fwd21_rv'],
                                   sub1['fwd21_rv'] - uncond['fwd21_rv'] if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd21_rv'] - uncond['fwd21_rv'] if len(sub2) else pd.Series(dtype=float), 'fwd21_rv'))

    # H4 cycle-low-turns-up event (walk-forward, no lookahead)
    for tgt in ['fwd21', 'fwd63', 'fwd21_rv']:
        c = event_cell(f'H4_cyclelowturn_{tgt}excess', 'H4_cyclelow', df, h1a, h2a,
                        df['cycle_low_turn_event'] == True, tgt, uncond)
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

    # post-hoc robustness check on any mechanically-PASSing cell, per PRIOR_FINDINGS.md's
    # standing discipline: exclude largest single-year cluster, check a pre-2016 holdout.
    robustness_notes = []
    downgrades = {}
    event_masks = {}
    for q in qlabels:
        event_masks[f'H1_level_{q}_fwd21excess'] = (level_q[level_q['_q'] == q], 'fwd21')
        event_masks[f'H1_level_{q}_fwd63excess'] = (level_q[level_q['_q'] == q], 'fwd63')
        event_masks[f'H2_mom13_{q}_fwd21excess'] = (mom_q[mom_q['_q'] == q], 'fwd21')
        event_masks[f'H2_mom13_{q}_fwd63excess'] = (mom_q[mom_q['_q'] == q], 'fwd63')
    event_masks['H3_vol_q5_highest_fwd21rv_excess'] = (mom_q[mom_q['_q'] == 'q5_highest'], 'fwd21_rv')
    event_masks['H3_vol_q1_lowest_fwd21rv_excess'] = (mom_q[mom_q['_q'] == 'q1_lowest'], 'fwd21_rv')
    event_masks['H4_cyclelowturn_fwd21excess'] = (df[df['cycle_low_turn_event'] == True], 'fwd21')
    event_masks['H4_cyclelowturn_fwd63excess'] = (df[df['cycle_low_turn_event'] == True], 'fwd63')
    event_masks['H4_cyclelowturn_fwd21_rvexcess'] = (df[df['cycle_low_turn_event'] == True], 'fwd21_rv')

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
                    pd.notna(t_holdout) and abs(t_holdout) >= 2.0 and np.sign(t_holdout) == full_sign)
        downgrades[hyp] = not credible
        robustness_notes.append(
            f'{hyp}: full NW t={rrow["nw_t"]:+.2f}. Excluding largest single-year cluster '
            f'({biggest_year}, {biggest_year_frac:.0%} of {len(sub)} obs) -> NW t={t_excl:+.2f}. '
            f'Pre-2016 holdout (n={len(holdout)}) -> NW t={t_holdout if pd.notna(t_holdout) else float("nan"):+.2f}. '
            f'{"CREDIBLE" if credible else "DOWNGRADED to not-credible"} (both checks must hold |t|>=2.0 same sign).'
        )

    res['verdict'] = res.apply(
        lambda r: ('PASS_downgraded' if downgrades.get(r['hyp'], False) else r['verdict']), axis=1)

    res.to_csv(f'{OUT}/initial_jobless_claims_regime_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_downgraded = res['verdict'].eq('PASS_downgraded').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if (n_partial > 0 or n_downgraded > 0) else 'FAIL')

    with open(f'{OUT}/initial_jobless_claims_regime_summary.md', 'w') as f:
        f.write('# FRED ICSA weekly initial jobless claims (level z-score + momentum) vs SPX forward return/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by spy_gex_daily.csv SPX series start ~2011-05; ICSA itself available back to 1967-01). '
                'fetchJoblessClaims.py (new, FRED ICSA, 3126 weekly obs) merged onto the SPX calendar, publication '
                'lag = week_end_date + 5 calendar days (release_date), merge_asof backward so no lookahead. '
                '4-week moving average (claims4wma) used throughout to kill weekly noise (Sahm-rule convention). '
                'Horizon-matched NW lags applied (20 for fwd21/fwd21_rv, 62 for fwd63). See script docstring for H1-H4.\n\n')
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
            f.write('No cell clears the pre-registered bar. Initial claims level (756d-trailing z-score) and '
                    '13-week momentum, the vol-regime split, and the walk-forward cycle-low-turns-up event all '
                    'show no usable near-term (21d/63d) SPX return or vol signal in this sample.\n')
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
    print(f'Wrote {OUT}/initial_jobless_claims_regime_summary.md')


if __name__ == '__main__':
    main()
