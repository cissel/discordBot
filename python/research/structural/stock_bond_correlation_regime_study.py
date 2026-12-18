#!/usr/bin/env python3
"""
Pre-registered study: SPY-TLT rolling return-correlation REGIME (sign, not
level) vs SPX forward return/vol.

Thesis: the classic 60/40 diversification trade relies on stocks and long
Treasuries moving in OPPOSITE directions (negative correlation) so bonds
cushion equity drawdowns. Post-2022 literature (PIMCO, AQR, Deutsche Bank
long-run studies) argues the SIGN of trailing stock-bond correlation is
itself regime-dependent (inflation-regime driven: correlation tends
positive when inflation is the dominant macro shock, negative when growth
shocks dominate) and that a flip to POSITIVE correlation coincides with
worse equity tail risk because the "bond hedge" stops working exactly when
it's needed. This is mechanistically DISTINCT from every closed family in
this repo: not FX flow (dollar_regime_fx, closed), not yield-curve
level/slope (yield_curve_inversion_regime, closed), not multi-asset trend-
following with gold (multi_asset_trend_study, closed), not credit
relative-strength (credit_equity_leadership, closed) - this is specifically
the SIGN/regime of the SPY-TLT correlation itself, a cross-asset
co-movement structure signal, not a level/momentum signal on either asset
individually.

Pre-registered hypotheses (fixed before computing any results):
  H1 Regime level: rolling 63-trading-day (one quarter) correlation of SPX
                  daily returns vs TLT daily returns (corr63), split into
                  POSITIVE (>0, "broken diversification") vs NEGATIVE (<=0,
                  "normal diversification") regime, vs forward 21d return
                  excess, forward 63d return excess, and forward 21d
                  realized-vol excess over the unconditional mean. Prior:
                  positive-correlation regime -> weaker forward return
                  and/or higher forward vol (bond hedge not working).
                  (2 regimes x 3 targets = 6 cells)
  H2 Magnitude:   corr63 continuous quintiles (not just sign) vs forward 21d
                  return excess and forward 21d realized-vol excess, to
                  check whether the effect (if any) is a smooth magnitude
                  gradient or a step-function regime effect. (5 quintiles x
                  2 targets = 10 cells)
  H3 Transition events: the regime FLIP itself, which the "hedge breaks
                  exactly when needed" thesis is really about - (a) flip
                  from negative to positive correlation (diversification
                  BREAKDOWN event) vs forward 21d return excess and forward
                  21d vol excess; (b) flip from positive to negative
                  (diversification RESTORED event) vs the same two targets.
                  (2 events x 2 targets = 4 cells)
  H4 Window robustness: a faster 21-trading-day rolling correlation
                  (corr21) regime split (positive vs negative), vs forward
                  21d return excess and forward 21d vol excess, to check
                  the H1 regime result isn't an artifact of the specific
                  63-day window choice. (2 regimes x 2 targets = 4 cells)
Bonferroni m = number of cells with a computable NW t-stat (up to
6 + 10 + 4 + 4 = 24).

Data: SPX price from the repo's standard spy_gex_daily.csv, TLT daily
close from fetchStockBondCorr.py (new fetch script, Alpaca feed=sip).
NOTE: Alpaca sip history for TLT via this account starts 2016-01-04 (same
2016 sip-history-start limitation as factor_style_rotation_study.py's
IWM/VTV/VUG and credit_equity_leadership_study.py's HYG/LQD, despite TLT's
own inception being 2002) -- n~2700 trading days, 2016-2026.

Pass rule (identical discipline to every other study in this repo): Newey-
West (Bartlett) |t| >= 2.0 full sample AND same sign in both chronological
halves, with HORIZON-MATCHED NW lags (lag=20 for fwd21, lag=62 for fwd63 -
Hodrick 1992 overlap correction). Bonferroni m = number of cells with a
computable NW t-stat. PASS requires bonf_p < 0.10 AND both-halves sign
agreement. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise. Any mechanically-PASSing cell gets the standard
disclosed post-hoc robustness check (exclude single biggest event-year,
late-period holdout).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/stock_bond_correlation_regime_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
NW_LAGS = 5
CORR_WIN_MAIN = 63
CORR_WIN_FAST = 21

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

    tlt = pd.read_csv(f'{REPO}/outputs/markets/cache/stock_bond_corr_tlt.csv', parse_dates=['date'])
    tlt = tlt.sort_values('date').drop_duplicates('date').reset_index(drop=True)
    tlt['tlt_ret'] = tlt['TLT_close'].pct_change()

    df = spx.merge(tlt[['date', 'tlt_ret']], on='date', how='inner').dropna(subset=['ret', 'tlt_ret']).reset_index(drop=True)

    df['corr63'] = df['ret'].rolling(CORR_WIN_MAIN).corr(df['tlt_ret'])
    df['corr21'] = df['ret'].rolling(CORR_WIN_FAST).corr(df['tlt_ret'])
    df['regime63_pos'] = df['corr63'] > 0
    df['regime21_pos'] = df['corr21'] > 0

    df['fwd5'] = df['ret'].rolling(5).sum().shift(-5)
    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['corr63', 'fwd21']).reset_index(drop=True)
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


def regime_cells(df, h1a, h2a, regime_col, targets, prefix, family, uncond):
    rows = []
    sub_dict = {}
    for label, mask_val in [('positive', True), ('negative', False)]:
        sub = df[df[regime_col] == mask_val]
        sub_dict[label] = sub
        dates_s = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_s)]
        sub2 = h2a[h2a['date'].isin(dates_s)]
        if len(sub) < 30:
            continue
        for tgt in targets:
            rows.append(test_cell(f'{prefix}_{label}_{tgt}excess', family,
                                   sub[tgt] - uncond[tgt],
                                   sub1[tgt] - uncond[tgt] if len(sub1) else pd.Series(dtype=float),
                                   sub2[tgt] - uncond[tgt] if len(sub2) else pd.Series(dtype=float),
                                   horizon_col=tgt))
    return rows, sub_dict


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
    pos_frac = df['regime63_pos'].mean()
    print(f'corr63 positive-regime fraction: {pos_frac:.3f}')

    uncond = {t: df[t].mean() for t in ['fwd5', 'fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    # H1: regime level (corr63 sign) vs fwd21/fwd63/fwd21_rv
    r, regime63_d = regime_cells(df, h1a, h2a, 'regime63_pos', ['fwd21', 'fwd63', 'fwd21_rv'], 'H1_regime63', 'H1_regime', uncond)
    rows += r

    # H2: magnitude quintiles (corr63 continuous) vs fwd21/fwd21_rv
    r, corr63_q = quintile_cells(df, h1a, h2a, 'corr63', qlabels, 'H2_corr63', 'H2_magnitude', ['fwd21', 'fwd21_rv'], uncond)
    rows += r

    # H3: transition/flip events
    df['flip_to_pos'] = df['regime63_pos'] & (~df['regime63_pos'].shift(1).fillna(False).astype(bool))
    df['flip_to_neg'] = (~df['regime63_pos']) & (df['regime63_pos'].shift(1).fillna(False).astype(bool))
    flip_pos = df[df['flip_to_pos']]
    flip_neg = df[df['flip_to_neg']]
    for ev, name in [(flip_pos, 'H3_flipToPositive'), (flip_neg, 'H3_flipToNegative')]:
        dates_ev = set(ev['date'])
        e1 = h1a[h1a['date'].isin(dates_ev)]
        e2 = h2a[h2a['date'].isin(dates_ev)]
        if len(ev) >= 15:
            for tgt in ['fwd21', 'fwd21_rv']:
                rows.append(test_cell(f'{name}_{tgt}excess', 'H3_transition',
                                       ev[tgt] - uncond[tgt],
                                       e1[tgt] - uncond[tgt] if len(e1) else pd.Series(dtype=float),
                                       e2[tgt] - uncond[tgt] if len(e2) else pd.Series(dtype=float),
                                       horizon_col=tgt))

    # H4: window-robustness (corr21 fast regime) vs fwd21/fwd21_rv
    r, regime21_d = regime_cells(df, h1a, h2a, 'regime21_pos', ['fwd21', 'fwd21_rv'], 'H4_regime21', 'H4_window_robust', uncond)
    rows += r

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
        sub = None
        tgt = 'fwd21'
        if hyp.startswith('H1_regime63_'):
            label = hyp.split('H1_regime63_')[1].rsplit('_fwd', 1)[0]
            sub = regime63_d.get(label)
            tgt = 'fwd63' if hyp.endswith('fwd63excess') else ('fwd21_rv' if hyp.endswith('fwd21_rvexcess') else 'fwd21')
        elif hyp.startswith('H2_corr63_'):
            qlabel = hyp.split('H2_corr63_')[1].rsplit('_fwd', 1)[0]
            sub = corr63_q[corr63_q['_q'] == qlabel]
            tgt = 'fwd21_rv' if hyp.endswith('fwd21_rvexcess') else 'fwd21'
        elif hyp.startswith('H3_flipToPositive'):
            sub = flip_pos
            tgt = 'fwd21_rv' if hyp.endswith('fwd21_rvexcess') else 'fwd21'
        elif hyp.startswith('H3_flipToNegative'):
            sub = flip_neg
            tgt = 'fwd21_rv' if hyp.endswith('fwd21_rvexcess') else 'fwd21'
        elif hyp.startswith('H4_regime21_'):
            label = hyp.split('H4_regime21_')[1].rsplit('_fwd', 1)[0]
            sub = regime21_d.get(label)
            tgt = 'fwd21_rv' if hyp.endswith('fwd21_rvexcess') else 'fwd21'
        if sub is None or len(sub) == 0:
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

    res.to_csv(f'{OUT}/stock_bond_correlation_regime_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/stock_bond_correlation_regime_summary.md', 'w') as f:
        f.write('# SPY-TLT rolling correlation regime vs SPX forward return/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                "(Alpaca feed=sip TLT, sample limited to 2016+ since that is this account's sip history "
                'start for this ETF, same limitation as factor_style_rotation_study.py / credit_equity_leadership_study.py). '
                f'corr63 positive-regime fraction = {pos_frac:.3f}. See script docstring for pre-registered H1-H4.\n\n')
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
            f.write('No cell clears the pre-registered bar. Neither the SPY-TLT correlation regime (sign), '
                    'magnitude quintiles, regime-transition/flip events, nor the faster 21-day-window robustness '
                    'check shows a stable forward-return or forward-vol signature in SPX over this sample. The '
                    '"bond hedge breaks when correlation flips positive" thesis does not show up as a usable '
                    'signal in daily SPY/TLT return correlation over 2016-2026.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar and survives post-hoc robustness checks. Flag for '
                    'backtest_strategy stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/stock_bond_correlation_regime_summary.md')


if __name__ == '__main__':
    main()
