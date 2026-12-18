#!/usr/bin/env python3
"""
Pre-registered study: Caldara-Iacoviello-Molligo-Prestipino-Raffo daily US
Trade Policy Uncertainty (TPU) Index vs SPX forward returns/vol.

Thesis: the general Baker-Bloom-Davis Economic Policy Uncertainty index
(economic_policy_uncertainty, CLOSED FAIL) found no signal. TPU isolates a
narrower, more topical channel: newspaper coverage specifically discussing
trade policy uncertainty (tariffs, trade wars, trade agreements), not policy
uncertainty broadly. Caldara et al. (2020, JME) find TPU shocks have larger,
more persistent real effects than general EPU shocks specifically because
trade policy is firm-level-targeted (supply-chain/input-cost channel) rather
than diffuse. The 2018-2019 and 2025-2026 tariff-shock episodes are the
highest-variance TPU events in the sample and already flagged as unusual in
this program's own presidential_election_cycle study (2025 tariff shocks
swinging that study's t-stats). Daily frequency, full power (unlike the
TFF/macro monthly-quarterly cuts). Pre-registered expectation: this should
show up where general EPU showed nothing, precisely because it isolates a
more economically specific and recently volatile channel -- but the null
result for the broader EPU index is itself a reason to stay skeptical.

Data: matteoiacoviello.com/tpu.htm TPU_DAILY sheet, free CC-BY-4.0, daily
newspaper-coverage index since 2015-01-01 (fetchTradePolicyUncertainty.py).
This BOUNDS the sample to 2015-2026, shorter than this repo's usual 2011+
SPX studies -- pre-registered power caveat, though still ~2900 trading days,
far more power than any monthly/quarterly macro cut in this program.

Pre-registered hypotheses (fixed before computing any results), mirroring
economic_policy_uncertainty_study.py's structure for direct comparability:
  H1 TPU level:      TPUD_index 21d-smoothed, quintiles, vs forward 21d and
                     forward 63d SPX return excess. Ambiguous sign a priori
                     (tariff-uncertainty could either predict a risk
                     discount while live, or a relief rally once resolved)
                     -- test both directions. (10 cells)
  H2 TPU 21d change: trailing 21d change in the 21d-smoothed TPU level
                     (quintiles) vs forward 21d/63d excess -- RISING trade
                     uncertainty as a distinct momentum-style signal from
                     the level. (10 cells)
  H3 Extreme spikes: TPU (21d-smoothed) crosses above its trailing-sample
                     90th percentile (acute trade-policy-uncertainty spike,
                     e.g. a new tariff announcement) vs forward 21d/63d
                     excess. (2 cells)
  H4 Vol regime:     highest TPU quintile (from H1) vs forward 21d realized
                     vol excess -- same level-vs-vol split tested for GEX/
                     VIX-term/dollar-regime/ADS/put-call/insider/factor-
                     rotation/EPU elsewhere in this repo; the founding
                     paper's strongest claim is about investment/activity
                     disruption, which should show up as elevated realized
                     vol if it shows up in SPX at all. (1 cell)

Pass rule (identical discipline to every other study in this repo):
Newey-West (Bartlett) |t| >= 2.0 full sample AND same sign both chronological
halves, lag=20 for fwd21 targets, lag=62 for fwd63 targets (Hodrick 1992
overlap correction -- see PRIOR_FINDINGS.md standing-discipline note).
Bonferroni m = number of cells with a computable NW t-stat. PASS requires
bonf_p<0.10 AND both-halves agreement. PARTIAL = clears |t|>=2.0 but fails
Bonferroni or one half disagrees. FAIL otherwise. Any mechanically-PASSing
cell gets the standard disclosed post-hoc robustness check (exclude biggest
single year, late-period holdout).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/trade_policy_uncertainty_index_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
HORIZON_LAGS = {'fwd21': 20, 'fwd63': 62, 'fwd21_rv': 20}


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


def nw_t_h(x, horizon_col):
    return nw_t(x, HORIZON_LAGS.get(horizon_col, 5))


def load():
    spx = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    spx = spx[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    spx['ret'] = spx['price'].pct_change()

    tpu = pd.read_csv(f'{REPO}/outputs/markets/cache/tpu_index.csv', parse_dates=['date'])
    tpu = tpu.sort_values('date').drop_duplicates('date').reset_index(drop=True)
    tpu['tpu_sm21'] = tpu['tpu'].rolling(21, min_periods=15).mean()

    df = spx.merge(tpu[['date', 'tpu_sm21']], on='date', how='left')
    df['tpu_sm21'] = df['tpu_sm21'].ffill(limit=5)  # TPU is a news-day calendar series, small ffill for market holidays
    df['tpu_chg21'] = df['tpu_sm21'].diff(21)

    df['fwd21'] = df['ret'].rolling(21).sum().shift(-21)
    df['fwd63'] = df['ret'].rolling(63).sum().shift(-63)
    df['fwd21_rv'] = df['ret'].rolling(21).std().shift(-21) * np.sqrt(252)

    df = df.dropna(subset=['tpu_sm21', 'fwd21']).reset_index(drop=True)
    return df


def half_split(df):
    mid = df['date'].iloc[len(df) // 2]
    return df[df['date'] < mid], df[df['date'] >= mid]


def test_cell(name, family, series_full, series_h1, series_h2, horizon_col):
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
                                   sub2[tgt] - uncond[tgt] if len(sub2) else pd.Series(dtype=float), tgt))
    return rows, sub_all


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')

    uncond = {t: df[t].mean() for t in ['fwd21', 'fwd63', 'fwd21_rv']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []

    r, level_q = quintile_cells(df, h1a, h2a, 'tpu_sm21', qlabels, 'H1_tpuLevel', 'H1_level', ['fwd21', 'fwd63'], uncond)
    rows += r
    r, _ = quintile_cells(df, h1a, h2a, 'tpu_chg21', qlabels, 'H2_tpuChg', 'H2_change', ['fwd21', 'fwd63'], uncond)
    rows += r

    p90 = df['tpu_sm21'].quantile(0.90)
    df['cross_up'] = (df['tpu_sm21'] >= p90) & (df['tpu_sm21'].shift(1) < p90)
    ev = df[df['cross_up']]
    dates_ev = set(ev['date'])
    e1 = h1a[h1a['date'].isin(dates_ev)]; e2 = h2a[h2a['date'].isin(dates_ev)]
    for tgt in ['fwd21', 'fwd63']:
        if len(ev) >= 15:
            rows.append(test_cell(f'H3_spikeCross_{tgt}excess', 'H3_extreme',
                                   ev[tgt] - uncond[tgt],
                                   e1[tgt] - uncond[tgt] if len(e1) else pd.Series(dtype=float),
                                   e2[tgt] - uncond[tgt] if len(e2) else pd.Series(dtype=float), tgt))

    if 'q5_highest' in list(level_q['_q'].cat.categories):
        sub = level_q[level_q['_q'] == 'q5_highest']
        dates_w = set(sub['date'])
        sub1 = h1a[h1a['date'].isin(dates_w)]; sub2 = h2a[h2a['date'].isin(dates_w)]
        if len(sub) >= 30:
            rows.append(test_cell('H4_highestTPU_fwd21rv_excess', 'H4_vol',
                                   sub['fwd21_rv'] - uncond['fwd21_rv'],
                                   sub1['fwd21_rv'] - uncond['fwd21_rv'] if len(sub1) else pd.Series(dtype=float),
                                   sub2['fwd21_rv'] - uncond['fwd21_rv'] if len(sub2) else pd.Series(dtype=float), 'fwd21_rv'))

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
        if hyp.startswith('H1_tpuLevel_'):
            qlabel = hyp.split('H1_tpuLevel_')[1].rsplit('_fwd', 1)[0]
            sub = level_q[level_q['_q'] == qlabel]; tgt = 'fwd63' if 'fwd63' in hyp else 'fwd21'
        elif hyp.startswith('H2_tpuChg_'):
            qlabel = hyp.split('H2_tpuChg_')[1].rsplit('_fwd', 1)[0]
            sub_all = df.dropna(subset=['tpu_chg21']).copy()
            sub_all['_q'] = pd.qcut(sub_all['tpu_chg21'], 5, labels=qlabels, duplicates='drop')
            sub = sub_all[sub_all['_q'] == qlabel]; tgt = 'fwd63' if 'fwd63' in hyp else 'fwd21'
        elif hyp.startswith('H3_spikeCross'):
            sub = ev; tgt = 'fwd63' if 'fwd63' in hyp else 'fwd21'
        elif hyp.startswith('H4_'):
            sub = level_q[level_q['_q'] == 'q5_highest']; tgt = 'fwd21_rv'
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

    res.to_csv(f'{OUT}/trade_policy_uncertainty_index_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/trade_policy_uncertainty_index_summary.md', 'w') as f:
        f.write('# Trade Policy Uncertainty (TPU) index vs SPX forward returns/vol\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(bounded by TPU daily history start 2015-01-01, shorter than this repo\'s usual 2011+ sample). '
                'Caldara-Iacoviello-Molligo-Prestipino-Raffo daily TPU index (matteoiacoviello.com/tpu.htm), '
                '21d-smoothed, merged onto the SPX calendar. Horizon-matched NW lags applied '
                '(20 for fwd21, 62 for fwd63). See script docstring for pre-registered H1-H4.\n\n')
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
            f.write('No cell clears the pre-registered bar. TPU level, change, extreme spikes, and the '
                    'vol-regime split do not show a stable forward-return or forward-vol signature in SPX over '
                    'this sample, consistent with the already-closed general EPU index.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar and survives post-hoc robustness checks. Flag for '
                    'backtest_strategy stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/trade_policy_uncertainty_index_summary.md')


if __name__ == '__main__':
    main()
