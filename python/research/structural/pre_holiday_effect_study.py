#!/usr/bin/env python3
"""
Pre-registered study: the classic "pre-holiday effect" (Ariel 1990 JF,
Lakonishok & Smidt 1988, Pettengill 1989) -- US equity returns on the
single trading day immediately before an NYSE market-holiday closure are
abnormally high.

Mechanism: contemporaneous, SAME-DAY effect (the holiday calendar is known
years in advance, so "today is a pre-holiday day" is knowable before the
session opens) -- same testing style as calendar_effects.py's TOM/FOMC/
OpEx event-day tests, NOT a forward-return setup like halloween_sell_in_may
or russell_june_reconstitution. Distinct from every closed calendar family:
calendar_effects.py tested TOM/preFOMC/FOMC/OpExFri/OpExWeek/CPI/NFP/DOW
(none flagged market-holiday-eve specifically), and
halloween_sell_in_may_seasonality tested multi-month winter/summer windows,
not the single-day pre-holiday mechanism for ALL ~9-10 NYSE holidays/year.

Pre-registered skeptical prior (stated up front): Ko, Lee & Chung 2021
("The Pre-Holiday Premium of Ariel (1990) Has Largely Disappeared") find the
CRSP value-weighted index pre-holiday premium is no longer significant
post-1990 once weekend/turn-of-year effects are controlled for -- the same
decay pattern already found in this program for Halloween (vanished) and
Santa Claus Rally (closed PARTIAL/noise). A specific confound flagged here:
many NYSE holidays are observed on a MONDAY (MLK, Presidents, Memorial,
Labor, and most years' observed New Year's/Juneteenth/Independence/
Christmas), which makes the "pre-holiday day" a FRIDAY -- i.e. it creates a
3-day weekend. Any apparent pre-holiday premium on those days could really
just be the already-studied weekend/turn-of-month effect wearing a holiday
costume. Thanksgiving (always a Thursday holiday -> Wednesday pre-holiday)
and Good Friday (the holiday IS a Friday -> Thursday pre-holiday) are the
cleanest "genuine midweek holiday-eve" tests, uncontaminated by the Friday/
weekend confound.

Data: NYSE regular (scheduled, non-adhoc) holiday calendar from
pandas_market_calendars (v5.6.0, already installed in this repo's venv) --
excludes one-off closures like Hurricane Sandy 2012 (not knowable years in
advance, so not a legitimate pre-registered calendar effect) while including
every regular holiday 2011-2026: New Year's Day, MLK Day, Washington's
Birthday/Presidents Day, Good Friday, Memorial Day, Juneteenth (NYSE
holiday from 2022), Independence Day, Labor Day, Thanksgiving, Christmas.
SPX price series: outputs/markets/cache/spy_gex_daily.csv (since 2011-05,
repo standard). Zero new data engineering beyond the calendar join.

Pre-registered hypotheses (fixed before computing any results), all testing
the EVENT DAY's own close-to-close return vs the unconditional mean:
  H1 PreHoliday (any):        single trading day before ANY NYSE holiday
                     closure vs all other days. (1 cell)
  H2 PreHoliday x holiday:    same test, split by WHICH holiday (10 cells) --
                     checks whether any single holiday is doing the work,
                     same "controlled-for" logic as halloween's H3
                     month-of-year arm.
  H3 PostHoliday (any):       first trading day AFTER a holiday closure vs
                     all other days -- Ariel/Lakonishok-Smidt's own
                     complementary test; literature finds no reliable
                     post-holiday effect, included as a built-in control.
                     (1 cell)
  H4 Weekend-confound split: PreHoliday days that are a FRIDAY (the holiday
                     is a Monday closure -> this creates a 3-day weekend,
                     confounded with the already-known weekend effect) vs
                     PreHoliday days that are NOT a Friday (genuine midweek
                     holiday-eve: Thanksgiving-Wed, Good-Friday-eve-Thu,
                     and any Tue/Wed/Thu July-4th-eve or Christmas-eve
                     years) -- directly operationalizes the pre-registered
                     skeptical prior above. (2 cells)
Bonferroni m = H1(1) + H2(10) + H3(1) + H4(2) = 14 pre-registered cells.

Pass rule (identical discipline to every other study in this repo): Newey-
West (Bartlett, 5 lags) |t| >= 2.0 full sample AND same sign both
chronological halves. Bonferroni m=14. PASS requires bonf_p<0.10 AND both-
halves agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the standard
disclosed post-hoc robustness check (exclude single highest-event-count
year; late-period (last 20%) holdout).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/pre_holiday_effect_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats
import pandas_market_calendars as mcal

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
NW_LAGS = 5


def nw_t(x, lags=NW_LAGS):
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


def classify_holiday(d):
    m = d.month
    if m == 1:
        return 'NewYears' if d.day <= 3 else 'MLK'
    return {2: 'Presidents', 3: 'GoodFriday', 4: 'GoodFriday', 5: 'Memorial',
            6: 'Juneteenth', 7: 'Independence', 9: 'Labor', 11: 'Thanksgiving',
            12: 'Christmas'}.get(m, 'Other')


def load():
    spx = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    spx = spx[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    spx['ret'] = spx['price'].pct_change()
    spx = spx.dropna(subset=['ret']).reset_index(drop=True)

    nyse = mcal.get_calendar('NYSE')
    start, end = spx['date'].min() - pd.Timedelta(days=30), spx['date'].max() + pd.Timedelta(days=30)
    holidays = pd.DatetimeIndex(sorted(nyse.regular_holidays.holidays(start, end)))

    td = pd.DatetimeIndex(spx['date'])
    pos = pd.Series(np.arange(len(td)), index=td)

    pre_idx, post_idx, pre_name = [], [], {}
    for h in holidays:
        before = td[td < h]
        after = td[td > h]
        if len(before):
            p = pos[before[-1]]
            pre_idx.append(p)
            pre_name[p] = classify_holiday(h)
        if len(after):
            post_idx.append(pos[after[0]])

    spx['PreHoliday'] = False
    spx.loc[list(set(pre_idx)), 'PreHoliday'] = True
    spx['holiday_name'] = spx.index.map(pre_name).fillna('')
    spx['PostHoliday'] = False
    spx.loc[list(set(post_idx)), 'PostHoliday'] = True
    spx['dow'] = spx['date'].dt.weekday  # Mon=0 .. Fri=4
    spx['is_friday'] = spx['dow'] == 4
    return spx


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_cell(name, family, series_full, series_h1, series_h2):
    t_full = nw_t(series_full)
    t1, t2 = nw_t(series_h1), nw_t(series_h2)
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())) if len(series_h1) and len(series_h2) else False
    return dict(hyp=name, family=family, n=len(series_full),
                mean=float(series_full.mean()) if len(series_full) else np.nan,
                nw_t=t_full, mean_H1=float(series_h1.mean()) if len(series_h1) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def cell_from_mask(df, h1a, h2a, mask, name, family, uncond):
    sub = df[mask]
    dates_q = set(sub['date'])
    sub1 = h1a[h1a['date'].isin(dates_q)]
    sub2 = h2a[h2a['date'].isin(dates_q)]
    return test_cell(name, family, sub['ret'] - uncond,
                      sub1['ret'] - uncond if len(sub1) else pd.Series(dtype=float),
                      sub2['ret'] - uncond if len(sub2) else pd.Series(dtype=float))


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')
    n_holidays = df['PreHoliday'].sum()
    print(f'PreHoliday event-days: {n_holidays}; PostHoliday event-days: {df["PostHoliday"].sum()}')

    uncond = df['ret'].mean()
    rows = []

    # H1: PreHoliday (any) vs all other days
    rows.append(cell_from_mask(df, h1a, h2a, df['PreHoliday'], 'H1_PreHoliday_any', 'H1_preholiday_any', uncond))

    # H2: PreHoliday split by which holiday (10 cells)
    for hname in ['NewYears', 'MLK', 'Presidents', 'GoodFriday', 'Memorial', 'Juneteenth',
                  'Independence', 'Labor', 'Thanksgiving', 'Christmas']:
        mask = df['PreHoliday'] & (df['holiday_name'] == hname)
        if mask.sum() < 5:
            continue
        rows.append(cell_from_mask(df, h1a, h2a, mask, f'H2_PreHoliday_{hname}', 'H2_preholiday_byholiday', uncond))

    # H3: PostHoliday (any) vs all other days
    rows.append(cell_from_mask(df, h1a, h2a, df['PostHoliday'], 'H3_PostHoliday_any', 'H3_postholiday_any', uncond))

    # H4: weekend-confound split -- PreHoliday-and-Friday vs PreHoliday-and-not-Friday
    rows.append(cell_from_mask(df, h1a, h2a, df['PreHoliday'] & df['is_friday'],
                               'H4_PreHoliday_isFriday_weekendConfound', 'H4_weekend_confound', uncond))
    rows.append(cell_from_mask(df, h1a, h2a, df['PreHoliday'] & ~df['is_friday'],
                               'H4_PreHoliday_notFriday_genuine', 'H4_weekend_confound', uncond))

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

    # post-hoc robustness on mechanical PASSes: exclude biggest single year, late-period holdout
    robust_notes = []
    mask_lookup = {
        'H1_PreHoliday_any': df['PreHoliday'],
        'H3_PostHoliday_any': df['PostHoliday'],
        'H4_PreHoliday_isFriday_weekendConfound': df['PreHoliday'] & df['is_friday'],
        'H4_PreHoliday_notFriday_genuine': df['PreHoliday'] & ~df['is_friday'],
    }
    for hname in ['NewYears', 'MLK', 'Presidents', 'GoodFriday', 'Memorial', 'Juneteenth',
                  'Independence', 'Labor', 'Thanksgiving', 'Christmas']:
        mask_lookup[f'H2_PreHoliday_{hname}'] = df['PreHoliday'] & (df['holiday_name'] == hname)

    for ridx in res.index[res['verdict'] == 'PASS'].tolist():
        hyp = res.loc[ridx, 'hyp']
        mask = mask_lookup.get(hyp)
        if mask is None:
            continue
        sub = df[mask]
        by_year = sub['date'].dt.year.value_counts().sort_index().to_dict()
        biggest_year = max(by_year, key=by_year.get) if by_year else None
        excl_big = sub[sub['date'].dt.year != biggest_year]
        t_excl = nw_t(excl_big['ret'] - uncond)
        cutoff = df['date'].quantile(0.80)
        late = sub[sub['date'] >= cutoff]
        t_late = nw_t(late['ret'] - uncond) if len(late) >= 15 else np.nan
        frac_big = 1.0 - (len(excl_big) / len(sub) if len(sub) else 1.0)
        # A holdout that cannot even be computed (n<15, e.g. a holiday that occurs
        # only once/year so the last-20%-of-sample slice has too few independent
        # observations to ever validate) is treated as a FAILED holdout, not a
        # free pass -- same standard this program applied to
        # household_debt_delinquency_stress/initial_jobless_claims_regime's
        # "pre-2016 holdout n=5, too thin" downgrades.
        fragile = (pd.notna(t_excl) and abs(t_excl) < 2.0) or pd.isna(t_late) or abs(t_late) < 2.0
        robust_notes.append(dict(hyp=hyp, by_year=by_year, biggest_year=biggest_year, frac_biggest_year=frac_big,
                                  n_excl=len(excl_big), t_excl_biggest_year=t_excl,
                                  n_late=len(late), t_late=t_late, fragile=fragile))
        if fragile:
            res.loc[ridx, 'verdict'] = 'FAIL (fragile to single-year exclusion / weak late-period holdout, not credible)'

    res.to_csv(f'{OUT}/pre_holiday_effect_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/pre_holiday_effect_summary.md', 'w') as f:
        f.write('# Pre-holiday effect (Ariel 1990) vs SPX same-day return\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(repo standard SPX series, spy_gex_daily.csv; NYSE regular-holiday calendar from '
                'pandas_market_calendars, excludes one-off adhoc closures like Hurricane Sandy). '
                f'PreHoliday event-days n={n_holidays}, PostHoliday event-days n={int(df["PostHoliday"].sum())}. '
                'See script docstring for pre-registered H1-H4.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        f.write(res.to_markdown(index=False))
        if robust_notes:
            f.write('\n\n## Post-hoc robustness checks (disclosed, not pre-registered)\n\n')
            for rn in robust_notes:
                f.write(f'**{rn["hyp"]}**: event-days by year = {rn["by_year"]}. '
                        f'Biggest single year = {rn["biggest_year"]} ({rn["frac_biggest_year"]*100:.0f}% of '
                        f'event-days). Excluding that year: n={rn["n_excl"]}, NW t={rn["t_excl_biggest_year"]:+.2f}. '
                        f'Late-period (last 20%) holdout: n={rn["n_late"]}, NW t={rn["t_late"]:+.2f}. '
                        f'{"FRAGILE - downgraded to FAIL/not credible." if rn["fragile"] else "Robust to both checks."}\n\n')
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar. The classic pre-holiday premium does not show up '
                    'in this sample, consistent with Ko/Lee/Chung (2021) finding the Ariel (1990) pre-holiday '
                    'premium has largely disappeared from the modern CRSP value-weighted index once weekend/'
                    'turn-of-year effects are controlled for.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar and survives post-hoc robustness checks. Flag for '
                    'backtest_strategy stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/pre_holiday_effect_summary.md')


if __name__ == '__main__':
    main()
