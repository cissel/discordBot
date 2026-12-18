#!/usr/bin/env python3
"""
Pre-registered study: aggregate SEC Form 4 insider open-market purchase/sale
activity (Net Purchase Ratio, Seyhun 1988/1992 methodology) vs SPX forward
returns/vol.

Thesis: Seyhun (1988, QJE 1992) and Lakonishok & Lee (2001, RFS) find
aggregate market-wide insider Net Purchase Ratio (NPR = (purchase_$ -
sale_$) / (purchase_$ + sale_$), open-market transactions only) predicts
market-level forward returns at 1-12 month horizons -- a contrarian/
informed-trading signal. Mechanistically distinct from every closed family
in PRIOR_FINDINGS.md (dealer hedging/GEX, dark-pool/DIX, futures speculator
positioning/COT, FX flow/dollar regime, options put/call ratio, implied
correlation/dispersion, calendar/earnings-season, economic surprise/ADS,
margin debt) -- this is CORPORATE INSIDER trading activity, a completely
different class of market participant with a genuine informational edge
about their own firm's prospects.

DATA / LOOKAHEAD NOTE: aggregated from SEC's quarterly Insider Transactions
Data Sets (fetchInsiderAggregate.py) by FILING_DATE (the date each Form 4 was
actually filed with the SEC, not the underlying transaction date) -- using
filing date means no lookahead for THIS backtest (market could in principle
observe each filing the day it happened via EDGAR). A genuinely live version
of this signal would need continuous Form-4 monitoring (e.g. EDGAR full-text
search feed), not the quarterly batch files used here, since the quarterly
data sets themselves are released well after the fact -- flagged for the
backtest_strategy stage if this ever gets there, not a hypothesis-test
concern.

Open-market transactions only: TRANS_CODE='P' (purchase) and 'S' (sale),
matching Seyhun/Lakonishok-Lee -- excludes option exercises, grants/awards,
gifts, and tax-withholding dispositions, none of which reflect a
discretionary bet on the firm's prospects.

Pre-registered hypotheses (fixed before computing any results):
  H1 NPR level (trailing 21d, ~1mo):   NPR_21 = (P21-S21)/(P21+S21), dollar-
                     weighted, quintiles vs forward 21d and forward 63d SPX
                     return excess. Seyhun prior: high NPR (net buying) ->
                     higher forward return.
  H2 NPR level (trailing 126d, ~6mo, Seyhun's own window): same construction,
                     quintiles vs forward 21d/63d/126d excess. (6 cells)
  H3 NPR change:     21d change in NPR_126 (5-quintile), vs forward 21d/63d
                     excess -- rising insider buying intensity as a momentum-
                     style signal distinct from the level. (10 cells)
  H4 Extreme events: NPR_126 crosses above its trailing-sample 90th
                     percentile (highest insider buying conviction) and
                     below its 10th percentile (highest insider selling),
                     each vs forward 63d excess. (2 cells)
  H5 Vol regime:     NPR_126 lowest quintile (heaviest aggregate insider
                     SELLING, Seyhun's "distress/info-asymmetry" state) vs
                     forward 21d realized vol excess, same level-vs-vol split
                     tested for GEX/VIX-term/dollar-regime/ADS/put-call
                     elsewhere in this repo. (1 cell)

Pass rule (identical discipline to every other study in this repo): Newey-
West (Bartlett, 5 lags) |t| >= 2.0 full sample AND same sign both
chronological halves. Bonferroni m = number of cells with a computable NW
t-stat. PASS requires bonf_p<0.10 AND both-halves agreement. PARTIAL = clears
|t|>=2.0 but fails Bonferroni or one half disagrees. FAIL otherwise. Any
mechanically-PASSing cell gets a disclosed post-hoc robustness check
(exclude the single highest-event-count year; late-period holdout) before
being trusted, same treatment as every prior PASS in this repo.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/insider_transactions_aggregate_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
NW_LAGS = 5
WIN_SHORT = 21
WIN_LONG = 126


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

    ins = pd.read_csv(f'{REPO}/outputs/markets/cache/insider_aggregate.csv', parse_dates=['date'])
    ins = ins.sort_values('date').drop_duplicates('date').reset_index(drop=True)

    # merge onto the SPX trading calendar (insider filing-days are mostly a
    # superset of trading days since filings can land on weekends/holidays
    # too -- sum any such stray days into the next trading day so no
    # purchase/sale dollar volume is silently dropped)
    all_days = spx[['date']].copy()
    ins_sum = ins.set_index('date')
    # reindex insider data onto a full calendar, then roll forward any
    # non-trading-day filings onto the next trading day (no lookahead: a
    # Saturday filing becomes visible with Monday's trading day, not before)
    full_cal = pd.date_range(ins['date'].min(), ins['date'].max(), freq='D')
    ins_full = ins_sum.reindex(full_cal).fillna(0.0)
    ins_full['trading_day'] = ins_full.index.isin(set(spx['date']))
    # forward-assign each calendar day's dollars to the next trading day
    grp = ins_full['trading_day'][::-1].cumsum()[::-1]
    ins_full['grp'] = grp.values
    rolled = ins_full.groupby('grp')[['purchase_dollars', 'sale_dollars', 'purchase_count', 'sale_count']].sum()
    trading_dates = ins_full.index[ins_full['trading_day']].sort_values()
    # map group id -> trading date (grp count decreases going forward in time,
    # so the trading day itself has the highest grp index among its group)
    grp_to_date = {}
    g = ins_full['grp'].values
    idx = ins_full.index
    for i in range(len(idx)):
        if ins_full['trading_day'].iloc[i]:
            grp_to_date[g[i]] = idx[i]
    rolled = rolled.reset_index()
    rolled['date'] = rolled['grp'].map(grp_to_date)
    rolled = rolled.dropna(subset=['date'])[['date', 'purchase_dollars', 'sale_dollars', 'purchase_count', 'sale_count']]

    df = spx.merge(rolled, on='date', how='left')
    for c in ['purchase_dollars', 'sale_dollars', 'purchase_count', 'sale_count']:
        df[c] = df[c].fillna(0.0)

    df['p21'] = df['purchase_dollars'].rolling(WIN_SHORT).sum()
    df['s21'] = df['sale_dollars'].rolling(WIN_SHORT).sum()
    df['npr21'] = (df['p21'] - df['s21']) / (df['p21'] + df['s21']).replace(0, np.nan)

    df['p126'] = df['purchase_dollars'].rolling(WIN_LONG).sum()
    df['s126'] = df['sale_dollars'].rolling(WIN_LONG).sum()
    df['npr126'] = (df['p126'] - df['s126']) / (df['p126'] + df['s126']).replace(0, np.nan)
    df['npr126_chg21'] = df['npr126'].diff(WIN_SHORT)

    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd126'] = df['ret'].rolling(126).sum().shift(-126)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['npr126', 'fwd21']).reset_index(drop=True)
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


def quintile_cells(df, h1a, h2a, col, qlabels, prefix, family, targets, uncond):
    rows = []
    df = df.dropna(subset=[col]).copy()
    df['_q'] = pd.qcut(df[col], 5, labels=qlabels, duplicates='drop')
    cats = list(df['_q'].cat.categories) if hasattr(df['_q'], 'cat') else []
    for q in cats:
        sub = df[df['_q'] == q]
        dates_q = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_q)]
        sub2 = h2a[h2a['date'].isin(dates_q)]
        if len(sub) < 30:
            continue
        for tgt in targets:
            rows.append(test_cell(f'{prefix}_{q}_{tgt}excess', family,
                                   sub[tgt] - uncond[tgt],
                                   sub1[tgt] - uncond[tgt] if len(sub1) else pd.Series(dtype=float),
                                   sub2[tgt] - uncond[tgt] if len(sub2) else pd.Series(dtype=float)))
    return rows


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')

    uncond = {t: df[t].mean() for t in ['fwd21', 'fwd63', 'fwd126', 'fwd21_rv']}
    rows = []

    # H1: NPR_21 quintiles vs fwd21/fwd63
    rows += quintile_cells(df, h1a, h2a, 'npr21', ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest'],
                            'H1_npr21', 'H1_npr21_level', ['fwd21', 'fwd63'], uncond)
    # H2: NPR_126 quintiles vs fwd21/fwd63/fwd126
    rows += quintile_cells(df, h1a, h2a, 'npr126', ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest'],
                            'H2_npr126', 'H2_npr126_level', ['fwd21', 'fwd63', 'fwd126'], uncond)
    # H3: NPR_126 21d change quintiles vs fwd21/fwd63
    rows += quintile_cells(df, h1a, h2a, 'npr126_chg21', ['q1_falling', 'q2', 'q3', 'q4', 'q5_rising'],
                            'H3_nprChg', 'H3_npr_change', ['fwd21', 'fwd63'], uncond)

    # H4: extreme crosses (full-sample pctile, hypothesis-test convention)
    p10, p90 = df['npr126'].quantile(0.10), df['npr126'].quantile(0.90)
    df['cross_up'] = (df['npr126'] >= p90) & (df['npr126'].shift(1) < p90)
    df['cross_dn'] = (df['npr126'] <= p10) & (df['npr126'].shift(1) > p10)
    for flag, name in [('cross_up', 'H4_heavyBuyingCross_fwd63excess'), ('cross_dn', 'H4_heavySellingCross_fwd63excess')]:
        ev = df[df[flag]]
        dates_ev = set(ev['date'])
        e1 = h1a[h1a['date'].isin(dates_ev)]
        e2 = h2a[h2a['date'].isin(dates_ev)]
        if len(ev) >= 15:
            rows.append(test_cell(name, 'H4_extreme',
                                   ev['fwd63'] - uncond['fwd63'],
                                   e1['fwd63'] - uncond['fwd63'] if len(e1) else pd.Series(dtype=float),
                                   e2['fwd63'] - uncond['fwd63'] if len(e2) else pd.Series(dtype=float)))

    # H5: vol regime, lowest NPR126 quintile vs fwd21 RV
    df5 = df.dropna(subset=['npr126']).copy()
    df5['_q'] = pd.qcut(df5['npr126'], 5, labels=['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest'], duplicates='drop')
    if hasattr(df5['_q'], 'cat') and 'q1_lowest' in list(df5['_q'].cat.categories):
        sub = df5[df5['_q'] == 'q1_lowest']
        dates_w = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_w)]
        sub2 = h2a[h2a['date'].isin(dates_w)]
        if len(sub) >= 30:
            rows.append(test_cell('H5_lowestNPR126_fwd21rv_excess', 'H5_vol',
                                   sub['fwd21_rv'] - uncond['fwd21_rv'],
                                   sub1['fwd21_rv'] - uncond['fwd21_rv'] if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd21_rv'] - uncond['fwd21_rv'] if len(sub2) else pd.Series(dtype=float)))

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

    # post-hoc robustness on mechanical PASSes
    robust_notes = []
    for ridx in res.index[res['verdict'] == 'PASS'].tolist():
        hyp = res.loc[ridx, 'hyp']
        if hyp.startswith('H1_npr21_'):
            qlabel = hyp.split('H1_npr21_')[1].rsplit('_fwd', 1)[0]
            sub = df.dropna(subset=['npr21'])
            sub = sub[pd.qcut(sub['npr21'], 5, labels=['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest'], duplicates='drop') == qlabel]
            tgt = 'fwd63' if 'fwd63' in hyp else 'fwd21'
        elif hyp.startswith('H2_npr126_'):
            qlabel = hyp.split('H2_npr126_')[1].rsplit('_fwd', 1)[0]
            sub = df.dropna(subset=['npr126'])
            sub = sub[pd.qcut(sub['npr126'], 5, labels=['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest'], duplicates='drop') == qlabel]
            tgt = 'fwd126' if 'fwd126' in hyp else ('fwd63' if 'fwd63' in hyp else 'fwd21')
        elif hyp.startswith('H3_nprChg_'):
            qlabel = hyp.split('H3_nprChg_')[1].rsplit('_fwd', 1)[0]
            sub = df.dropna(subset=['npr126_chg21'])
            sub = sub[pd.qcut(sub['npr126_chg21'], 5, labels=['q1_falling', 'q2', 'q3', 'q4', 'q5_rising'], duplicates='drop') == qlabel]
            tgt = 'fwd63' if 'fwd63' in hyp else 'fwd21'
        elif hyp.startswith('H4_'):
            sub = df[df['cross_up' if 'heavyBuying' in hyp else 'cross_dn']]
            tgt = 'fwd63'
        elif hyp.startswith('H5_'):
            sub = df5[df5['_q'] == 'q1_lowest']
            tgt = 'fwd21_rv'
        else:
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

    res.to_csv(f'{OUT}/insider_transactions_aggregate_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/insider_transactions_aggregate_summary.md', 'w') as f:
        f.write('# Aggregate SEC Form 4 insider Net Purchase Ratio vs SPX forward returns/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()}. '
                'fetchInsiderAggregate.py aggregates open-market P/S transactions (Seyhun methodology) '
                'market-wide by FILING_DATE from SEC quarterly Insider Transactions Data Sets. '
                'See script docstring for pre-registered H1-H5.\n\n')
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
            f.write('No cell clears the pre-registered bar. Aggregate insider NPR level, change, extreme '
                    'events, and the vol-regime split do not show a stable forward-return or forward-vol '
                    'signature in SPX over this sample.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar and survives post-hoc robustness checks. Flag for '
                    'backtest_strategy stage before any further action. NOTE: a live version would need '
                    'continuous Form-4 monitoring, not the quarterly batch data used here.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/insider_transactions_aggregate_summary.md')


if __name__ == '__main__':
    main()
