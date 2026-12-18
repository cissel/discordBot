#!/usr/bin/env python3
"""
Pre-registered study: Bitcoin weekend/overnight return lead-lag vs SPX.

Thesis: Bitcoin trades 24/7 including weekends (confirmed via
fetchBitcoinWeekendLeadlag.py: FRED CBBTCUSD has a quote for ~28.5% of
calendar days in the last 2 years, matching the weekend-day fraction
exactly -- it is NOT business-days-only like every other series in this
program). That makes BTC's Friday-close-to-Sunday-close return a genuinely
NEW information-transmission channel this program has never been able to
test: the already-closed global_overnight_leadlag study used EWJ/EWG/FXI/EEM,
which only trade during US exchange hours and therefore cannot see anything
that happens between Friday's 4pm ET close and Monday's open at all. BTC can.
Practitioner literature (Fundstrat, Kaiko, Arcane Research) treats BTC as a
"risk appetite barometer" that sometimes telegraphs Monday equity direction
via weekend crypto-market stress/euphoria (2022 FTX-collapse weekend, 2020
COVID-crash weekend cited as examples).

PRE-REGISTERED SKEPTICAL PRIOR (stated before computing any results): BTC-SPX
correlation is well known to be regime-dependent (near-zero 2017-2019,
elevated "risk-on correlation" 2020-2022, debated/weaker since) -- so a
full-sample finding alone should NOT be trusted without checking it isn't
concentrated in just the high-correlation-regime era. H5 below tests this
directly.

Lookahead discipline: CBBTCUSD's exact daily sample time is not documented by
FRED with certainty, so the WEEKEND signal is defined strictly as the
Friday-close-to-SUNDAY-close return (not Monday), since Sunday is unambiguously
entirely before Monday's 9:30am ET equity open regardless of what time of day
CBBTCUSD samples. The target is SPX's return on the next trading day after the
weekend (usually Monday, sometimes Tuesday if Monday is a holiday) -- this is
the repo's standard 'fwd1' column computed on the Friday's own row.

NW lag convention: the SIGNAL here has WEEKLY native frequency (one weekend
observation per calendar week) even though the TARGET is measured in trading
days. Per the standing discipline's rule ("when the signal's own native
frequency is not daily ... lag = forward_horizon_in_samples -
sampling_interval_in_samples, not a trading-day count" -- see
margin_debt_leverage_cycle's and sp500_aggregate_buyback_dollars's corrections
in PRIOR_FINDINGS.md), consecutive weekend observations never overlap with
each other (each is a disjoint week), so NW lag=1 is used throughout (both for
fwd1 and fwd5 targets), not the daily-horizon day-count convention used for
calendar_effects.py-style daily signals.

Pre-registered hypotheses (fixed before computing any results):
  H1 Weekend-return quintile sort (5) vs SPX fwd1 (next trading day) return
     excess over the unconditional weekly mean. (5 cells)
  H2 Same weekend-return quintile sort (5) vs SPX fwd5 (next 5 trading days)
     return excess -- does any weekend signal persist beyond the immediate
     next session. (5 cells)
  H3 Secondary continuous-correlation-regime cut (data_source's own second
     proposed cut): BTC's own trailing-week return ending Friday close (i.e.
     the week BEFORE the weekend in question, a momentum/regime proxy
     distinct from the weekend-specific H1/H2 signal), quintile sort (5),
     vs SPX fwd5 return excess. (5 cells)
  H4 Extreme-shock events: weekend return in the bottom decile ("crash
     weekend", e.g. FTX-collapse-style) or top decile ("euphoria weekend"),
     vs SPX fwd1 AND fwd5 return excess. (2 events x 2 horizons = 4 cells)
  H5 Correlation-regime conditional test (operationalizes the pre-registered
     skeptical prior directly): restrict to H4's "crash weekend" bottom-
     decile events only, split into HIGH vs LOW trailing-52-week BTC-SPX
     weekly-return-correlation regime (correlation computed on weeks
     STRICTLY BEFORE the current week, lagged 1 week, to avoid lookahead;
     median split), vs SPX fwd1 return excess in each regime. (2 cells)
Bonferroni m = up to 5+5+5+4+2 = 21 cells (cells with n < 15 excluded, same
n_min convention as every other study in this program with event-based cells).

Pass rule (identical discipline to every other study in this program): NW
(Bartlett, lag=1 per the weekly-native-frequency rule above) |t| >= 2.0 full
sample AND same sign in both chronological halves. Bonferroni-correct across
all cells with a computable NW t-stat. PASS requires bonf_p < 0.10 AND both-
halves sign agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one
half disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the
standard disclosed post-hoc robustness check (exclude single biggest
event-year, late-period holdout) before being treated as credible.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/bitcoin_weekend_risk_leadlag_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
NW_LAG = 1  # weekly-native signal frequency, see docstring


def nw_t(x, lags=NW_LAG):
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
    spx['fwd1'] = spx['ret'].shift(-1)
    spx['fwd5'] = spx['ret'].rolling(5).sum().shift(-5)

    btc = pd.read_csv(f'{REPO}/outputs/markets/cache/bitcoin_btcusd_daily.csv', parse_dates=['date'])
    btc = btc.sort_values('date').drop_duplicates('date').reset_index(drop=True)
    btc_s = btc.set_index('date')['btc']

    fridays = spx[spx['date'].dt.weekday == 4].copy()

    def btc_on(dates):
        # exact-date lookup with +/-1 calendar day tolerance (handles the rare
        # missing-quote day); NaN if nothing within tolerance.
        out = []
        for d in dates:
            v = btc_s.get(d, np.nan)
            if pd.isna(v):
                for delta in (-1, 1):
                    v = btc_s.get(d + pd.Timedelta(days=delta), np.nan)
                    if pd.notna(v):
                        break
            out.append(v)
        return pd.Series(out, index=dates.index)

    fridays['btc_fri'] = btc_on(fridays['date'])
    fridays['btc_sun'] = btc_on(fridays['date'] + pd.Timedelta(days=2))
    fridays['btc_prevfri'] = btc_on(fridays['date'] - pd.Timedelta(days=7))

    fridays['weekend_ret'] = fridays['btc_sun'] / fridays['btc_fri'] - 1.0
    fridays['week_mom'] = fridays['btc_fri'] / fridays['btc_prevfri'] - 1.0
    # this week's SPX return (for the correlation-regime calc): previous
    # Friday's fwd5 happens to be exactly Mon-Fri of the CURRENT week for a
    # normal 5-trading-day week, so reuse that alignment directly.
    fridays['spx_week_ret'] = fridays['fwd5'].shift(1)  # prior row's fwd5 = this week's Mon-Fri SPX return

    df = fridays.dropna(subset=['weekend_ret', 'fwd1']).reset_index(drop=True)
    return df


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_cell(name, family, series_full, series_h1, series_h2):
    t_full = nw_t(series_full)
    t1 = nw_t(series_h1) if len(series_h1) else np.nan
    t2 = nw_t(series_h2) if len(series_h2) else np.nan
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
    sub_dict = {}
    for q in cats:
        sub = sub_all[sub_all['_q'] == q]
        sub_dict[q] = sub
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) < 15:
            continue
        for tgt in targets:
            rows.append(test_cell(f'{prefix}_{q}_{tgt}excess', family,
                                   sub[tgt] - uncond[tgt],
                                   sub1[tgt] - uncond[tgt] if len(sub1) else pd.Series(dtype=float),
                                   sub2[tgt] - uncond[tgt] if len(sub2) else pd.Series(dtype=float)))
    return rows, sub_dict


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} weekend observations, {df["date"].min().date()} -> {df["date"].max().date()}')

    uncond = {t: df[t].mean() for t in ['fwd1', 'fwd5']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []
    qsubs = {}

    # H1: weekend_ret quintile vs fwd1 excess
    r, subd = quintile_cells(df, h1a, h2a, 'weekend_ret', qlabels, 'H1_weekendret', 'H1_weekend_fwd1', ['fwd1'], uncond)
    rows += r
    qsubs['H1_weekendret'] = subd

    # H2: weekend_ret quintile vs fwd5 excess
    r, subd = quintile_cells(df, h1a, h2a, 'weekend_ret', qlabels, 'H2_weekendret', 'H2_weekend_fwd5', ['fwd5'], uncond)
    rows += r
    qsubs['H2_weekendret'] = subd

    # H3: trailing-week BTC momentum (ending Friday, before the weekend) vs fwd5 excess
    r, subd = quintile_cells(df, h1a, h2a, 'week_mom', qlabels, 'H3_weekmom', 'H3_momentum_fwd5', ['fwd5'], uncond)
    rows += r
    qsubs['H3_weekmom'] = subd

    # H4: extreme weekend shock events (bottom/top decile) vs fwd1 and fwd5 excess
    lo_thr = df['weekend_ret'].quantile(0.10)
    hi_thr = df['weekend_ret'].quantile(0.90)
    crash = df[df['weekend_ret'] <= lo_thr]
    euphoria = df[df['weekend_ret'] >= hi_thr]
    event_subs = {'H4_crashWeekend': crash, 'H4_euphoriaWeekend': euphoria}
    for name, ev in event_subs.items():
        dates_ev = set(ev['date'])
        e1 = h1a[h1a['date'].isin(dates_ev)]
        e2 = h2a[h2a['date'].isin(dates_ev)]
        if len(ev) >= 15:
            for tgt in ['fwd1', 'fwd5']:
                rows.append(test_cell(f'{name}_{tgt}excess', 'H4_extreme',
                                       ev[tgt] - uncond[tgt],
                                       e1[tgt] - uncond[tgt] if len(e1) else pd.Series(dtype=float),
                                       e2[tgt] - uncond[tgt] if len(e2) else pd.Series(dtype=float)))

    # H5: correlation-regime conditional test on H4's crash-weekend events
    # Trailing 52-week BTC-weekly-return vs SPX-weekly-return correlation,
    # computed only on weeks strictly before the current one (shift(1)) to
    # avoid lookahead, then median-split into HIGH vs LOW regime.
    df_sorted = df.sort_values('date').reset_index(drop=True)
    btc_week_ret = df_sorted['btc_fri'] / df_sorted['btc_prevfri'] - 1.0
    spx_week_ret = df_sorted['spx_week_ret']
    roll_corr = btc_week_ret.rolling(52).corr(spx_week_ret).shift(1)
    df_sorted['corr_regime'] = roll_corr
    med_corr = df_sorted['corr_regime'].median()
    crash_dates = set(crash['date'])
    crash_rows = df_sorted[df_sorted['date'].isin(crash_dates)].dropna(subset=['corr_regime'])
    hi_regime = crash_rows[crash_rows['corr_regime'] >= med_corr]
    lo_regime = crash_rows[crash_rows['corr_regime'] < med_corr]
    for name, ev in [('H5_crashWeekend_highCorrRegime', hi_regime), ('H5_crashWeekend_lowCorrRegime', lo_regime)]:
        dates_ev = set(ev['date'])
        e1 = h1a[h1a['date'].isin(dates_ev)]
        e2 = h2a[h2a['date'].isin(dates_ev)]
        if len(ev) >= 15:
            rows.append(test_cell(f'{name}_fwd1excess', 'H5_corrregime',
                                   ev['fwd1'] - uncond['fwd1'],
                                   e1['fwd1'] - uncond['fwd1'] if len(e1) else pd.Series(dtype=float),
                                   e2['fwd1'] - uncond['fwd1'] if len(e2) else pd.Series(dtype=float)))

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

    # ---- Post-hoc robustness checks (disclosed, not pre-registered) on any
    # mechanically-PASSing cell: exclude the single biggest event-year, and
    # check a late-period (last 20% of sample) holdout.
    robust_notes = []
    all_subs = {}
    for k, subd in qsubs.items():
        for q, sub in subd.items():
            all_subs[f'{k}_{q}'] = sub
    all_subs['H4_crashWeekend'] = crash
    all_subs['H4_euphoriaWeekend'] = euphoria
    all_subs['H5_crashWeekend_highCorrRegime'] = hi_regime
    all_subs['H5_crashWeekend_lowCorrRegime'] = lo_regime

    for ridx in res.index[res['verdict'] == 'PASS'].tolist():
        hyp = res.loc[ridx, 'hyp']
        tgt = 'fwd5' if hyp.endswith('fwd5excess') else 'fwd1'
        sub = None
        for prefix in ['H1_weekendret', 'H2_weekendret', 'H3_weekmom']:
            if hyp.startswith(prefix + '_'):
                qlabel = hyp[len(prefix) + 1:].rsplit('_fwd', 1)[0]
                key = f'{prefix}_{qlabel}'
                sub = all_subs.get(key)
                break
        if sub is None:
            for key in ['H4_crashWeekend', 'H4_euphoriaWeekend', 'H5_crashWeekend_highCorrRegime',
                        'H5_crashWeekend_lowCorrRegime']:
                if hyp.startswith(key):
                    sub = all_subs.get(key)
                    break
        if sub is None or len(sub) == 0:
            continue
        unc = uncond[tgt]
        by_year = sub['date'].dt.year.value_counts().sort_index().to_dict()
        biggest_year = max(by_year, key=by_year.get) if by_year else None
        excl_big = sub[sub['date'].dt.year != biggest_year]
        t_excl = nw_t(excl_big[tgt] - unc)
        cutoff = df['date'].quantile(0.80)
        late = sub[sub['date'] >= cutoff]
        t_late = nw_t(late[tgt] - unc) if len(late) >= 15 else np.nan
        frac_big = 1.0 - (len(excl_big) / len(sub) if len(sub) else 1.0)
        fragile = (pd.notna(t_excl) and abs(t_excl) < 2.0) or (pd.notna(t_late) and abs(t_late) < 2.0)
        robust_notes.append(dict(hyp=hyp, by_year=by_year, biggest_year=biggest_year, frac_biggest_year=frac_big,
                                  n_excl=len(excl_big), t_excl_biggest_year=t_excl,
                                  n_late=len(late), t_late=t_late, fragile=fragile))
        if fragile:
            res.loc[ridx, 'verdict'] = 'FAIL (fragile to single-year exclusion / weak late-period holdout, not credible)'

    res.to_csv(f'{OUT}/bitcoin_weekend_risk_leadlag_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/bitcoin_weekend_risk_leadlag_summary.md', 'w') as f:
        f.write('# Bitcoin weekend/overnight return lead-lag vs SPX\n\n')
        f.write(f'n={len(df)} weekend observations, {df["date"].min().date()} to {df["date"].max().date()} '
                '(FRED CBBTCUSD, confirmed to cover weekends/holidays unlike every other series in this '
                'program -- see fetchBitcoinWeekendLeadlag.py diagnostic output). See script docstring for '
                'pre-registered H1-H5 and the lookahead-discipline rationale (Friday-to-SUNDAY, not Monday).\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        f.write(res.to_markdown(index=False))
        if robust_notes:
            f.write('\n\n## Post-hoc robustness checks (disclosed, not pre-registered)\n\n')
            for rn in robust_notes:
                f.write(f'**{rn["hyp"]}**: event-weeks by year = {rn["by_year"]}. '
                        f'Biggest single year = {rn["biggest_year"]} ({rn["frac_biggest_year"]*100:.0f}% of '
                        f'event-weeks). Excluding that year: n={rn["n_excl"]}, NW t={rn["t_excl_biggest_year"]:+.2f}. '
                        f'Late-period (last 20%) holdout: n={rn["n_late"]}, NW t={rn["t_late"]:+.2f}. '
                        f'{"FRAGILE - downgraded to FAIL/not credible." if rn["fragile"] else "Robust to both checks."}\n\n')
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar. Neither the weekend-return quintile sort (fwd1 or '
                    'fwd5), the trailing-week BTC momentum cut, nor extreme crash/euphoria-weekend events show a '
                    'stable SPX return signature over this sample. The "BTC weekend move telegraphs Monday '
                    'equities" thesis does not show up as a usable lagged signal.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees, or a '
                    'mechanical PASS was downgraded by the robustness check - treat as noise. Not moved to '
                    'backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar and survives post-hoc robustness checks. Flag for '
                    'backtest_strategy stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/bitcoin_weekend_risk_leadlag_summary.md')


if __name__ == '__main__':
    main()
