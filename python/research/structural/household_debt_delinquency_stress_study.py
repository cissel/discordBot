#!/usr/bin/env python3
"""
Pre-registered study: NY Fed Quarterly Report on Household Debt and
Credit (Consumer Credit Panel/Equifax) household delinquency-stress
measures vs forward SPX returns/vol.

Thesis (queue id=household_debt_delinquency_stress): the FIRST REALIZED
(not surveyed, not market-priced) household-level credit-performance
series tested in this program, mechanistically distinct from every
closed credit/sentiment family: consumer_sentiment_extremes (closed -
a SURVEY of attitudes), senior_loan_officer_lending_standards (closed -
a SURVEY of bank lending-standard intentions), margin_debt_leverage_
cycle (closed - investor/broker leverage, not household debt),
credit_equity_leadership (closed - market-priced corporate credit
spreads). Sourced from Equifax Consumer Credit Panel data via the NY
Fed's quarterly report.

Two features, both pulled from fetchHouseholdDebtDelinquency.py's single
xlsx download (the NY Fed's latest release already contains the full
2003:Q1-present history in one file, confirmed 2026-12-12, no archive
stitching needed unlike sp500_aggregate_buyback_dollars):
  - agg_90plus_pct: aggregate "Percent of Balance 90+ Days Delinquent by
    Loan Type" (ALL column, Page 12 Data) - a STOCK measure of household
    debt distress severity across all loan types.
  - cc_flow30_pct: credit-card-specific "New Delinquent* Balances"
    (30+ days, CC column, Page 13 Data) - a FLOW measure (transition
    INTO delinquency, not the stock of already-delinquent balances),
    pre-registered as the more forward-looking and more consumer-
    discretionary-spending-sensitive of the two (credit cards are the
    most elastic/discretionary loan type, unlike mortgages/autos which
    households prioritize paying).

SCALE-CONFOUND GUARD: household delinquency rates have a strong cyclical
(not secular-growth) swing - both series spiked sharply in 2008-2010
(aggregate 90+ reached ~5% / CC flow30 reached ~9-10%+ pre-GFC-adjusted),
fell to cyclical lows by 2015-2019, then rose again 2022-2026 as pandemic
forbearance unwound. Per the standing scale-confound-guard discipline
(m2_money_supply/tic_foreign_equity_flows/buffett_indicator), both
series are z-scored vs their own 40-quarter (10y) trailing rolling
mean/std rather than compared to raw absolute levels, so a "high"
reading reflects deviation from the recent decade's OWN regime, not an
apples-to-oranges comparison against the 2008-2009 GFC extremes.

No-lookahead handling: NY Fed's own CMD databank "latest data release"
timestamps confirm quarter-end+41-day publication lag in the most
recently observed cycle (2026:Q3 data, quarter ended 2026-09-30, databank
release dated 2026-11-10 = +41 days; 2025:Q4 report similarly released
"February 2026" per its own title page, ~+41-45 days). Use a conservative
signal_date = quarter_end + 45 calendar days as the no-lookahead proxy,
same fixed-day-offset style as every other FRED/xlsx pull in this repo
(margin_debt +18d-of-following-month, gdpnow +30d, SLOOS +30d, buffett
+90d for the slower Z.1 release).

Pre-registered skeptical prior: household delinquency, like jobless
claims (closed PARTIAL/noise) and SLOOS (closed PARTIAL/noise), is a
classically COINCIDENT-to-LAGGING indicator of the credit cycle (banks/
consumers show distress only after real economic conditions have
already deteriorated) - expect this to show the same pattern as those
two closed studies rather than a genuine SHORT-horizon (1-quarter) SPX
leading signal, despite the intuitive "realized data should beat survey
data" appeal that motivated proposing it anyway.

Pre-registered hypotheses (fixed before computing any results), all vs
forward 1-quarter (fwd63) SPX return excess AND forward 1-quarter
realized-vol excess over the eligible sub-sample's own unconditional
mean:
  H1 agg_90plus_pct trailing z-score (40q/10y) level quintiles. (10 cells)
  H2 agg_90plus_pct QoQ change (level_t - level_t-1, percentage points)
     quintiles - thesis: WORSENING (QoQ rising fastest, q5) -> weaker
     forward return / higher forward vol. (10 cells)
  H3 cc_flow30_pct trailing z-score (40q/10y) level quintiles - the
     pre-registered "most discretionary-sensitive, most forward-looking"
     cut. (10 cells)
  H4 severe aggregate stress event: agg_90plus_pct z-score >= +1.5
     (unusually elevated vs own 40q trailing history) vs fwd63 ret/rv
     excess. (2 cells)
Total m = 32 cells.

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >=
2.0 full sample AND same sign in both chronological halves. NW LAG
CONVENTION: signal is quarterly, so lag is measured in SAMPLES (not
trading days) per sp500_aggregate_buyback_dollars_study.py's corrected
convention: lag=1 for a 1-quarter-ahead (fwd63) target. Bonferroni m =
number of cells with a computable NW t-stat and n>=12 (same reduced
n_min as every other quarterly study here given the severe power
ceiling); bonf_p = min(1, raw_p * m). PASS requires bonf_p < 0.10 AND
both-halves sign agreement AND (if mechanically clearing Bonferroni) a
stable result excluding the 2020 COVID quarters, same required
robustness check as gdpnow_growth_nowcast/senior_loan_officer_lending_
standards/oil_price_shock_regime. A SECOND required check for any
mechanically-PASSing cell: year-concentration (>=50% of events in the
2020+ era) and pre-2016 holdout availability (n>=4) - downgraded to
FAIL/not-credible if either fails, same discipline as initial_jobless_
claims_regime/senior_loan_officer_lending_standards. PARTIAL = clears
|t|>=2.0 but fails Bonferroni, one half disagrees, or is fragile. FAIL
otherwise. Cell minimum n=10 (lower than the usual 12: the 40q z-score
warmup eats ~7 of the 62 available quarters before H1/H3 can be
computed, leaving exactly 11/quintile - caught during dev when the
default n_min=12 silently zeroed out H1 and H3 entirely).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/household_debt_delinquency_stress_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
ZWIN = 40  # quarters (10y), trailing rolling window for z-score
# N_MIN=10 (not the usual 12): the 40q/10y z-score warmup eats ~7 of the
# 62 available quarters before H1/H3 quintiles can be computed, leaving
# sub=55 rows / 5 quintiles = 11/cell - confirmed via direct probe during
# dev (qcut produces exactly 11/quintile here, which the usual N_MIN=12
# would silently and totally exclude for BOTH H1 and H3, an empty-results
# bug caught before trusting any output).
N_MIN = 10
COVID_QUARTERS = {'2020-03-31', '2020-06-30', '2020-09-30'}  # quarter-end labels for the COVID-shock quarters


def nw_t(x, lags):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 8:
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
    spx['fwd63'] = spx['ret'].rolling(63).sum().shift(-63)
    spx['fwd63_rv'] = spx['ret'].rolling(63).std().shift(-63) * np.sqrt(252)

    g = pd.read_csv(f'{REPO}/outputs/markets/cache/household_debt_delinquency.csv', parse_dates=['quarter_end'])
    g = g.sort_values('quarter_end').reset_index(drop=True)
    g['quarter_str'] = g['quarter_end'].dt.strftime('%Y-%m-%d')
    g['signal_date'] = g['quarter_end'] + pd.Timedelta(days=45)

    # z-scores and QoQ change computed on the FULL raw series (2003+)
    # BEFORE any date filtering, so values near the 2011-05 SPX-start
    # boundary are not NaN/truncated at the window edge.
    g['agg_qoq_chg'] = g['agg_90plus_pct'].diff(1)
    g['agg_roll_mean'] = g['agg_90plus_pct'].rolling(ZWIN).mean()
    g['agg_roll_std'] = g['agg_90plus_pct'].rolling(ZWIN).std()
    g['agg_z'] = (g['agg_90plus_pct'] - g['agg_roll_mean']) / g['agg_roll_std']

    g['cc_roll_mean'] = g['cc_flow30_pct'].rolling(ZWIN).mean()
    g['cc_roll_std'] = g['cc_flow30_pct'].rolling(ZWIN).std()
    g['cc_z'] = (g['cc_flow30_pct'] - g['cc_roll_mean']) / g['cc_roll_std']

    # Guard against the merge_asof(direction='forward') lookahead-snap bug
    # documented repeatedly in this program (consumer_sentiment_extremes,
    # equity_risk_premium_fed_model, senior_loan_officer_lending_standards,
    # buffett_indicator_valuation): household_debt_delinquency.csv history
    # (2003+) predates spy_gex_daily.csv's SPX start (2011-05-02), so
    # filter BEFORE merging, not after.
    spx_min_date = spx['date'].min()
    g = g[g['signal_date'] >= spx_min_date].reset_index(drop=True)

    spx_small = spx[['date', 'fwd63', 'fwd63_rv']].sort_values('date')
    merged = pd.merge_asof(g.sort_values('signal_date'), spx_small, left_on='signal_date', right_on='date',
                            direction='forward')
    merged = merged.rename(columns={'date': 'signal_trading_date'})
    return merged


def half_split(df):
    idx_mid = len(df) // 2
    return df.iloc[:idx_mid].copy(), df.iloc[idx_mid:].copy()


def test_cell(name, family, lags, series_full, series_h1, series_h2, n_min=N_MIN):
    if len(series_full.dropna()) < n_min:
        return None
    t_full = nw_t(series_full, lags)
    t1 = nw_t(series_h1, lags) if len(series_h1.dropna()) >= 4 else np.nan
    t2 = nw_t(series_h2, lags) if len(series_h2.dropna()) >= 4 else np.nan
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())) if len(series_h1.dropna()) and len(series_h2.dropna()) else False
    return dict(hyp=name, family=family, n=int(series_full.dropna().shape[0]),
                mean=float(series_full.mean()) if len(series_full) else np.nan,
                nw_t=t_full,
                mean_H1=float(series_h1.mean()) if len(series_h1.dropna()) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2.dropna()) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def robustness_ex_covid(sub, mask_fn, col, uncond, lags):
    sub2 = sub[~sub['quarter_str'].isin(COVID_QUARTERS)]
    s2 = sub2[mask_fn(sub2)]
    if len(s2.dropna(subset=[col])) < 8:
        return np.nan
    return nw_t(s2[col] - uncond, lags)


def main():
    df = load()
    df = df.dropna(subset=['signal_trading_date', 'fwd63']).reset_index(drop=True)
    print(f'n={len(df)} quarters, HHDC quarter-end {df["quarter_end"].min().date()} -> {df["quarter_end"].max().date()}, '
          f'signal dates {df["signal_date"].min().date()} -> {df["signal_date"].max().date()}')

    rows = []
    cell_data = {}  # hyp name -> (subset_df, uncond, col) for post-hoc concentration/holdout checks

    # ---- H1: agg_90plus_pct trailing z-score level quintiles
    sub = df.dropna(subset=['agg_z']).reset_index(drop=True)
    uncond_ret = sub['fwd63'].mean()
    uncond_rv = sub['fwd63_rv'].mean()
    try:
        sub['level_q'] = pd.qcut(sub['agg_z'], 5, labels=False, duplicates='drop') + 1
    except Exception:
        sub['level_q'] = pd.qcut(sub['agg_z'].rank(method='first'), 5, labels=False) + 1
    h1, h2 = half_split(sub)
    for q in sorted(sub['level_q'].dropna().unique()):
        mask_fn = lambda d, q=q: d['level_q'] == q
        s = sub[mask_fn(sub)]
        s1 = h1[mask_fn(h1)] if 'level_q' in h1.columns else pd.Series(dtype=float)
        s2 = h2[mask_fn(h2)] if 'level_q' in h2.columns else pd.Series(dtype=float)
        r = test_cell(f'H1_aggz_q{int(q)}_fwd63ret', 'H1_agg_level', 1,
                      s['fwd63'] - uncond_ret, s1['fwd63'] - uncond_ret if len(s1) else pd.Series(dtype=float),
                      s2['fwd63'] - uncond_ret if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub, mask_fn, 'fwd63', uncond_ret, 1)
            rows.append(r)
            cell_data[r['hyp']] = (s, uncond_ret, 'fwd63')
        r = test_cell(f'H1_aggz_q{int(q)}_fwd63rv', 'H1_agg_level', 1,
                      s['fwd63_rv'] - uncond_rv, s1['fwd63_rv'] - uncond_rv if len(s1) else pd.Series(dtype=float),
                      s2['fwd63_rv'] - uncond_rv if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub, mask_fn, 'fwd63_rv', uncond_rv, 1)
            rows.append(r)
            cell_data[r['hyp']] = (s, uncond_rv, 'fwd63_rv')

    # ---- H2: agg_90plus_pct QoQ change quintiles
    sub2 = df.dropna(subset=['agg_qoq_chg']).reset_index(drop=True)
    uncond_ret2 = sub2['fwd63'].mean()
    uncond_rv2 = sub2['fwd63_rv'].mean()
    try:
        sub2['chg_q'] = pd.qcut(sub2['agg_qoq_chg'], 5, labels=False, duplicates='drop') + 1
    except Exception:
        sub2['chg_q'] = pd.qcut(sub2['agg_qoq_chg'].rank(method='first'), 5, labels=False) + 1
    h2a, h2b = half_split(sub2)
    for q in sorted(sub2['chg_q'].dropna().unique()):
        mask_fn = lambda d, q=q: d['chg_q'] == q
        s = sub2[mask_fn(sub2)]
        s1 = h2a[mask_fn(h2a)] if 'chg_q' in h2a.columns else pd.Series(dtype=float)
        s2 = h2b[mask_fn(h2b)] if 'chg_q' in h2b.columns else pd.Series(dtype=float)
        r = test_cell(f'H2_aggqoq_q{int(q)}_fwd63ret', 'H2_agg_qoq', 1,
                      s['fwd63'] - uncond_ret2, s1['fwd63'] - uncond_ret2 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63'] - uncond_ret2 if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub2, mask_fn, 'fwd63', uncond_ret2, 1)
            rows.append(r)
            cell_data[r['hyp']] = (s, uncond_ret2, 'fwd63')
        r = test_cell(f'H2_aggqoq_q{int(q)}_fwd63rv', 'H2_agg_qoq', 1,
                      s['fwd63_rv'] - uncond_rv2, s1['fwd63_rv'] - uncond_rv2 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63_rv'] - uncond_rv2 if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub2, mask_fn, 'fwd63_rv', uncond_rv2, 1)
            rows.append(r)
            cell_data[r['hyp']] = (s, uncond_rv2, 'fwd63_rv')

    # ---- H3: cc_flow30_pct trailing z-score level quintiles
    sub3 = df.dropna(subset=['cc_z']).reset_index(drop=True)
    uncond_ret3 = sub3['fwd63'].mean()
    uncond_rv3 = sub3['fwd63_rv'].mean()
    try:
        sub3['cc_q'] = pd.qcut(sub3['cc_z'], 5, labels=False, duplicates='drop') + 1
    except Exception:
        sub3['cc_q'] = pd.qcut(sub3['cc_z'].rank(method='first'), 5, labels=False) + 1
    h3a, h3b = half_split(sub3)
    for q in sorted(sub3['cc_q'].dropna().unique()):
        mask_fn = lambda d, q=q: d['cc_q'] == q
        s = sub3[mask_fn(sub3)]
        s1 = h3a[mask_fn(h3a)] if 'cc_q' in h3a.columns else pd.Series(dtype=float)
        s2 = h3b[mask_fn(h3b)] if 'cc_q' in h3b.columns else pd.Series(dtype=float)
        r = test_cell(f'H3_ccz_q{int(q)}_fwd63ret', 'H3_cc_level', 1,
                      s['fwd63'] - uncond_ret3, s1['fwd63'] - uncond_ret3 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63'] - uncond_ret3 if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub3, mask_fn, 'fwd63', uncond_ret3, 1)
            rows.append(r)
            cell_data[r['hyp']] = (s, uncond_ret3, 'fwd63')
        r = test_cell(f'H3_ccz_q{int(q)}_fwd63rv', 'H3_cc_level', 1,
                      s['fwd63_rv'] - uncond_rv3, s1['fwd63_rv'] - uncond_rv3 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63_rv'] - uncond_rv3 if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub3, mask_fn, 'fwd63_rv', uncond_rv3, 1)
            rows.append(r)
            cell_data[r['hyp']] = (s, uncond_rv3, 'fwd63_rv')

    # ---- H4: severe aggregate stress event (agg_z >= +1.5)
    ev_hi = sub[sub['agg_z'] >= 1.5]
    if len(ev_hi) >= N_MIN:
        h1e = h1[h1['agg_z'] >= 1.5] if 'agg_z' in h1.columns else pd.DataFrame()
        h2e = h2[h2['agg_z'] >= 1.5] if 'agg_z' in h2.columns else pd.DataFrame()
        r = test_cell('H4_severeStressEvent_fwd63ret', 'H4_severe_stress', 1,
                      ev_hi['fwd63'] - uncond_ret, h1e['fwd63'] - uncond_ret if len(h1e) else pd.Series(dtype=float),
                      h2e['fwd63'] - uncond_ret if len(h2e) else pd.Series(dtype=float))
        if r:
            rows.append(r)
            cell_data[r['hyp']] = (ev_hi, uncond_ret, 'fwd63')
        r = test_cell('H4_severeStressEvent_fwd63rv', 'H4_severe_stress', 1,
                      ev_hi['fwd63_rv'] - uncond_rv, h1e['fwd63_rv'] - uncond_rv if len(h1e) else pd.Series(dtype=float),
                      h2e['fwd63_rv'] - uncond_rv if len(h2e) else pd.Series(dtype=float))
        if r:
            rows.append(r)
            cell_data[r['hyp']] = (ev_hi, uncond_rv, 'fwd63_rv')
    else:
        print(f'H4 severe-stress event count ({len(ev_hi)}) below n_min={N_MIN} - skipped.')

    res = pd.DataFrame(rows)
    if 'nw_t_ex_covid' not in res.columns:
        res['nw_t_ex_covid'] = np.nan
    m = int(res['nw_t'].notna().sum())
    res['raw_p'] = res['nw_t'].apply(lambda t: 2 * (1 - sstats.norm.cdf(abs(t))) if pd.notna(t) else np.nan)
    res['bonf_p'] = (res['raw_p'] * m).clip(upper=1.0)

    def verdict_row(r):
        if pd.isna(r['nw_t']):
            return 'FAIL'
        if r['bonf_p'] < 0.10 and r['sign_agree']:
            if not pd.isna(r.get('nw_t_ex_covid', np.nan)) and abs(r['nw_t_ex_covid']) < 2.0:
                return 'PARTIAL'
            return 'PASS'
        if abs(r['nw_t']) >= 2.0:
            return 'PARTIAL'
        return 'FAIL'

    res['verdict'] = res.apply(verdict_row, axis=1)

    # ---- Post-hoc credibility downgrade for any mechanical PASS
    downgrade_notes = {}
    for idx, r in res[res['verdict'] == 'PASS'].iterrows():
        hyp = r['hyp']
        if hyp not in cell_data:
            continue
        s, uncond, col = cell_data[hyp]
        years = s['quarter_end'].dt.year
        frac_2020plus = float((years >= 2020).mean())
        pre16 = s[s['quarter_end'] < '2016-01-01']
        pre16_n = len(pre16)
        pre16_t = nw_t(pre16[col] - uncond, 1) if pre16_n >= 4 else np.nan
        fragile = (frac_2020plus >= 0.5) or (pre16_n < 4)
        downgrade_notes[hyp] = dict(frac_2020plus=frac_2020plus, pre16_n=pre16_n, pre16_t=pre16_t, fragile=fragile)
        if fragile:
            res.loc[idx, 'verdict'] = 'FAIL (fragile - concentrated in 2020+ era / no usable pre-2016 holdout, not credible)'

    res.to_csv(f'{OUT}/household_debt_delinquency_stress_results.csv', index=False)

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
    lines.append('# NY Fed Household Debt and Credit (Consumer Credit Panel/Equifax) delinquency stress vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} quarterly observations, HHDC quarter-end dates {df["quarter_end"].min().date()} to '
                  f'{df["quarter_end"].max().date()}, no-lookahead signal dates {df["signal_date"].min().date()} to '
                  f'{df["signal_date"].max().date()} (quarter_end + 45 calendar days, proxying the NY Fed\'s observed '
                  '~41-45 day publication lag - see script docstring). **Pre-registered power caveat: quarterly '
                  f'frequency gives only n={len(df)}, same recurring limitation as margin_debt/consumer_sentiment/'
                  'SLOOS/GDPNow/buffett_indicator in this program.** Both features z-scored vs their own 40-quarter '
                  '(10y) trailing mean/std to guard against the cyclical-swing scale confound (2008-2010 GFC spike '
                  'vs 2015-2019 cyclical lows vs 2022-2026 post-forbearance rise). 2020 Q1-Q3 COVID-shock quarters '
                  'excluded in a required robustness check for any cell that mechanically clears Bonferroni.')
    lines.append('')
    lines.append(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                  f'({m} had a computable NW t-stat, Bonferroni m={m}).')
    lines.append('')
    lines.append(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                  f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                  f'verdict={best["verdict"]}.')
    lines.append('')
    lines.append(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree',
                       'nw_t_ex_covid', 'verdict']].to_markdown(index=False))
    lines.append('')
    if downgrade_notes:
        lines.append('### Credibility downgrade detail for mechanically-PASSing cells')
        for hyp, dn in downgrade_notes.items():
            lines.append(f'- `{hyp}`: {dn["frac_2020plus"]*100:.0f}% of events in the 2020+ era, '
                          f'pre-2016 holdout n={dn["pre16_n"]}' +
                          (f', NW t={dn["pre16_t"]:+.2f}' if not pd.isna(dn['pre16_t']) else ' (too thin to compute)') +
                          ('. DOWNGRADED to FAIL/not credible.' if dn['fragile'] else '. Robust, kept as PASS.'))
        lines.append('')
    lines.append('')
    tail = f'OVERALL VERDICT: {overall}. '
    if overall == 'FAIL':
        tail += ('No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves sign '
                 f'agreement). Given the n={len(df)} quarterly ceiling, this FAIL is underpowered evidence, not '
                 'strong evidence against the household-credit-stress mechanism - treat as "not demonstrated with '
                 'available data" rather than "disproven", consistent with the program\'s broader pattern that '
                 'coincident/lagging macro-credit indicators (jobless claims, SLOOS) do not translate into a '
                 'short-horizon SPX timing edge. Closed - do not re-propose this exact quarterly operationalization.')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni, one half disagrees, or is fragile to '
                 'the 2020-exclusion robustness check - treat as noise given the severe quarterly power ceiling. '
                 'Not moved to backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives, both halves agree, AND stable '
                 f'excluding 2020) DESPITE the n={len(df)} quarterly power ceiling - unusually strong signal to '
                 'clear that bar this thin. Flag for backtest_strategy stage before any further action, and note '
                 'the tiny sample prominently when flagging James.')
    lines.append(tail)

    with open(f'{OUT}/household_debt_delinquency_stress_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'sign_agree', 'nw_t_ex_covid', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/household_debt_delinquency_stress_summary.md')


if __name__ == '__main__':
    main()
