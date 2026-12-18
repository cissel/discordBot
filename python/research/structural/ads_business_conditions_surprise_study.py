#!/usr/bin/env python3
"""
Pre-registered study: Philadelphia Fed ADS Business Conditions Index
(real-activity surprise/nowcast) vs SPX forward returns/vol.

Thesis: the ADS index (Aruoba-Diebold-Scotti) is a free, established daily
real-activity nowcast built from high-frequency macro surprise aggregation
(initial claims, payrolls, industrial production, personal income, etc),
methodologically comparable to the paid Citi Economic Surprise Index (Scotti
2013 compares the two directly). A "growth scare" (ADS level sharply
negative, or falling fast) could plausibly predict weaker/more volatile SPX
forward returns (flight-to-quality, discount-rate-down-but-earnings-down-more
dynamics), while a "boom" reading (ADS strongly positive / rising) could
plausibly predict calmer, steadier forward returns (goldilocks growth).
Distinct mechanism from every closed family in PRIOR_FINDINGS.md (calendar,
DIX, GEX, VIX term, overnight/intraday, block prints, trend/vol combo,
VRP/skew/cross-index, multi-asset trend, liquidity/sentiment, COT futures
positioning, implied correlation/dispersion, buyback blackout, treasury
auctions, margin debt/leverage cycle, broad dollar regime): this is a
macro real-activity nowcast, not a positioning/dealer-hedging/calendar/FX
variable.

Data: SPX price + forward returns from outputs/markets/cache/spy_gex_daily.csv
(2011-05-02+). ADS index level from outputs/markets/cache/ads_index.csv
(fetchAdsIndex.py, new fetch script, Philadelphia Fed "most current vintage"
xlsx, daily including weekends/holidays back to 1960; meaningful update
frequency only from ~2008 on). ADS is left-merged onto the SPX trading
calendar (ADS already publishes daily incl. non-trading days so no
forward-fill staleness issue - every SPX trading day has same-day ADS).
NOTE: using the "most current vintage" is a mild look-ahead vs the real-
time vintage a trader would have seen on that date (ADS revises historical
values as later data arrives) - no free full real-time-vintage archive
exists for this use case. Documented, not hidden; if this family ever
reaches backtest_strategy stage, real-time vintage data would need sourcing
first.

Pre-registered hypotheses (fixed before computing any results):
  H1 level regime:   ADS index level, quintiles, vs forward 5d and forward
                      21d SPX return, excess over unconditional mean. (10 cells)
  H2 5d momentum:     ADS 5-trading-day change, quintiles, vs forward 5d and
                      forward 21d SPX return excess. (10 cells)
  H3 extreme events:  ADS crosses below -1.0 (growth-scare threshold, "much
                      below trend growth" per ADS documentation) and ADS
                      crosses above +1.0 (boom threshold), each vs forward
                      21d SPX return excess. (2 cells)
  H4 vol regime:      ADS level quintile 1 (most negative / growth-scare
                      quintile, from H1) vs forward 21d SPX realized vol,
                      excess over unconditional forward 21d realized vol,
                      same level-vs-vol split tested for GEX/VIX-term/dollar
                      regime elsewhere in this repo. (1 cell)

Pass rule (identical discipline to dollar_regime_fx_study.py /
margin_debt_leverage_cycle_study.py): Newey-West (Bartlett, 5 lags) |t| >= 2.0
on the full sample AND same sign in both chronological halves. Bonferroni
m = number of cells with a computable NW t-stat. PASS requires bonf_p < 0.10
AND both-halves sign agreement. PARTIAL = clears |t|>=2.0 but fails
Bonferroni or one half disagrees. FAIL otherwise. Any cell with n<30 is
skipped (not enough data for a meaningful half-split).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/ads_business_conditions_surprise_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
NW_LAGS = 5
MOM_LEN = 5  # trading days for H2 momentum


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


def load():
    spx = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    spx = spx[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    spx['ret'] = spx['price'].pct_change()

    ads = pd.read_csv(f'{REPO}/outputs/markets/cache/ads_index.csv', parse_dates=['date'])
    ads = ads[['date', 'ads_index']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(ads, on='date', how='inner')
    df['ads_chg5'] = df['ads_index'].diff(MOM_LEN)

    df['fwd5'] = df['ret'].rolling(5).sum().shift(-5)
    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['ads_index']).reset_index(drop=True)
    # drop the tail where forward windows can't be computed
    df = df.dropna(subset=['fwd5']).reset_index(drop=True)
    return df


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_cell(name, family, series_full, series_h1, series_h2):
    t_full = nw_t(series_full)
    t1, t2 = nw_t(series_h1), nw_t(series_h2)
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())) if len(series_h1) and len(series_h2) else False
    return dict(hyp=name, family=family, n=len(series_full), mean=float(series_full.mean()) if len(series_full) else np.nan,
                nw_t=t_full, mean_H1=float(series_h1.mean()) if len(series_h1) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')

    rows = []
    uncond_fwd5 = df['fwd5'].mean()
    uncond_fwd21 = df['fwd21'].mean()
    uncond_fwd21_rv = df['fwd21_rv'].mean()

    # ---- H1: level quintiles
    df['level_q'] = pd.qcut(df['ads_index'], 5, labels=['q1_worst', 'q2', 'q3', 'q4', 'q5_best'], duplicates='drop')
    level_cats = list(df['level_q'].cat.categories) if hasattr(df['level_q'], 'cat') else []
    for q in level_cats:
        sub = df[df['level_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'H1_level_{q}_fwd5excess', 'H1_level',
                               sub['fwd5'] - uncond_fwd5,
                               sub1['fwd5'] - uncond_fwd5 if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd5'] - uncond_fwd5 if len(sub2) else pd.Series(dtype=float)))
        rows.append(test_cell(f'H1_level_{q}_fwd21excess', 'H1_level',
                               sub['fwd21'] - uncond_fwd21,
                               sub1['fwd21'] - uncond_fwd21 if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd21'] - uncond_fwd21 if len(sub2) else pd.Series(dtype=float)))

    # ---- H2: 5d change quintiles
    df2 = df.dropna(subset=['ads_chg5']).copy()
    h1b = h1a.dropna(subset=['ads_chg5']) if 'ads_chg5' in h1a.columns else h1a
    h2b = h2a.dropna(subset=['ads_chg5']) if 'ads_chg5' in h2a.columns else h2a
    df2['chg_q'] = pd.qcut(df2['ads_chg5'], 5, labels=['q1_falling', 'q2', 'q3', 'q4', 'q5_rising'], duplicates='drop')
    chg_cats = list(df2['chg_q'].cat.categories) if hasattr(df2['chg_q'], 'cat') else []
    for q in chg_cats:
        sub = df2[df2['chg_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1b[h1b['date'].isin(dates_q)]
        sub2 = h2b[h2b['date'].isin(dates_q)]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'H2_chg5_{q}_fwd5excess', 'H2_momentum',
                               sub['fwd5'] - uncond_fwd5,
                               sub1['fwd5'] - uncond_fwd5 if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd5'] - uncond_fwd5 if len(sub2) else pd.Series(dtype=float)))
        rows.append(test_cell(f'H2_chg5_{q}_fwd21excess', 'H2_momentum',
                               sub['fwd21'] - uncond_fwd21,
                               sub1['fwd21'] - uncond_fwd21 if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd21'] - uncond_fwd21 if len(sub2) else pd.Series(dtype=float)))

    # ---- H3: extreme threshold-cross events
    df['cross_dn'] = (df['ads_index'] <= -1.0) & (df['ads_index'].shift(1) > -1.0)
    df['cross_up'] = (df['ads_index'] >= 1.0) & (df['ads_index'].shift(1) < 1.0)
    for flag, name in [('cross_dn', 'H3_growthScareCross_fwd21excess'), ('cross_up', 'H3_boomCross_fwd21excess')]:
        ev = df[df[flag]]
        dates_ev = set(ev['date'])
        e1 = h1a[h1a['date'].isin(dates_ev)]
        e2 = h2a[h2a['date'].isin(dates_ev)]
        if len(ev) >= 15:
            rows.append(test_cell(name, 'H3_extreme',
                                   ev['fwd21'] - uncond_fwd21,
                                   e1['fwd21'] - uncond_fwd21 if len(e1) else pd.Series(dtype=float),
                                   e2['fwd21'] - uncond_fwd21 if len(e2) else pd.Series(dtype=float)))

    # ---- H4: vol regime (worst level quintile vs forward realized vol)
    if level_cats:
        worst = level_cats[0]
        sub = df[df['level_q'] == worst]
        dates_w = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_w)]
        sub2 = h2a[h2a['date'].isin(dates_w)]
        if len(sub) >= 30:
            rows.append(test_cell('H4_worstQuintile_fwd21rv_excess', 'H4_vol',
                                   sub['fwd21_rv'] - uncond_fwd21_rv,
                                   sub1['fwd21_rv'] - uncond_fwd21_rv if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd21_rv'] - uncond_fwd21_rv if len(sub2) else pd.Series(dtype=float)))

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

    # ---- Post-hoc robustness checks on mechanically-PASSing cells, disclosed
    # transparently (not pre-registered, but required by this repo's standing
    # discipline before trusting a threshold/quintile cell - see
    # dollar_regime_fx_study.py's treatment of its "far_below" cell).
    uncond = uncond_fwd21
    robust_notes = []
    for hyp, qlabel, qcol in [('H1_level_q5_best_fwd21excess', level_cats[-1] if level_cats else None, 'level_q'),
                               ('H2_chg5_q5_rising_fwd21excess', chg_cats[-1] if chg_cats else None, 'chg_q')]:
        row_idx = res.index[res['hyp'] == hyp]
        if len(row_idx) == 0 or res.loc[row_idx[0], 'verdict'] != 'PASS':
            continue
        src = df if qcol == 'level_q' else df2
        sub = src[src[qcol] == qlabel]
        by_year = sub['date'].dt.year.value_counts().sort_index().to_dict()
        excl_2020_21 = sub[~sub['date'].dt.year.isin([2020, 2021])]
        t_excl = nw_t(excl_2020_21['fwd21'] - uncond)
        pre16 = sub[sub['date'] < '2016-01-01']
        t_pre16 = nw_t(pre16['fwd21'] - uncond) if len(pre16) >= 15 else np.nan
        frac_2020_21 = 1.0 - len(excl_2020_21) / len(sub)
        fragile = (pd.notna(t_excl) and abs(t_excl) < 2.0) or (pd.notna(t_pre16) and abs(t_pre16) < 2.0)
        robust_notes.append(dict(hyp=hyp, by_year=by_year, frac_2020_21=frac_2020_21,
                                  n_excl=len(excl_2020_21), t_excl_2020_21=t_excl,
                                  n_pre16=len(pre16), t_pre16=t_pre16, fragile=fragile))
        if fragile:
            res.loc[row_idx[0], 'verdict'] = 'FAIL (fragile to 2020-21 exclusion / weak pre-2016 holdout, not credible)'

    res.to_csv(f'{OUT}/ads_business_conditions_surprise_results.csv', index=False)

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

    with open(f'{OUT}/ads_business_conditions_surprise_summary.md', 'w') as f:
        f.write('# Philadelphia Fed ADS Business Conditions Index vs SPX forward returns/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()}. '
                'ADS index (Philadelphia Fed, fetchAdsIndex.py, most-current-vintage xlsx) merged onto the SPX '
                'trading calendar (spy_gex_daily.csv). See script docstring for pre-registered H1-H4.\n\n')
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
                        f'{rn["frac_2020_21"]*100:.0f}% of event-days fall in 2020-2021 (COVID crash + V-shaped '
                        f'recovery, a single non-independent macro episode). Excluding 2020-2021: n={rn["n_excl"]}, '
                        f'NW t={rn["t_excl_2020_21"]:+.2f} (vs full-sample cell NW t above). '
                        f'Pre-2016 holdout: n={rn["n_pre16"]}, NW t={rn["t_pre16"]:+.2f}. '
                        f'{"FRAGILE - drops below the |t|>=2.0 bar on at least one of these checks, downgraded to FAIL/not credible, same treatment as dollar_regime_fx_study.py far_below cell." if rn["fragile"] else "Robust to both checks."}\n\n')
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves '
                    'sign agreement). ADS level, 5d momentum, extreme threshold crosses, and the vol-regime '
                    'split do not show a stable forward-return or forward-vol signature in SPX 2011-2026. '
                    'Consistent with other macro-nowcast-style variables tested in this repo (margin debt, '
                    'broad dollar direction cell) failing the same bar.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in '
                    'sign - treat as noise until an independent holdout or additional data confirms it. Not '
                    'moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar (Bonferroni-survives AND both halves agree). '
                    'Flag for backtest_strategy stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/ads_business_conditions_surprise_summary.md')


if __name__ == '__main__':
    main()
