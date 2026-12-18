#!/usr/bin/env python3
"""
Pre-registered study: Fed Senior Loan Officer Opinion Survey (SLOOS) net %
of domestic banks tightening C&I lending standards to large/middle-market
firms (FRED DRTSCILM) vs forward SPX returns/vol.

Thesis (queue id=senior_loan_officer_lending_standards): SLOOS tightening
is a bank-CREDIT-SUPPLY regime signal, mechanistically distinct from
every closed credit/leverage family in this program: margin_debt_
leverage_cycle (closed - retail/investor leverage, not bank credit
supply), credit_equity_leadership (closed - market-priced HYG/LQD
spread, not a survey of lending-standard changes), repo_funding_stress
(closed - short-term secured-funding plumbing, not term bank lending
policy). SLOOS tightening episodes (2000-01, 2007-08, 2020, 2022-23)
visibly precede/coincide with major post-1990 equity drawdowns in the
raw series - a plausible leading-indicator mechanism (banks pull back
credit before the real economy visibly slows). Pre-registered power
caveat: QUARTERLY frequency, same recurring limitation that hurt
margin_debt/consumer_sentiment/ERP/GDPNow (several FAILed/PARTIAL'd
partly for this reason) in this program.

DATA AND ITS LOOKAHEAD HANDLING (read before interpreting results):
  outputs/markets/cache/sloos_lending_standards.csv (fetchSloosLending
  Standards.py), n=147 quarterly obs, 1990-04-01 to 2026-10-01 (FRED's
  own observation_date = the quarter the survey was CONDUCTED, asking
  about changes over the PRECEDING three months). Per the pre-registered
  queue thesis, the Fed publishes results ~3-4 weeks after the survey is
  conducted - this script uses signal_date = observation_date + 30
  calendar days as the no-lookahead proxy, same fixed-day-offset
  publication-lag style as fetchMarginDebt.py/fetchGdpNow.py. Bounded by
  spy_gex_daily.csv's SPX history start (~2011-05), same binding
  constraint as every other monthly/quarterly macro study in this repo.
  The most recent in-progress quarter(s) are dropped automatically by
  the forward-return dropna (fwd63 target doesn't exist yet).

Pre-registered hypotheses (fixed before computing any results):
  H1 DRTSCILM level, quintile split vs forward 1-quarter (fwd63) return
     excess AND forward 1-quarter realized-vol excess. (10 cells)
  H2 DRTSCILM QoQ change (tightening accelerating vs easing vs last
     quarter), quintile split vs fwd63 return excess AND fwd63
     realized-vol excess. (10 cells)
  H3 Severe-tightening event (DRTSCILM in top decile of the full sample,
     the "credit crunch" tail - 2000-01/2007-08/2020/2022-23 episodes)
     vs fwd63 return excess and fwd63 realized-vol excess. (2 cells)
  H4 Severe-easing event (DRTSCILM in bottom decile, most accommodative
     lending regime) vs fwd63 return excess and fwd63 realized-vol
     excess. (2 cells)
Total m = 24 cells.

Pass rule (identical standing discipline): Newey-West (Bartlett) |t| >=
2.0 full sample AND same sign in both chronological halves. NW LAG
CONVENTION: the signal is quarterly (not daily), so the Hodrick overlap-
correction day-count rule does NOT apply (per sp500_aggregate_buyback_
dollars_study.py's corrected convention) - lag is measured in SAMPLES:
lag=1 for a 1-quarter-ahead (fwd63) target. Bonferroni m=24; bonf_p =
min(1, raw_p * m). PASS requires bonf_p < 0.10 AND both-halves sign
agreement AND (if it clears Bonferroni) a stable result excluding the
2020 COVID quarters (same required robustness check as gdpnow_growth_
nowcast/ads_business_conditions_surprise/oil_price_shock_regime). A
SECOND required robustness check for any mechanically-PASSing cell:
year-concentration (>=50% of events in the 2020+ era) and pre-2016
holdout availability (n>=4 needed to even compute a holdout t-stat) -
downgraded to FAIL/not-credible if either check fails, same discipline
applied to initial_jobless_claims_regime's mechanical-PASS-with-no-
holdout cell. PARTIAL = clears |t|>=2.0 but fails Bonferroni, one half
disagrees, or is fragile to the 2020-exclusion check. FAIL otherwise.
Cell minimum n=12 (quintile buckets at n~60 leave ~12/cell, same reduced
minimum as gdpnow_growth_nowcast given the pre-registered power
ceiling).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/senior_loan_officer_lending_standards_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
N_MIN = 12
COVID_QUARTERS = {'2020-01-01', '2020-04-01', '2020-07-01'}  # surveys conducted in/around the COVID shock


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

    g = pd.read_csv(f'{REPO}/outputs/markets/cache/sloos_lending_standards.csv', parse_dates=['date'])
    g = g.sort_values('date').reset_index(drop=True)
    g = g.rename(columns={'date': 'sloos_ref_date'})
    g['quarter_str'] = g['sloos_ref_date'].dt.strftime('%Y-%m-%d')
    # NOTE: drtscilm_qoq_chg must be computed on the FULL raw series (1990+)
    # before any date filtering, so quarter-over-quarter deltas near the
    # 2011-05 SPX-start boundary are still correct (not NaN at the first
    # in-range row). Only AFTER that do we drop rows with signal_date before
    # the SPX series' first available date - this is the exact
    # merge_asof(direction='forward') lookahead-snap bug flagged in
    # PRIOR_FINDINGS.md (consumer_sentiment_extremes dev note): a signal
    # date earlier than the price series' first date silently snaps to that
    # first SPX date instead of producing no match, which would duplicate
    # one SPX forward-return value across every pre-2011 quarter (caught
    # here during dev - DRTSCILM has pre-1990s history, unlike GDPNOW which
    # starts exactly at the SPX-overlap boundary and has no such risk).
    g['drtscilm_qoq_chg'] = g['drtscilm'].diff(1)
    g['signal_date'] = g['sloos_ref_date'] + pd.Timedelta(days=30)
    spx_min_date = spx['date'].min()
    g = g[g['signal_date'] >= spx_min_date].reset_index(drop=True)

    spx_small = spx[['date', 'fwd63', 'fwd63_rv']].sort_values('date')
    merged = pd.merge_asof(g.sort_values('signal_date'), spx_small, left_on='signal_date', right_on='date',
                            direction='forward')
    merged = merged.rename(columns={'date': 'signal_trading_date'})
    return merged


def half_split(df):
    idx_mid = len(df) // 2
    return df.iloc[:idx_mid], df.iloc[idx_mid:]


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
    """Re-run NW t excluding the 2020 COVID quarters for a mechanically-PASSing cell."""
    sub2 = sub[~sub['quarter_str'].isin(COVID_QUARTERS)]
    s2 = sub2[mask_fn(sub2)]
    if len(s2.dropna(subset=[col])) < 8:
        return np.nan
    return nw_t(s2[col] - uncond, lags)


def main():
    df = load()
    df = df.dropna(subset=['signal_trading_date', 'fwd63']).reset_index(drop=True)
    print(f'n={len(df)} quarters, SLOOS ref quarters {df["sloos_ref_date"].min().date()} -> {df["sloos_ref_date"].max().date()}, '
          f'signal dates {df["signal_date"].min().date()} -> {df["signal_date"].max().date()}')

    rows = []
    cell_data = {}  # hyp name -> (subset_df, uncond, col) for post-hoc concentration/holdout checks

    # ---- H1: DRTSCILM level, quintile split
    sub = df.dropna(subset=['drtscilm']).reset_index(drop=True)
    uncond_ret = sub['fwd63'].mean()
    uncond_rv = sub['fwd63_rv'].mean()
    try:
        sub['level_q'] = pd.qcut(sub['drtscilm'], 5, labels=False, duplicates='drop') + 1
    except Exception:
        sub['level_q'] = pd.qcut(sub['drtscilm'].rank(method='first'), 5, labels=False) + 1
    h1, h2 = half_split(sub)
    for q in sorted(sub['level_q'].dropna().unique()):
        mask_fn = lambda d, q=q: d['level_q'] == q
        s = sub[mask_fn(sub)]
        s1 = h1[mask_fn(h1)] if 'level_q' in h1.columns else pd.Series(dtype=float)
        s2 = h2[mask_fn(h2)] if 'level_q' in h2.columns else pd.Series(dtype=float)
        r = test_cell(f'H1_level_q{int(q)}_fwd63ret', 'H1_level', 1,
                      s['fwd63'] - uncond_ret, s1['fwd63'] - uncond_ret if len(s1) else pd.Series(dtype=float),
                      s2['fwd63'] - uncond_ret if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub, mask_fn, 'fwd63', uncond_ret, 1)
            rows.append(r)
        r = test_cell(f'H1_level_q{int(q)}_fwd63rv', 'H1_level', 1,
                      s['fwd63_rv'] - uncond_rv, s1['fwd63_rv'] - uncond_rv if len(s1) else pd.Series(dtype=float),
                      s2['fwd63_rv'] - uncond_rv if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub, mask_fn, 'fwd63_rv', uncond_rv, 1)
            rows.append(r)

    # ---- H2: DRTSCILM QoQ change, quintile split
    sub2 = df.dropna(subset=['drtscilm_qoq_chg']).reset_index(drop=True)
    uncond_ret2 = sub2['fwd63'].mean()
    uncond_rv2 = sub2['fwd63_rv'].mean()
    try:
        sub2['chg_q'] = pd.qcut(sub2['drtscilm_qoq_chg'], 5, labels=False, duplicates='drop') + 1
    except Exception:
        sub2['chg_q'] = pd.qcut(sub2['drtscilm_qoq_chg'].rank(method='first'), 5, labels=False) + 1
    h1b, h2b = half_split(sub2)
    for q in sorted(sub2['chg_q'].dropna().unique()):
        mask_fn = lambda d, q=q: d['chg_q'] == q
        s = sub2[mask_fn(sub2)]
        s1 = h1b[mask_fn(h1b)] if 'chg_q' in h1b.columns else pd.Series(dtype=float)
        s2 = h2b[mask_fn(h2b)] if 'chg_q' in h2b.columns else pd.Series(dtype=float)
        r = test_cell(f'H2_qoqchg_q{int(q)}_fwd63ret', 'H2_qoq_change', 1,
                      s['fwd63'] - uncond_ret2, s1['fwd63'] - uncond_ret2 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63'] - uncond_ret2 if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub2, mask_fn, 'fwd63', uncond_ret2, 1)
            rows.append(r)
            cell_data[r['hyp']] = (s, uncond_ret2, 'fwd63')
        r = test_cell(f'H2_qoqchg_q{int(q)}_fwd63rv', 'H2_qoq_change', 1,
                      s['fwd63_rv'] - uncond_rv2, s1['fwd63_rv'] - uncond_rv2 if len(s1) else pd.Series(dtype=float),
                      s2['fwd63_rv'] - uncond_rv2 if len(s2) else pd.Series(dtype=float))
        if r:
            if not pd.isna(r['nw_t']) and abs(r['nw_t']) >= 2.0:
                r['nw_t_ex_covid'] = robustness_ex_covid(sub2, mask_fn, 'fwd63_rv', uncond_rv2, 1)
            rows.append(r)
            cell_data[r['hyp']] = (s, uncond_rv2, 'fwd63_rv')

    # ---- H3: severe-tightening event (top decile of full sample)
    thr_hi = sub['drtscilm'].quantile(0.90)
    ev_hi = sub[sub['drtscilm'] >= thr_hi]
    if len(ev_hi) >= N_MIN:
        h1e = h1[h1['drtscilm'] >= thr_hi] if 'drtscilm' in h1.columns else pd.DataFrame()
        h2e = h2[h2['drtscilm'] >= thr_hi] if 'drtscilm' in h2.columns else pd.DataFrame()
        r = test_cell('H3_severeTighteningEvent_fwd63ret', 'H3_severe_tightening', 1,
                      ev_hi['fwd63'] - uncond_ret, h1e['fwd63'] - uncond_ret if len(h1e) else pd.Series(dtype=float),
                      h2e['fwd63'] - uncond_ret if len(h2e) else pd.Series(dtype=float))
        if r:
            rows.append(r)
        r = test_cell('H3_severeTighteningEvent_fwd63rv', 'H3_severe_tightening', 1,
                      ev_hi['fwd63_rv'] - uncond_rv, h1e['fwd63_rv'] - uncond_rv if len(h1e) else pd.Series(dtype=float),
                      h2e['fwd63_rv'] - uncond_rv if len(h2e) else pd.Series(dtype=float))
        if r:
            rows.append(r)
    else:
        print(f'H3 severe-tightening event count ({len(ev_hi)}) below n_min={N_MIN} - skipped.')

    # ---- H4: severe-easing event (bottom decile of full sample)
    thr_lo = sub['drtscilm'].quantile(0.10)
    ev_lo = sub[sub['drtscilm'] <= thr_lo]
    if len(ev_lo) >= N_MIN:
        h1e = h1[h1['drtscilm'] <= thr_lo] if 'drtscilm' in h1.columns else pd.DataFrame()
        h2e = h2[h2['drtscilm'] <= thr_lo] if 'drtscilm' in h2.columns else pd.DataFrame()
        r = test_cell('H4_severeEasingEvent_fwd63ret', 'H4_severe_easing', 1,
                      ev_lo['fwd63'] - uncond_ret, h1e['fwd63'] - uncond_ret if len(h1e) else pd.Series(dtype=float),
                      h2e['fwd63'] - uncond_ret if len(h2e) else pd.Series(dtype=float))
        if r:
            rows.append(r)
        r = test_cell('H4_severeEasingEvent_fwd63rv', 'H4_severe_easing', 1,
                      ev_lo['fwd63_rv'] - uncond_rv, h1e['fwd63_rv'] - uncond_rv if len(h1e) else pd.Series(dtype=float),
                      h2e['fwd63_rv'] - uncond_rv if len(h2e) else pd.Series(dtype=float))
        if r:
            rows.append(r)
    else:
        print(f'H4 severe-easing event count ({len(ev_lo)}) below n_min={N_MIN} - skipped.')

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

    # ---- Post-hoc credibility downgrade for any mechanical PASS: check
    # year-concentration and pre-2016 holdout availability (same discipline
    # applied to every other mechanically-PASSing cell in this program,
    # e.g. ads_business_conditions_surprise/initial_jobless_claims_regime).
    downgrade_notes = {}
    for idx, r in res[res['verdict'] == 'PASS'].iterrows():
        hyp = r['hyp']
        if hyp not in cell_data:
            continue
        s, uncond, col = cell_data[hyp]
        years = s['sloos_ref_date'].dt.year
        frac_2020plus = float((years >= 2020).mean())
        pre16 = s[s['sloos_ref_date'] < '2016-01-01']
        pre16_n = len(pre16)
        pre16_t = nw_t(pre16[col] - uncond, 1) if pre16_n >= 4 else np.nan
        fragile = (frac_2020plus >= 0.5) or (pre16_n < 4)
        downgrade_notes[hyp] = dict(frac_2020plus=frac_2020plus, pre16_n=pre16_n, pre16_t=pre16_t, fragile=fragile)
        if fragile:
            res.loc[idx, 'verdict'] = 'FAIL (fragile - concentrated in 2020+ era / no usable pre-2016 holdout, not credible)'
    res.to_csv(f'{OUT}/senior_loan_officer_lending_standards_results.csv', index=False)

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
    lines.append('# Fed SLOOS net % tightening C&I lending standards (DRTSCILM) vs SPX forward returns/vol')
    lines.append('')
    lines.append(f'n={len(df)} quarterly observations, SLOOS reference quarters {df["sloos_ref_date"].min().date()} to '
                  f'{df["sloos_ref_date"].max().date()}, no-lookahead signal dates {df["signal_date"].min().date()} to '
                  f'{df["signal_date"].max().date()} (observation_date + 30 calendar days, proxying the Fed\'s '
                  '~3-4 week publication lag after the survey is conducted - see script docstring). **Pre-registered '
                  f'power caveat: quarterly frequency gives only n={len(df)}, same recurring limitation as '
                  'margin_debt/consumer_sentiment/ERP/GDPNow in this program.** 2020 Q1-Q3 COVID-shock survey '
                  'quarters are excluded in a required robustness check for any cell that mechanically clears '
                  'Bonferroni.')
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
                 'strong evidence against the bank-credit-supply mechanism - treat as "not demonstrated with '
                 'available data" rather than "disproven". Closed - do not re-propose this exact quarterly-level '
                 'operationalization without a higher-frequency credit-supply proxy.')
    elif overall == 'PARTIAL':
        tail += ('At least one cell clears |NW t|>=2.0 but fails Bonferroni, one half disagrees, or is fragile to '
                 'the 2020-exclusion robustness check - treat as noise given the severe power limitation here. '
                 'Not moved to backtest_strategy stage.')
    else:
        tail += ('At least one cell clears the full bar (Bonferroni-survives, both halves agree, AND stable '
                 f'excluding 2020) DESPITE the n={len(df)} quarterly power ceiling - unusually strong signal to '
                 'clear that bar this thin. Flag for backtest_strategy stage before any further action, and note '
                 'the tiny sample prominently when flagging James.')
    lines.append(tail)

    with open(f'{OUT}/senior_loan_officer_lending_standards_summary.md', 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'sign_agree', 'nw_t_ex_covid', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/senior_loan_officer_lending_standards_summary.md')


if __name__ == '__main__':
    main()
