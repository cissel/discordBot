#!/usr/bin/env python3
"""
Pre-registered study: credit relative-strength/momentum leadership (HY vs IG)
vs SPX forward returns/vol.

Thesis ("credit leads equities" -- classic intermarket-analysis claim, cited
in technical-analysis and fixed-income-strategist literature: high-yield
credit investors are argued to be more default-sensitive / less momentum-
driven than equity investors, so HY credit should reprice risk-on/risk-off
regime shifts BEFORE equities do). This study uses the HYG/LQD price ratio
(high-yield iShares ETF over investment-grade iShares ETF) as a market-
price-based relative-strength/momentum signal, and explicitly tests for a
LEAD-TIME structure (does credit's OWN past move predict SPX's future move,
not just contemporaneous co-movement) and for DIVERGENCE/non-confirmation
events (SPX makes a new local extreme that credit does NOT confirm). This
is mechanistically and operationally DISTINCT from the already-closed HY
OAS spread LEVEL test (liquidity_sentiment family: FRED-reported ICE
BofA HY OAS spread level, a macro-credit-conditions proxy updated with a
reporting lag) -- here the signal is a same-day, market-priced ETF ratio
with no reporting lag, and the hypotheses are built around MOMENTUM/
DIVERGENCE and lead structure rather than spread LEVEL. It is also distinct
from multi_asset_trend_study.py's TSMOM-with-gold cross-asset trend test
(different asset pair, different mechanism: multi-asset trend-following vs
credit-ratio divergence).

By construction, every predictor below (ratio_gap, ratio momentum, 20d-high/
low divergence flags) at date t uses ONLY HYG/LQD/SPX data up to and
including close t; forward targets use data strictly AFTER t (no overlap,
true lead/lag, not contemporaneous correlation).

Pre-registered hypotheses (fixed before computing any results):
  H1 Level:       HYG/LQD ratio relative to its own 252-day moving average
                  (ratio_gap = ratio/dma252 - 1), quintiles, vs forward 21d
                  and forward 63d SPX return excess over the unconditional
                  mean. Prior: HY underperforming IG (ratio below its own
                  MA, "credit stress") -> weaker forward SPX returns. (10
                  cells: 5 quintiles x 2 horizons, cells with <30 obs
                  dropped)
  H2 Momentum/lead structure: trailing 21-day % change in the HYG/LQD ratio
                  (ratio_mom21), quintiles, vs forward 5d, forward 21d, and
                  forward 63d SPX return excess. Testing all three horizons
                  together is the pre-registered LEAD-TIME question: if
                  credit truly leads, the signal should be strongest at the
                  SHORT horizon (fwd5) and decay at longer horizons once
                  equities catch up, not the other way around. (up to 15
                  cells: 5 quintiles x 3 horizons)
  H3 Divergence/non-confirmation events: (a) SPX closes at a new 20-trading-
                  day high while ratio_mom21 <= 0 (credit does NOT confirm
                  the equity high -- bearish non-confirmation) vs forward
                  21d SPX return excess; (b) SPX closes at a new 20-trading-
                  day low while ratio_mom21 >= 0 (credit does NOT confirm
                  the equity low -- bullish non-confirmation) vs forward 21d
                  SPX return excess. (2 cells)
  H4 Vol regime:  lowest ratio_gap quintile (most HY-underperformance /
                  credit-stress state, from H1) and lowest ratio_mom21
                  quintile (sharpest credit deterioration, from H2) each vs
                  forward 21d SPX realized-vol excess over the unconditional
                  mean, same level/momentum-vs-vol split tested for GEX/
                  VIX-term/dollar-regime/ADS/put-call/insider elsewhere in
                  this repo. (2 cells)
Bonferroni m = number of cells with a computable NW t-stat (H1 10 + H2 up to
15 + H3 2 + H4 2 = up to 29 cells).

Data: HYG/LQD daily closes (fetchCreditRatioETFs.py, new fetch script,
Alpaca feed=sip, confirmed full-history access per the Oct 30 2026 feed
audit) merged with SPX price from the repo's standard spy_gex_daily.csv.
NOTE: Alpaca sip history for HYG/LQD via this account starts 2016-01-04 (not
back to each ETF's true inception, same limitation flagged in
factor_style_rotation_study.py for IWM/VTV/VUG) -- n~2700 trading days,
2016-2026, smaller sample than the oldest studies in this program but
in line with every other ETF-ratio study here.

Pass rule (identical discipline to every other study in this repo): Newey-
West (Bartlett) |t| >= 2.0 full sample AND same sign in both chronological
halves, with HORIZON-MATCHED NW lags (lag=5 for fwd5, lag=20 for fwd21,
lag=62 for fwd63 -- Hodrick 1992 overlap correction, same fix applied
repo-wide since factor_style_rotation_study.py). Bonferroni m = number of
cells with a computable NW t-stat. PASS requires bonf_p < 0.10 AND both-
halves sign agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one
half disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the
standard disclosed post-hoc robustness check (exclude single biggest event-
year, late-period holdout).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/credit_equity_leadership_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
NW_LAGS = 5
DMA_LEN = 252
MOM_LEN = 21
HILO_LEN = 20

HORIZON_LAGS = {'fwd5': 5, 'fwd21': 20, 'fwd63': 62, 'fwd21_rv': 20}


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


def nw_t_h(x, horizon_col):
    return nw_t(x, lags=HORIZON_LAGS.get(horizon_col, NW_LAGS))


def load():
    spx = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    spx = spx[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    spx['ret'] = spx['price'].pct_change()

    cr = pd.read_csv(f'{REPO}/outputs/markets/cache/credit_ratio_etfs.csv', parse_dates=['date'])
    cr = cr.sort_values('date').drop_duplicates('date').reset_index(drop=True)

    df = spx.merge(cr, on='date', how='inner').dropna(subset=['HYG_close', 'LQD_close']).reset_index(drop=True)
    df['ratio'] = df['HYG_close'] / df['LQD_close']
    df['dma252'] = df['ratio'].rolling(DMA_LEN, min_periods=DMA_LEN).mean()
    df['ratio_gap'] = df['ratio'] / df['dma252'] - 1.0
    df['ratio_mom21'] = df['ratio'].pct_change(MOM_LEN)

    df['spx_hi20'] = df['price'].rolling(HILO_LEN).max()
    df['spx_lo20'] = df['price'].rolling(HILO_LEN).min()
    df['new_hi20'] = df['price'] >= df['spx_hi20']
    df['new_lo20'] = df['price'] <= df['spx_lo20']

    df['fwd5'] = df['ret'].rolling(5).sum().shift(-5)
    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['dma252', 'ratio_mom21', 'fwd21']).reset_index(drop=True)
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

    uncond = {t: df[t].mean() for t in ['fwd5', 'fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # H1: level (ratio_gap quintiles) vs fwd21/fwd63
    r, gap_q = quintile_cells(df, h1a, h2a, 'ratio_gap', qlabels, 'H1_level', 'H1_level', ['fwd21', 'fwd63'], uncond)
    rows += r

    # H2: momentum/lead-structure (ratio_mom21 quintiles) vs fwd5/fwd21/fwd63
    r, mom_q = quintile_cells(df, h1a, h2a, 'ratio_mom21', qlabels, 'H2_momentum', 'H2_momentum', ['fwd5', 'fwd21', 'fwd63'], uncond)
    rows += r

    # H3: divergence / non-confirmation events
    bearish = df[df['new_hi20'] & (df['ratio_mom21'] <= 0)]
    bullish = df[df['new_lo20'] & (df['ratio_mom21'] >= 0)]
    for ev, name in [(bearish, 'H3_bearishNonConfirm_fwd21excess'), (bullish, 'H3_bullishNonConfirm_fwd21excess')]:
        dates_ev = set(ev['date'])
        e1 = h1a[h1a['date'].isin(dates_ev)]
        e2 = h2a[h2a['date'].isin(dates_ev)]
        if len(ev) >= 15:
            rows.append(test_cell(name, 'H3_divergence',
                                   ev['fwd21'] - uncond['fwd21'],
                                   e1['fwd21'] - uncond['fwd21'] if len(e1) else pd.Series(dtype=float),
                                   e2['fwd21'] - uncond['fwd21'] if len(e2) else pd.Series(dtype=float),
                                   horizon_col='fwd21'))

    # H4: vol regime
    if 'q1_lowest' in list(gap_q['_q'].cat.categories):
        sub = gap_q[gap_q['_q'] == 'q1_lowest']
        dates_w = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_w)]; sub2 = h2a[h2a['date'].isin(dates_w)]
        if len(sub) >= 30:
            rows.append(test_cell('H4_lowestRatioGap_fwd21rv_excess', 'H4_vol',
                                   sub['fwd21_rv'] - uncond['fwd21_rv'],
                                   sub1['fwd21_rv'] - uncond['fwd21_rv'] if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd21_rv'] - uncond['fwd21_rv'] if len(sub2) else pd.Series(dtype=float),
                                   horizon_col='fwd21_rv'))
    if 'q1_lowest' in list(mom_q['_q'].cat.categories):
        sub = mom_q[mom_q['_q'] == 'q1_lowest']
        dates_w = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_w)]; sub2 = h2a[h2a['date'].isin(dates_w)]
        if len(sub) >= 30:
            rows.append(test_cell('H4_lowestRatioMom21_fwd21rv_excess', 'H4_vol',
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

    # ---- Post-hoc robustness checks (disclosed, not pre-registered) on any
    # mechanically-PASSing cell: exclude the single biggest event-year, and
    # check a late-period (last 20% of sample) holdout.
    robust_notes = []
    for ridx in res.index[res['verdict'] == 'PASS'].tolist():
        hyp = res.loc[ridx, 'hyp']
        if hyp.startswith('H1_level_'):
            qlabel = hyp.split('H1_level_')[1].rsplit('_fwd', 1)[0]
            sub = gap_q[gap_q['_q'] == qlabel]; tgt = 'fwd63' if 'fwd63' in hyp else 'fwd21'
        elif hyp.startswith('H2_momentum_'):
            qlabel = hyp.split('H2_momentum_')[1].rsplit('_fwd', 1)[0]
            if hyp.endswith('fwd63excess'):
                tgt = 'fwd63'
            elif hyp.endswith('fwd21excess'):
                tgt = 'fwd21'
            else:
                tgt = 'fwd5'
            sub = mom_q[mom_q['_q'] == qlabel]
        elif hyp.startswith('H3_bearishNonConfirm'):
            sub = bearish; tgt = 'fwd21'
        elif hyp.startswith('H3_bullishNonConfirm'):
            sub = bullish; tgt = 'fwd21'
        elif hyp.startswith('H4_lowestRatioGap'):
            sub = gap_q[gap_q['_q'] == 'q1_lowest']; tgt = 'fwd21_rv'
        elif hyp.startswith('H4_lowestRatioMom21'):
            sub = mom_q[mom_q['_q'] == 'q1_lowest']; tgt = 'fwd21_rv'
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

    res.to_csv(f'{OUT}/credit_equity_leadership_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/credit_equity_leadership_summary.md', 'w') as f:
        f.write('# Credit relative-strength/momentum leadership (HYG/LQD) vs SPX forward returns/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                "(Alpaca feed=sip HYG/LQD, sample limited to 2016+ since that is this account's sip history "
                'start for these ETFs, same limitation as factor_style_rotation_study.py). See script docstring '
                'for pre-registered H1-H4.\n\n')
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
            f.write('No cell clears the pre-registered bar. Neither HYG/LQD ratio level, momentum at any of the '
                    'three tested horizons, the bearish/bullish divergence (non-confirmation) events, nor the '
                    'vol-regime split shows a stable forward-return or forward-vol signature in SPX over this '
                    'sample. The classic "credit leads equities" intermarket thesis does not show up as a usable '
                    'lead/lag signal in daily HYG/LQD-ratio price action over 2016-2026, distinct from (and no '
                    'more supported than) the already-closed HY OAS spread-level test.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar and survives post-hoc robustness checks. Flag for '
                    'backtest_strategy stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/credit_equity_leadership_summary.md')


if __name__ == '__main__':
    main()
