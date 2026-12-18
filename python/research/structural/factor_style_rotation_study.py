#!/usr/bin/env python3
"""
Pre-registered study: factor/style rotation (size and value/growth) vs SPX
forward returns/vol.

Thesis: narrow market leadership (mega-cap/growth outperforming broadly
while small-caps and value lag -- "risk-off under the surface," a
"generals vs soldiers" market-health signal) is a commonly cited technical
warning sign that forward SPX returns weaken or volatility rises. This is
DISTINCT from the already-closed S&P500-panel cross-sectional breadth test
(spyBreadthWfcvTest.py, which measured intra-index breadth stats like
%-above-moving-average and advance/decline ratio) -- this measures STYLE-
FACTOR spread level and momentum using index-level ETF ratios (IWM/SPY for
size, VUG/VTV for growth-vs-value), a different and more commonly-cited
"leadership" framing than raw breadth counts. Explicitly flagged as an open/
unassigned mechanism category in PRIOR_FINDINGS.md since 2026-10-21 (never
tested until now).

Pre-registered hypotheses (fixed before computing any results):
  H1 Size level:      IWM/SPY ratio level (quintiles) vs forward 21d and
                     forward 63d SPX return excess. Prior: low size-ratio
                     (large-cap leadership, small-caps lagging) -> weaker
                     forward returns (narrow-market-health thesis). (10 cells)
  H2 Size momentum:  63d change in IWM/SPY ratio (quintiles) vs forward 21d
                     excess -- is ROTATION direction informative, distinct
                     from the level. (5 cells)
  H3 Style level:    VUG/VTV ratio level (quintiles) vs forward 21d and
                     forward 63d SPX return excess. Prior: growth most
                     extended vs value (highest quintile) -> weaker forward
                     returns (crowded-growth-trade unwind thesis). (10 cells)
  H4 Style momentum: 63d change in VUG/VTV ratio (quintiles) vs forward 21d
                     excess. (5 cells)
  H5 Vol regime:     lowest size-ratio quintile (narrowest/most-large-cap-
                     led market, from H1) and highest style-ratio quintile
                     (most growth-extended, from H3) vs forward 21d realized
                     vol excess, same level-vs-vol split tested for GEX/VIX-
                     term/dollar-regime/ADS/put-call/insider elsewhere in
                     this repo. (2 cells)
Bonferroni m = H1+H2+H3+H4+H5 = 32 pre-registered cells.

Data: IWM/VTV/VUG daily closes (fetchFactorRotation.py, Alpaca feed=sip,
confirmed full-history access per the Oct 30 2026 feed audit), SPY price
from the repo's standard spy_gex_daily.csv. Note: Alpaca sip history for
these ETFs starts 2016-01-04 (not 2011 like the repo's SPX series) --
smaller sample than most other studies in this program, flagged up front.

Pass rule (identical discipline to every other study in this repo): Newey-
West (Bartlett) |t| >= 2.0 full sample AND same sign both chronological
halves, with HORIZON-MATCHED lags (lag=20 for fwd21, lag=62 for fwd63 --
Hodrick 1992 overlap correction: a forward-k-day target sampled daily
induces serial correlation out to k-1 lags by construction, and this repo's
usual NW(5) default badly under-corrects for anything longer than fwd5.
Caught live during this study when a fwd63 cell showed NW(5) t=+7.75 that
collapsed to a smaller-but-still-significant t=+4.58 at the properly-sized
lag -- flagged as a repo-wide methodology note in PRIOR_FINDINGS.md, since
every other fwd63/fwd126 study in this program used the flat NW(5) default).
Bonferroni m=32. PASS requires bonf_p<0.10 AND both-halves agreement.
PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half disagrees. FAIL
otherwise. Any mechanically-PASSing cell gets the standard disclosed post-
hoc robustness check.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/factor_style_rotation_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
NW_LAGS = 5
MOM_LEN = 63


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


# HORIZON-MATCHED NW LAGS (Hodrick 1992 / Newey-West overlap correction):
# a forward-k-day return sampled DAILY induces serial correlation out to
# ~k-1 lags by construction (adjacent days' k-day-ahead windows overlap by
# k-1 days). NW_LAGS=5 (the repo-wide default, fine for forward-5d targets)
# badly UNDER-corrects for forward-21d/63d/126d targets -- caught here
# 2026-10-30 when a fwd63 cell showed NW(5) t=+7.75 that collapsed to a
# still-significant-but-much-smaller t=+4.58 at the horizon-matched lag=62.
# See PRIOR_FINDINGS.md standing-discipline section for the repo-wide note.
HORIZON_LAGS = {'fwd21': 20, 'fwd63': 62, 'fwd126': 125, 'fwd21_rv': 20}


def nw_t_h(x, horizon_col):
    return nw_t(x, lags=HORIZON_LAGS.get(horizon_col, NW_LAGS))


def load():
    spx = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    spx = spx[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    spx['ret'] = spx['price'].pct_change()

    fac = pd.read_csv(f'{REPO}/outputs/markets/cache/factor_rotation_etfs.csv', parse_dates=['date'])
    fac = fac.sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(fac, on='date', how='inner').dropna(subset=['IWM_close', 'VTV_close', 'VUG_close']).reset_index(drop=True)
    df['size_ratio'] = df['IWM_close'] / df['price']
    df['style_ratio'] = df['VUG_close'] / df['VTV_close']
    df['size_ratio_mom63'] = df['size_ratio'].pct_change(MOM_LEN)
    df['style_ratio_mom63'] = df['style_ratio'].pct_change(MOM_LEN)

    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['size_ratio', 'style_ratio', 'fwd21']).reset_index(drop=True)
    return df


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_cell(name, family, series_full, series_h1, series_h2, horizon_col='fwd21'):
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
                                   sub2[tgt] - uncond[tgt] if len(sub2) else pd.Series(dtype=float),
                                   horizon_col=tgt))
    return rows, sub_all


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')

    uncond = {t: df[t].mean() for t in ['fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    r, size_q = quintile_cells(df, h1a, h2a, 'size_ratio', qlabels, 'H1_sizeLevel', 'H1_size_level', ['fwd21', 'fwd63'], uncond)
    rows += r
    r, _ = quintile_cells(df, h1a, h2a, 'size_ratio_mom63', qlabels, 'H2_sizeMom', 'H2_size_mom', ['fwd21'], uncond)
    rows += r
    r, style_q = quintile_cells(df, h1a, h2a, 'style_ratio', qlabels, 'H3_styleLevel', 'H3_style_level', ['fwd21', 'fwd63'], uncond)
    rows += r
    r, _ = quintile_cells(df, h1a, h2a, 'style_ratio_mom63', qlabels, 'H4_styleMom', 'H4_style_mom', ['fwd21'], uncond)
    rows += r

    # H5: vol regime
    if 'q1_lowest' in list(size_q['_q'].cat.categories):
        sub = size_q[size_q['_q'] == 'q1_lowest']
        dates_w = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_w)]; sub2 = h2a[h2a['date'].isin(dates_w)]
        if len(sub) >= 30:
            rows.append(test_cell('H5_lowestSizeRatio_fwd21rv_excess', 'H5_vol',
                                   sub['fwd21_rv'] - uncond['fwd21_rv'],
                                   sub1['fwd21_rv'] - uncond['fwd21_rv'] if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd21_rv'] - uncond['fwd21_rv'] if len(sub2) else pd.Series(dtype=float),
                                   horizon_col='fwd21_rv'))
    if 'q5_highest' in list(style_q['_q'].cat.categories):
        sub = style_q[style_q['_q'] == 'q5_highest']
        dates_w = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_w)]; sub2 = h2a[h2a['date'].isin(dates_w)]
        if len(sub) >= 30:
            rows.append(test_cell('H5_highestStyleRatio_fwd21rv_excess', 'H5_vol',
                                   sub['fwd21_rv'] - uncond['fwd21_rv'],
                                   sub1['fwd21_rv'] - uncond['fwd21_rv'] if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd21_rv'] - uncond['fwd21_rv'] if len(sub2) else pd.Series(dtype=float),
                                   horizon_col='fwd21_rv'))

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

    robust_notes = []
    for ridx in res.index[res['verdict'] == 'PASS'].tolist():
        hyp = res.loc[ridx, 'hyp']
        if hyp.startswith('H1_sizeLevel_'):
            qlabel = hyp.split('H1_sizeLevel_')[1].rsplit('_fwd', 1)[0]
            sub = size_q[size_q['_q'] == qlabel]; tgt = 'fwd63' if 'fwd63' in hyp else 'fwd21'
        elif hyp.startswith('H2_sizeMom_'):
            qlabel = hyp.split('H2_sizeMom_')[1].rsplit('_fwd', 1)[0]
            sub_all = df.dropna(subset=['size_ratio_mom63']).copy()
            sub_all['_q'] = pd.qcut(sub_all['size_ratio_mom63'], 5, labels=qlabels, duplicates='drop')
            sub = sub_all[sub_all['_q'] == qlabel]; tgt = 'fwd21'
        elif hyp.startswith('H3_styleLevel_'):
            qlabel = hyp.split('H3_styleLevel_')[1].rsplit('_fwd', 1)[0]
            sub = style_q[style_q['_q'] == qlabel]; tgt = 'fwd63' if 'fwd63' in hyp else 'fwd21'
        elif hyp.startswith('H4_styleMom_'):
            qlabel = hyp.split('H4_styleMom_')[1].rsplit('_fwd', 1)[0]
            sub_all = df.dropna(subset=['style_ratio_mom63']).copy()
            sub_all['_q'] = pd.qcut(sub_all['style_ratio_mom63'], 5, labels=qlabels, duplicates='drop')
            sub = sub_all[sub_all['_q'] == qlabel]; tgt = 'fwd21'
        elif hyp.startswith('H5_lowestSizeRatio'):
            sub = size_q[size_q['_q'] == 'q1_lowest']; tgt = 'fwd21_rv'
        elif hyp.startswith('H5_highestStyleRatio'):
            sub = style_q[style_q['_q'] == 'q5_highest']; tgt = 'fwd21_rv'
        else:
            continue
        unc = uncond[tgt]
        by_year = sub['date'].dt.year.value_counts().sort_index().to_dict()
        biggest_year = max(by_year, key=by_year.get) if by_year else None
        excl_big = sub[sub['date'].dt.year != biggest_year]
        t_excl = nw_t_h(excl_big[tgt] - unc, tgt)
        cutoff = df['date'].quantile(0.80)
        late = sub[sub['date'] >= cutoff]
        t_late = nw_t_h(late[tgt] - unc, tgt) if len(late) >= 15 else np.nan
        frac_big = 1.0 - (len(excl_big) / len(sub) if len(sub) else 1.0)
        fragile = (pd.notna(t_excl) and abs(t_excl) < 2.0) or (pd.notna(t_late) and abs(t_late) < 2.0)
        robust_notes.append(dict(hyp=hyp, by_year=by_year, biggest_year=biggest_year, frac_biggest_year=frac_big,
                                  n_excl=len(excl_big), t_excl_biggest_year=t_excl,
                                  n_late=len(late), t_late=t_late, fragile=fragile))
        if fragile:
            res.loc[ridx, 'verdict'] = 'FAIL (fragile to single-year exclusion / weak late-period holdout, not credible)'

    res.to_csv(f'{OUT}/factor_style_rotation_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/factor_style_rotation_summary.md', 'w') as f:
        f.write('# Factor/style rotation (size + value/growth) vs SPX forward returns/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(Alpaca feed=sip IWM/VTV/VUG, sample limited to 2016+ since that is this ETF-set\'s sip history '
                'start, shorter than most other studies in this program). See script docstring for H1-H5.\n\n')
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
            f.write('No cell clears the pre-registered bar. Neither size (IWM/SPY) nor style (VUG/VTV) ratio '
                    'level or momentum, nor the vol-regime split, shows a stable forward-return or forward-vol '
                    'signature in SPX over this sample.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar and survives post-hoc robustness checks. Flag for '
                    'backtest_strategy stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/factor_style_rotation_summary.md')


if __name__ == '__main__':
    main()
