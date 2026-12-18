#!/usr/bin/env python3
"""
Pre-registered study: Cboe Total/Equity Put-Call Ratio extremes vs SPX
forward returns/vol.

Thesis: classic technical-sentiment literature treats put/call ratio spikes
as contrarian-bullish (capitulation: too many puts bought, crowd over-
hedged/bearish, forward returns tend to be higher) and troughs as
contrarian-bearish (complacency: too few puts, crowd under-hedged, forward
returns tend to be lower / forward vol tends to rise from a low base).
Mechanistically distinct from every closed family in PRIOR_FINDINGS.md:
DIX (dark-pool short-volume positioning, FAILed), GEX (dealer gamma
hedging flow, PASSed for vol only), VIX9D/VIX3M term structure (vol
regime, PASSed for vol only), COT futures positioning (large-speculator/
leveraged-fund futures book, FAILed), implied correlation/dispersion
(FAILed at backtest stage) -- put/call ratio is raw retail+institutional
OPTION VOLUME positioning (how many puts vs calls traded that day), not a
dealer-hedging, futures-positioning, or implied-vol-surface variable.

DATA LIMITATION (documented up front, not hidden): Cboe's free CDN only
publishes this series through 2019-10-04 (fetchCboePutCallRatio.py stitches
three non-overlapping free archive tranches: pcratioarchive.csv 1995-2003,
totalpcarchive/indexpcarchive/equitypcarchive.csv 2003-2012, totalpc/
indexpc/equitypc.csv 2006-2019). Cboe has NOT published a free continuation
past 2019-10-04 -- post-2019 history requires a paid Cboe DataShop
subscription, and the live daily-stats page is Cloudflare-bot-gated so a
multi-year scrape is not a "moderate effort, no paywall" option. This study
therefore covers 2011-05-02 (repo's standard SPX price series start, from
spy_gex_daily.csv) through 2019-10-04 only -- the 2020-2026 modern-market
period (including COVID, the 2022 bear market, and 2025-26) is NOT tested
here. Flagged explicitly; if this family ever reaches backtest_strategy
stage, sourcing continuation data (paid DataShop or an alternate vendor)
would be required first.

Pre-registered hypotheses (fixed before computing any results):
  H1 Total P/C level:   Total put/call ratio, quintiles, vs forward 5d and
                         forward 21d SPX return, excess over unconditional
                         mean. Contrarian prior: highest-ratio quintile
                         (most fear) -> higher forward return. (10 cells)
  H2 Equity P/C level:  Equity-only put/call ratio (single-stock option
                         flow, often framed as more retail/"dumb money" --
                         literature split on contrarian vs momentum
                         interpretation), quintiles, vs forward 5d and
                         forward 21d SPX return excess. (10 cells)
  H3 Extreme crosses:   Total P/C ratio crosses above its trailing-sample
                         90th percentile (capitulation spike) and crosses
                         below its trailing-sample 10th percentile
                         (complacency trough), each vs forward 21d SPX
                         return excess. Percentile computed once over the
                         full sample (not walk-forward -- this is a
                         hypothesis test, not a backtest). (2 cells)
  H4 Vol regime:        Highest Total-P/C quintile (most fear, from H1) vs
                         forward 21d realized vol excess (contrarian
                         vol-crush thesis), and lowest Total-P/C quintile
                         (most complacent) vs forward 21d realized vol
                         excess (complacency-precedes-vol-expansion
                         thesis), same level-vs-vol split tested for GEX/
                         VIX-term/dollar-regime/ADS elsewhere in this repo.
                         (2 cells)

Pass rule (identical discipline to ads_business_conditions_surprise_study.py
/ dollar_regime_fx_study.py): Newey-West (Bartlett, 5 lags) |t| >= 2.0 on
the full sample AND same sign in both chronological halves. Bonferroni
m = number of cells with a computable NW t-stat. PASS requires bonf_p<0.10
AND both-halves sign agreement. PARTIAL = clears |t|>=2.0 but fails
Bonferroni or one half disagrees. FAIL otherwise. Any cell with n<30 is
skipped. Any cell that mechanically PASSes gets a disclosed post-hoc
robustness check (exclude the single highest-event-count year; late-period
holdout) before being trusted, same treatment as ads/dollar_regime_fx.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/cboe_putcall_ratio_extremes_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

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


def load():
    spx = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    spx = spx[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    spx['ret'] = spx['price'].pct_change()

    pcr = pd.read_csv(f'{REPO}/outputs/markets/cache/cboe_putcall_ratio.csv', parse_dates=['date'])
    pcr = pcr[['date', 'total_pc', 'index_pc', 'equity_pc']].sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(pcr, on='date', how='inner')
    df['fwd5'] = df['ret'].rolling(5).sum().shift(-5)
    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['total_pc', 'fwd5']).reset_index(drop=True)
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
    print('NOTE: data ends 2019-10-04 (free Cboe CDN coverage limit) -- 2020-2026 NOT included.')

    rows = []
    uncond_fwd5 = df['fwd5'].mean()
    uncond_fwd21 = df['fwd21'].mean()
    uncond_fwd21_rv = df['fwd21_rv'].mean()

    # ---- H1: Total P/C level quintiles
    df['total_q'] = pd.qcut(df['total_pc'], 5, labels=['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest'], duplicates='drop')
    total_cats = list(df['total_q'].cat.categories) if hasattr(df['total_q'], 'cat') else []
    for q in total_cats:
        sub = df[df['total_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'H1_totalPC_{q}_fwd5excess', 'H1_total_level',
                               sub['fwd5'] - uncond_fwd5,
                               sub1['fwd5'] - uncond_fwd5 if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd5'] - uncond_fwd5 if len(sub2) else pd.Series(dtype=float)))
        rows.append(test_cell(f'H1_totalPC_{q}_fwd21excess', 'H1_total_level',
                               sub['fwd21'] - uncond_fwd21,
                               sub1['fwd21'] - uncond_fwd21 if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd21'] - uncond_fwd21 if len(sub2) else pd.Series(dtype=float)))

    # ---- H2: Equity P/C level quintiles
    df2 = df.dropna(subset=['equity_pc']).copy()
    h1b = h1a.dropna(subset=['equity_pc']) if 'equity_pc' in h1a.columns else h1a
    h2b = h2a.dropna(subset=['equity_pc']) if 'equity_pc' in h2a.columns else h2a
    df2['equity_q'] = pd.qcut(df2['equity_pc'], 5, labels=['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest'], duplicates='drop')
    equity_cats = list(df2['equity_q'].cat.categories) if hasattr(df2['equity_q'], 'cat') else []
    for q in equity_cats:
        sub = df2[df2['equity_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1b[h1b['date'].isin(dates_q)]
        sub2 = h2b[h2b['date'].isin(dates_q)]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'H2_equityPC_{q}_fwd5excess', 'H2_equity_level',
                               sub['fwd5'] - uncond_fwd5,
                               sub1['fwd5'] - uncond_fwd5 if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd5'] - uncond_fwd5 if len(sub2) else pd.Series(dtype=float)))
        rows.append(test_cell(f'H2_equityPC_{q}_fwd21excess', 'H2_equity_level',
                               sub['fwd21'] - uncond_fwd21,
                               sub1['fwd21'] - uncond_fwd21 if len(sub1) else pd.Series(dtype=float),
                               sub2['fwd21'] - uncond_fwd21 if len(sub2) else pd.Series(dtype=float)))

    # ---- H3: extreme threshold-cross events (full-sample 10th/90th pctile)
    p10, p90 = df['total_pc'].quantile(0.10), df['total_pc'].quantile(0.90)
    df['cross_up'] = (df['total_pc'] >= p90) & (df['total_pc'].shift(1) < p90)
    df['cross_dn'] = (df['total_pc'] <= p10) & (df['total_pc'].shift(1) > p10)
    for flag, name in [('cross_up', 'H3_capitulationSpikeCross_fwd21excess'), ('cross_dn', 'H3_complacencyTroughCross_fwd21excess')]:
        ev = df[df[flag]]
        dates_ev = set(ev['date'])
        e1 = h1a[h1a['date'].isin(dates_ev)]
        e2 = h2a[h2a['date'].isin(dates_ev)]
        if len(ev) >= 15:
            rows.append(test_cell(name, 'H3_extreme',
                                   ev['fwd21'] - uncond_fwd21,
                                   e1['fwd21'] - uncond_fwd21 if len(e1) else pd.Series(dtype=float),
                                   e2['fwd21'] - uncond_fwd21 if len(e2) else pd.Series(dtype=float)))

    # ---- H4: vol regime (highest and lowest total-PC quintiles vs forward realized vol)
    if total_cats:
        for q, tag in [(total_cats[-1], 'highestQuintile'), (total_cats[0], 'lowestQuintile')]:
            sub = df[df['total_q'] == q]
            dates_w = set(sub['date'])
            sub1 = h1a[h1a['date'].isin(dates_w)]
            sub2 = h2a[h2a['date'].isin(dates_w)]
            if len(sub) >= 30:
                rows.append(test_cell(f'H4_{tag}_fwd21rv_excess', 'H4_vol',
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

    # ---- Post-hoc robustness checks on mechanically-PASSing cells (disclosed,
    # not pre-registered, same treatment as ads_business_conditions_surprise_study.py
    # and dollar_regime_fx_study.py): exclude the single highest-event-count year,
    # and a late-period (last 20%) holdout.
    robust_notes = []
    pass_idx = res.index[res['verdict'] == 'PASS'].tolist()
    for ridx in pass_idx:
        hyp = res.loc[ridx, 'hyp']
        # figure out which quintile/flag this hyp refers to by re-deriving the mask
        if hyp.startswith('H1_totalPC_'):
            qlabel = hyp.split('H1_totalPC_')[1].rsplit('_fwd', 1)[0]
            sub = df[df['total_q'] == qlabel]
            target_col = 'fwd21' if 'fwd21' in hyp else 'fwd5'
            uncond = uncond_fwd21 if target_col == 'fwd21' else uncond_fwd5
        elif hyp.startswith('H2_equityPC_'):
            qlabel = hyp.split('H2_equityPC_')[1].rsplit('_fwd', 1)[0]
            sub = df2[df2['equity_q'] == qlabel]
            target_col = 'fwd21' if 'fwd21' in hyp else 'fwd5'
            uncond = uncond_fwd21 if target_col == 'fwd21' else uncond_fwd5
        elif hyp.startswith('H3_'):
            flagcol = 'cross_up' if 'capitulation' in hyp else 'cross_dn'
            sub = df[df[flagcol]]
            target_col = 'fwd21'
            uncond = uncond_fwd21
        elif hyp.startswith('H4_'):
            qlabel = total_cats[-1] if 'highest' in hyp else total_cats[0]
            sub = df[df['total_q'] == qlabel]
            target_col = 'fwd21_rv'
            uncond = uncond_fwd21_rv
        else:
            continue

        by_year = sub['date'].dt.year.value_counts().sort_index().to_dict()
        biggest_year = max(by_year, key=by_year.get) if by_year else None
        excl_big = sub[sub['date'].dt.year != biggest_year]
        t_excl = nw_t(excl_big[target_col] - uncond)
        cutoff = df['date'].quantile(0.80)
        late = sub[sub['date'] >= cutoff]
        t_late = nw_t(late[target_col] - uncond) if len(late) >= 15 else np.nan
        frac_big = 1.0 - (len(excl_big) / len(sub) if len(sub) else 1.0)
        fragile = (pd.notna(t_excl) and abs(t_excl) < 2.0) or (pd.notna(t_late) and abs(t_late) < 2.0)
        robust_notes.append(dict(hyp=hyp, by_year=by_year, biggest_year=biggest_year, frac_biggest_year=frac_big,
                                  n_excl=len(excl_big), t_excl_biggest_year=t_excl,
                                  n_late=len(late), t_late=t_late, fragile=fragile))
        if fragile:
            res.loc[ridx, 'verdict'] = 'FAIL (fragile to single-year exclusion / weak late-period holdout, not credible)'

    res.to_csv(f'{OUT}/cboe_putcall_ratio_extremes_results.csv', index=False)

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

    with open(f'{OUT}/cboe_putcall_ratio_extremes_summary.md', 'w') as f:
        f.write('# Cboe Total/Equity Put-Call Ratio extremes vs SPX forward returns/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()}. '
                'Cboe Total/Index/Equity put-call ratio (fetchCboePutCallRatio.py, stitched from 3 free CDN '
                'archive tranches) merged onto the SPX trading calendar (spy_gex_daily.csv). '
                '**DATA LIMITATION: free Cboe coverage ends 2019-10-04 -- 2020-2026 (incl. COVID, 2022 bear '
                'market) is NOT in this test; no free continuation exists.** See script docstring for '
                'pre-registered H1-H4.\n\n')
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
                        f'event-days). Excluding that year: n={rn["n_excl"]}, NW t={rn["t_excl_biggest_year"]:+.2f} '
                        f'(vs full-sample cell NW t above). Late-period (last 20% of sample) holdout: '
                        f'n={rn["n_late"]}, NW t={rn["t_late"]:+.2f}. '
                        f'{"FRAGILE - drops below the |t|>=2.0 bar on at least one of these checks, downgraded to FAIL/not credible, same treatment as ads_business_conditions_surprise_study.py / dollar_regime_fx_study.py." if rn["fragile"] else "Robust to both checks."}\n\n')
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves '
                    'sign agreement). Total and equity put/call ratio level, extreme threshold crosses, and '
                    'the vol-regime split do not show a stable forward-return or forward-vol signature in '
                    'SPX 2011-2019 (pre-2020 only, see data limitation above).\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in '
                    'sign - treat as noise until an independent holdout or additional data confirms it. Not '
                    'moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar (Bonferroni-survives AND both halves agree) AND '
                    'survives the post-hoc robustness checks. Flag for backtest_strategy stage before any '
                    'further action -- but note the data gap: any strategy would need a paid/alternate data '
                    'source to run live past 2019.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/cboe_putcall_ratio_extremes_summary.md')


if __name__ == '__main__':
    main()
