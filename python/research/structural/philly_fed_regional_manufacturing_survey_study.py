#!/usr/bin/env python3
"""
Pre-registered study: Philadelphia Fed Manufacturing Business Outlook
Survey (MBOS) "Current General Activity" diffusion index (regional
first-read real-activity survey) vs forward SPX return/vol.

Thesis (queue id=philly_fed_regional_manufacturing_survey): the Philly Fed
MBOS Current General Activity index is a free, continuously-published
(since 1968-05, never discontinued) regional manufacturing diffusion index
that is one of the earliest "first read" activity indicators released each
month - ahead of the national ISM Manufacturing PMI, whose own free-FRED
feed was discontinued in 2016 and could not be tested in this program
(ism_manufacturing_pmi_regime, closed as infeasible). Literature finds the
Philly Fed series correlates ~0.7-0.8 with, and sometimes slightly LEADS,
the national ISM PMI. Mechanistically distinct from the already-closed ADS
Business Conditions Index (ads_business_conditions_surprise, closed
PARTIAL/noise): ADS is a DIFFERENT, continuously-interpolated-daily Philly
Fed construction blending many high-frequency series (claims, payrolls,
industrial production, income) via a dynamic factor model; this is the
MBOS's own raw survey diffusion index, a genuinely distinct data-generating
process (a direct executive survey, not a statistical nowcast).

SKEPTICAL PRIOR pre-registered explicitly up front: this program's entire
run of monthly/quarterly survey-based macro series (consumer_sentiment,
senior_loan_officer_lending_standards, margin_debt, buffett_indicator,
household_debt_delinquency, m2_money_supply, ADS itself) has FAILed or
PARTIAL'd on power/credibility grounds almost without exception. A REGIONAL
(not even national) single-district survey diffusion index is, if
anything, a noisier version of the same "macro survey -> short-horizon SPX
timing" bet this program has now tested many times with no credible PASS.
Also note: regional manufacturing represents a shrinking share of the
Third-District economy and an even smaller share of the S&P 500's
earnings base (dominated by tech/services/mega-cap), which further works
against a strong mechanism here.

MONTHLY FREQUENCY CAVEAT (same repeated limitation as every other
monthly/quarterly study in this program): ~200 usable months at most is a
real statistical-power ceiling for forward-3-month cells especially.

PUBLICATION-LAG CORRECTION (documented, not hidden): the original queue
item's data_source field proposed a "5-business-day lag proxy", reasoning
the survey "is released within the reference month". That is directionally
right but imprecise - confirmed via web search of the Philadelphia Fed's
own MBOS FAQ page and the ALFRED release-date archive (2026-12-19): the
survey closes the Monday before publication and is released at 8:30am ET
on the THIRD THURSDAY of the SAME reference month (e.g. the FRED
observation dated 2026-11-01, covering November conditions, was not
public until 2026-11-19). A 5-business-day offset from month-start would
land around the 7th-8th of the month, which is BEFORE the real release and
would leak ~2 weeks of lookahead. Using a conservative +20-calendar-day
offset from month-start instead, which always falls on/after the third
Thursday in every month of the calendar.

CRITICAL lookahead-snap guard (same bug family already flagged for
consumer_sentiment_extremes / senior_loan_officer_lending_standards /
tic_foreign_equity_flows / m2_money_supply_growth_regime): GACDFSA066MSFRBPHI
history runs back to 1968-05 while spy_gex_daily.csv starts 2011-05-02.
Filter signal_date >= SPX-series-min BEFORE merge_asof(direction='forward'),
never after, or every pre-2011 month silently snaps to the single earliest
SPX date and manufactures a spurious mechanical PASS from duplicated
non-independent rows.

Data:
  - outputs/markets/cache/philly_fed_manufacturing.csv (fetchPhillyFedManufacturing.py,
    new; FRED GACDFSA066MSFRBPHI, monthly SA, 1968-05 to current). NOTE the
    queue cited id GACDISA066MSFRBPHI which 403s (not a real series) - the
    correct SA diffusion-index id is GACDFSA066MSFRBPHI, confirmed live via
    direct fredgraph.csv probe before trusting any data pulled with it.
  - outputs/markets/cache/spy_gex_daily.csv (SPX level, 2011-05+) for prices,
    forward returns, forward realized vol.
  Usable sample: 2011-05 to ~2026-09 (bounded by the SPX series).

Pre-registered hypotheses (fixed before computing any results):
  H1 level regime: Philly Fed index level, quintiles, vs forward 1m (21td)
     and forward 3m (63td) SPX return excess over the eligible
     sub-sample's own unconditional mean. Thesis ambiguous a priori (could
     be contrarian-bullish at weak readings or momentum-bullish at strong
     readings) - test both directions via the quintile sort, no
     directional pre-commitment on sign. (up to 10 cells)
  H2 1-month momentum: Philly Fed index 1-month change, quintiles, vs
     forward 1m and forward 3m return excess. (up to 10 cells)
  H3 zero-line threshold crosses: index crosses from positive to negative
     (contraction signal, the standard diffusion-index demarcation used
     across ISM/regional-Fed surveys) and from negative to positive
     (expansion signal), each vs forward 3m return excess. (up to 2 cells)
  H4 vol regime: worst level quintile (q1, weakest activity, from H1) vs
     forward 3m SPX realized vol, excess over unconditional forward 3m
     realized vol - same level-vs-vol split tested for GEX/VIX-term/dollar
     regime/ADS elsewhere in this program. (1 cell)

Pass rule (identical standing discipline, monthly-sampling NW lag
convention per m2_money_supply_growth_regime_study.py / PRIOR_FINDINGS.md's
"Standing statistical discipline" section): Newey-West (Bartlett) |t| >= 2.0
full sample AND same sign in both chronological halves. NW lag = 1 for
forward-1m cells (non-overlapping monthly sampling) and 2 for forward-3m
cells (up to 2-month overlap between consecutive monthly signals).
Bonferroni m = number of cells with a computable NW t-stat and n>=15;
bonf_p = min(1, raw_p * m). PASS requires bonf_p < 0.10 AND both-halves
sign agreement. PARTIAL = clears t but fails Bonferroni or one half
disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the same
post-hoc 2020-2021-exclusion + pre-2016-holdout robustness check already
applied throughout this program (ADS, dollar_regime_fx, insider_transactions,
etc) before being trusted.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/philly_fed_regional_manufacturing_survey_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
PUB_LAG_DAYS = 20  # calendar days from month-start, conservative proxy for 3rd-Thursday release
N_MIN = 15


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

    pf = pd.read_csv(f'{REPO}/outputs/markets/cache/philly_fed_manufacturing.csv', parse_dates=['date'])
    pf = pf.sort_values('date').reset_index(drop=True)
    pf['pub_date'] = pf['date'] + pd.Timedelta(days=PUB_LAG_DAYS)
    pf['mom1'] = pf['philly_fed_activity'].diff(1)

    spx_small = spx[['date', 'fwd21', 'fwd63', 'fwd63_rv']].sort_values('date')
    # CRITICAL: filter before merging to avoid the lookahead-snap bug
    # (GACDFSA066MSFRBPHI starts 1968-05, spy_gex_daily.csv starts 2011-05-02)
    pf = pf[pf['pub_date'] >= spx_small['date'].min()].reset_index(drop=True)
    merged = pd.merge_asof(pf.sort_values('pub_date'), spx_small, left_on='pub_date', right_on='date',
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
    level_cats = []

    # ---- H1: level quintiles
    sub_all = df.dropna(subset=['philly_fed_activity']).reset_index(drop=True)
    if len(sub_all) >= 30:
        sub_all = sub_all.copy()
        uncond_fwd21_h1 = sub_all['fwd21'].mean()
        uncond_fwd63_h1 = sub_all['fwd63'].mean()
        h1_1, h1_2 = half_split(sub_all)
        sub_all['q'] = pd.qcut(sub_all['philly_fed_activity'], 5,
                                labels=['q1_weakest', 'q2', 'q3', 'q4', 'q5_strongest'], duplicates='drop')
        level_cats = list(sub_all['q'].cat.categories)
        for q in level_cats:
            sub = sub_all[sub_all['q'] == q]
            dates_q = set(sub['date'])
            s1 = h1_1[h1_1['date'].isin(dates_q)]
            s2 = h1_2[h1_2['date'].isin(dates_q)]
            if len(sub) < N_MIN:
                continue
            rows.append(test_cell(f'H1_level_{q}_fwd1m', 'H1_level', 1,
                                   sub['fwd21'] - uncond_fwd21_h1,
                                   s1['fwd21'] - uncond_fwd21_h1 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd21'] - uncond_fwd21_h1 if len(s2) else pd.Series(dtype=float)))
            rows.append(test_cell(f'H1_level_{q}_fwd3m', 'H1_level', 2,
                                   sub['fwd63'] - uncond_fwd63_h1,
                                   s1['fwd63'] - uncond_fwd63_h1 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd63'] - uncond_fwd63_h1 if len(s2) else pd.Series(dtype=float)))

    # ---- H2: 1-month momentum quintiles
    sub_all2 = df.dropna(subset=['mom1']).reset_index(drop=True)
    if len(sub_all2) >= 30:
        sub_all2 = sub_all2.copy()
        uncond_fwd21_h2 = sub_all2['fwd21'].mean()
        uncond_fwd63_h2 = sub_all2['fwd63'].mean()
        h2_1, h2_2 = half_split(sub_all2)
        sub_all2['q'] = pd.qcut(sub_all2['mom1'], 5, labels=['q1_falling', 'q2', 'q3', 'q4', 'q5_rising'], duplicates='drop')
        for q in sub_all2['q'].cat.categories:
            sub = sub_all2[sub_all2['q'] == q]
            dates_q = set(sub['date'])
            s1 = h2_1[h2_1['date'].isin(dates_q)]
            s2 = h2_2[h2_2['date'].isin(dates_q)]
            if len(sub) < N_MIN:
                continue
            rows.append(test_cell(f'H2_mom1_{q}_fwd1m', 'H2_momentum', 1,
                                   sub['fwd21'] - uncond_fwd21_h2,
                                   s1['fwd21'] - uncond_fwd21_h2 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd21'] - uncond_fwd21_h2 if len(s2) else pd.Series(dtype=float)))
            rows.append(test_cell(f'H2_mom1_{q}_fwd3m', 'H2_momentum', 2,
                                   sub['fwd63'] - uncond_fwd63_h2,
                                   s1['fwd63'] - uncond_fwd63_h2 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd63'] - uncond_fwd63_h2 if len(s2) else pd.Series(dtype=float)))

    # ---- H3: zero-line threshold cross events
    df_sorted = df.sort_values('date').reset_index(drop=True)
    df_sorted['cross_dn'] = (df_sorted['philly_fed_activity'] < 0) & (df_sorted['philly_fed_activity'].shift(1) >= 0)
    df_sorted['cross_up'] = (df_sorted['philly_fed_activity'] >= 0) & (df_sorted['philly_fed_activity'].shift(1) < 0)
    uncond_fwd63_h3 = df_sorted['fwd63'].mean()
    h3_1, h3_2 = half_split(df_sorted) if len(df_sorted) >= 30 else (pd.DataFrame(), pd.DataFrame())
    for flag, tag in [('cross_dn', 'H3_contractionCross'), ('cross_up', 'H3_expansionCross')]:
        ev = df_sorted[df_sorted[flag]]
        dates_ev = set(ev['date'])
        e1 = h3_1[h3_1['date'].isin(dates_ev)] if len(h3_1) else pd.DataFrame()
        e2 = h3_2[h3_2['date'].isin(dates_ev)] if len(h3_2) else pd.DataFrame()
        if len(ev) >= N_MIN:
            rows.append(test_cell(f'{tag}_fwd3m', 'H3_extreme', 2,
                                   ev['fwd63'] - uncond_fwd63_h3,
                                   e1['fwd63'] - uncond_fwd63_h3 if len(e1) else pd.Series(dtype=float),
                                   e2['fwd63'] - uncond_fwd63_h3 if len(e2) else pd.Series(dtype=float)))
        else:
            print(f'{tag}: n={len(ev)} below n>={N_MIN} minimum, skipped')

    # ---- H4: vol regime (weakest level quintile vs forward realized vol)
    if level_cats:
        worst = level_cats[0]
        sub = sub_all[sub_all['q'] == worst]
        uncond_fwd63_rv_h4 = sub_all['fwd63_rv'].mean()
        h4_1, h4_2 = half_split(sub_all)
        dates_w = set(sub['date'])
        s1 = h4_1[h4_1['date'].isin(dates_w)]
        s2 = h4_2[h4_2['date'].isin(dates_w)]
        if len(sub) >= N_MIN:
            rows.append(test_cell('H4_weakestQuintile_fwd3m_rv', 'H4_vol', 2,
                                   sub['fwd63_rv'] - uncond_fwd63_rv_h4,
                                   s1['fwd63_rv'] - uncond_fwd63_rv_h4 if len(s1) else pd.Series(dtype=float),
                                   s2['fwd63_rv'] - uncond_fwd63_rv_h4 if len(s2) else pd.Series(dtype=float)))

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

    # ---- Post-hoc robustness check on any mechanically-PASSing cell
    robust_notes = []
    for idx in res.index[res['verdict'] == 'PASS']:
        hyp = res.loc[idx, 'hyp']
        family = res.loc[idx, 'family']
        # reconstruct the source sub-sample for this cell
        if family == 'H1_level':
            qlabel = hyp.split('H1_level_')[1].split('_fwd')[0]
            src = sub_all[sub_all['q'] == qlabel]
            horizon_col = 'fwd21' if hyp.endswith('fwd1m') else 'fwd63'
            uncond = sub_all[horizon_col].mean()
        elif family == 'H2_momentum':
            qlabel = hyp.split('H2_mom1_')[1].split('_fwd')[0]
            src = sub_all2[sub_all2['q'] == qlabel]
            horizon_col = 'fwd21' if hyp.endswith('fwd1m') else 'fwd63'
            uncond = sub_all2[horizon_col].mean()
        elif family == 'H3_extreme':
            flag = 'cross_dn' if 'contraction' in hyp else 'cross_up'
            src = df_sorted[df_sorted[flag]]
            horizon_col = 'fwd63'
            uncond = uncond_fwd63_h3
        elif family == 'H4_vol':
            src = sub_all[sub_all['q'] == level_cats[0]]
            horizon_col = 'fwd63_rv'
            uncond = sub_all['fwd63_rv'].mean()
        else:
            continue
        lags = 1 if hyp.endswith('fwd1m') else 2
        by_year = src['date'].dt.year.value_counts().sort_index().to_dict()
        excl_2020_21 = src[~src['date'].dt.year.isin([2020, 2021])]
        t_excl = nw_t(excl_2020_21[horizon_col] - uncond, lags)
        pre16 = src[src['date'] < '2016-01-01']
        t_pre16 = nw_t(pre16[horizon_col] - uncond, lags) if len(pre16) >= N_MIN else np.nan
        frac_2020_21 = 1.0 - len(excl_2020_21) / len(src) if len(src) else np.nan
        fragile = (pd.isna(t_pre16)) or (abs(t_excl) < 2.0 if pd.notna(t_excl) else True) or (abs(t_pre16) < 2.0)
        robust_notes.append(dict(hyp=hyp, by_year=by_year, frac_2020_21=frac_2020_21,
                                  n_excl=len(excl_2020_21), t_excl_2020_21=t_excl,
                                  n_pre16=len(pre16), t_pre16=t_pre16, fragile=fragile))
        if fragile:
            res.loc[idx, 'verdict'] = 'FAIL (fragile to 2020-21 exclusion / thin or uncomputable pre-2016 holdout, not credible)'

    res.to_csv(f'{OUT}/philly_fed_regional_manufacturing_survey_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    if n_pass > 0:
        overall = 'PASS'
    elif n_partial > 0:
        overall = 'PARTIAL'
    else:
        overall = 'FAIL'

    lines = []
    lines.append('# Philadelphia Fed Manufacturing Business Outlook Survey (Current General Activity) vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} monthly observations, reference months {df["date"].min().date()} to '
                 f'{df["date"].max().date()}, signal (20-calendar-day publication-lag proxy, 3rd-Thursday-of-month '
                 f'release confirmed via web search) dates {df["pub_date"].min().date()} to {df["pub_date"].max().date()}. '
                 'Limited to 2011-05+ by spy_gex_daily.csv price history start. Series id GACDFSA066MSFRBPHI '
                 '(the queue-cited GACDISA066MSFRBPHI 403s, not a real series - corrected before fetching). See script '
                 'docstring for pre-registered H1-H4 and the skeptical prior given this program\'s near-uniform history '
                 'of monthly survey-based macro FAILs/PARTIALs.')
    lines.append('')
    lines.append(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                 f'({m} had a computable NW t-stat, Bonferroni m={m}).')
    lines.append('')
    lines.append(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                 f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                 f'verdict={best["verdict"]}.')
    lines.append('')
    lines.append(res.to_markdown(index=False))
    if robust_notes:
        lines.append('')
        lines.append('## Post-hoc robustness checks (disclosed, not pre-registered, applied to mechanical PASSes)')
        lines.append('')
        for rn in robust_notes:
            lines.append(f'**{rn["hyp"]}**: event-months by year = {rn["by_year"]}. '
                         f'{rn["frac_2020_21"]*100:.0f}% of event-months fall in 2020-2021. '
                         f'Excluding 2020-2021: n={rn["n_excl"]}, NW t={rn["t_excl_2020_21"]:+.2f}. '
                         f'Pre-2016 holdout: n={rn["n_pre16"]}, NW t={rn["t_pre16"]:+.2f}. '
                         f'{"FRAGILE/uncomputable - downgraded to FAIL/not credible, same treatment as ADS/dollar_regime_fx/pre_holiday_effect." if rn["fragile"] else "Robust to both checks."}')
            lines.append('')
    lines.append('')
    tail = f'OVERALL VERDICT: {overall}. '
    if overall == 'FAIL':
        tail += ('No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves sign '
                 'agreement), or any mechanical pass was downgraded on post-hoc robustness grounds. Neither the '
                 'level quintile test, the 1-month momentum test, the zero-line expansion/contraction threshold '
                 'crosses, nor the vol-regime split show a stable forward-return or forward-vol signature in SPX '
                 '2011-2026. Confirms the pre-registered skeptical prior: a regional (sub-national) manufacturing '
                 'survey diffusion index, like every other monthly/quarterly macro-survey variable tested in this '
                 'program, does not clear the Bonferroni-corrected bar for short-horizon SPX timing.')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - '
                 'treat as noise until an independent holdout or additional data confirms it. Not moved to '
                 'backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives AND both halves agree) and survived '
                 'the post-hoc 2020-21-exclusion / pre-2016-holdout robustness check. Flag for backtest_strategy '
                 'stage before any further action.')
    lines.append(tail)

    with open(f'{OUT}/philly_fed_regional_manufacturing_survey_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/philly_fed_regional_manufacturing_survey_summary.md')


if __name__ == '__main__':
    main()
