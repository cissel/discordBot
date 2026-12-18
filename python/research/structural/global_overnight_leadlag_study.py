#!/usr/bin/env python3
"""
Pre-registered study: global overnight lead-lag (EWJ/EWG/FXI/EEM) vs SPX
next-day return.

Thesis: US-listed ETF proxies for major non-US markets (EWJ Japan, EWG
Germany, FXI China, EEM broad EM) trade during US hours, so their own
close-to-close return on day t is dominated by information that arrived
overnight relative to the PRIOR US close (the Asia/Europe session plus any
after-hours news) -- a classic intermarket "does Asia/Europe lead the US"
contagion/risk-sentiment-transmission claim. Mechanistically distinct from
every closed family in this repo: not a US-only flow/positioning/calendar
mechanism (calendar_effects, COT/TFF x3, margin debt, dollar regime, repo
stress, etc. all closed) -- this is specifically CROSS-BORDER overnight
information transmission via foreign-market ETF proxies. To respect timing
and avoid lookahead, the signal is each ETF's OWN close-to-close return on
day t (fully realized and tradeable information by the 4pm ET close), and
the target is SPX's return on day t+1 (the next full trading session) --
i.e. a genuine lagged (not contemporaneous) test, per the pre-registered
design in EDGE_CANDIDATES_QUEUE.json's data_source field.

Pre-registered hypotheses (fixed before computing any results):
  H1 Individual-ETF quintile sort: each ETF's lag-1 daily return (5
     quintiles) vs SPX next-day (fwd1) return excess over the unconditional
     mean. 4 ETFs x 5 quintiles = 20 cells.
  H2 Composite "global risk" basket: equal-weighted z-score average of the
     4 ETFs' lag-1 daily returns, quintile sort, vs SPX fwd1 AND fwd5
     return excess (checking whether a pooled cross-border signal decays
     immediately or persists a few days). 5 quintiles x 2 horizons = 10
     cells.
  H3 Extreme-shock events: composite basket in the bottom decile (sharp
     global risk-off day) or top decile (sharp global risk-on day) vs SPX
     fwd1 and fwd5 return excess -- contagion literature argues lead-lag
     effects concentrate in large moves, not typical daily noise. 2 events
     x 2 horizons = 4 cells.
Bonferroni m = number of cells with a computable NW t-stat (up to
20 + 10 + 4 = 34).

Data: SPX price from the repo's standard spy_gex_daily.csv, EWJ/EWG/FXI/EEM
daily close from fetchGlobalOvernightLeadlag.py (new fetch script, Alpaca
feed=sip). NOTE: Alpaca sip history for these ETFs via this account starts
2016-01-04 (same 2016 sip-history-start limitation as every other ETF pull
in this program -- TLT, HYG/LQD, IWM/VUG/VTV) despite their own older
inception dates -- n~2700 trading days, 2016-2026.

Pass rule (identical discipline to every other study in this repo): Newey-
West (Bartlett) |t| >= 2.0 full sample AND same sign in both chronological
halves, with HORIZON-MATCHED NW lags (lag=5 for fwd1/fwd5 per the repo's
flat-5 default at these short horizons -- only fwd21+ needs horizon-matched
lags per the Oct 30 2026 methodology fix, and this study doesn't use any
horizon longer than fwd5). Bonferroni m = number of cells with a computable
NW t-stat. PASS requires bonf_p < 0.10 AND both-halves sign agreement.
PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half disagrees. FAIL
otherwise. Any mechanically-PASSing cell gets the standard disclosed
post-hoc robustness check (exclude single biggest event-year, late-period
holdout).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/global_overnight_leadlag_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
NW_LAGS = 5
ETFS = ['EWJ', 'EWG', 'FXI', 'EEM']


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

    etf = pd.read_csv(f'{REPO}/outputs/markets/cache/global_overnight_etfs.csv', parse_dates=['date'])
    etf = etf.sort_values('date').drop_duplicates('date').reset_index(drop=True)
    for t in ETFS:
        etf[f'{t}_ret'] = etf[f'{t}_close'].pct_change()

    df = spx.merge(etf[['date'] + [f'{t}_ret' for t in ETFS]], on='date', how='inner')
    df = df.dropna(subset=['ret'] + [f'{t}_ret' for t in ETFS]).reset_index(drop=True)

    # lag-1 signal: each ETF's OWN day-t return, used to predict SPX day t+1
    for t in ETFS:
        df[f'{t}_sig'] = df[f'{t}_ret']  # day t value, aligned below via shift on target

    df['fwd1'] = df['ret'].shift(-1)
    df['fwd5'] = df['ret'].rolling(5).sum().shift(-5)

    # composite equal-weight z-score basket of the 4 ETFs' day-t returns
    z = pd.DataFrame({t: (df[f'{t}_ret'] - df[f'{t}_ret'].mean()) / df[f'{t}_ret'].std() for t in ETFS})
    df['composite'] = z.mean(axis=1)

    df = df.dropna(subset=['fwd1', 'composite']).reset_index(drop=True)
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
        if len(sub) < 30:
            continue
        for tgt in targets:
            rows.append(test_cell(f'{prefix}_{q}_{tgt}excess', family,
                                   sub[tgt] - uncond[tgt],
                                   sub1[tgt] - uncond[tgt] if len(sub1) else pd.Series(dtype=float),
                                   sub2[tgt] - uncond[tgt] if len(sub2) else pd.Series(dtype=float)))
    return rows, sub_all, sub_dict


def main():
    df = load()
    h1a, h2a = half_split(df)
    print(f'n={len(df)} days, {df["date"].min().date()} -> {df["date"].max().date()}')

    uncond = {t: df[t].mean() for t in ['fwd1', 'fwd5']}
    qlabels = ['q1_lowest', 'q2', 'q3', 'q4', 'q5_highest']
    rows = []
    quintile_subs = {}

    # H1: individual-ETF quintile sort vs fwd1 excess
    for t in ETFS:
        r, _, subd = quintile_cells(df, h1a, h2a, f'{t}_sig', qlabels, f'H1_{t}', 'H1_individual', ['fwd1'], uncond)
        rows += r
        quintile_subs[f'H1_{t}'] = subd

    # H2: composite basket quintile sort vs fwd1 and fwd5 excess
    r, _, subd = quintile_cells(df, h1a, h2a, 'composite', qlabels, 'H2_composite', 'H2_composite', ['fwd1', 'fwd5'], uncond)
    rows += r
    quintile_subs['H2_composite'] = subd

    # H3: extreme-shock events (composite bottom/top decile) vs fwd1/fwd5 excess
    lo_thr = df['composite'].quantile(0.10)
    hi_thr = df['composite'].quantile(0.90)
    shock_lo = df[df['composite'] <= lo_thr]
    shock_hi = df[df['composite'] >= hi_thr]
    event_subs = {'H3_shockRiskOff': shock_lo, 'H3_shockRiskOn': shock_hi}
    for name, ev in event_subs.items():
        dates_ev = set(ev['date'])
        e1 = h1a[h1a['date'].isin(dates_ev)]
        e2 = h2a[h2a['date'].isin(dates_ev)]
        if len(ev) >= 15:
            for tgt in ['fwd1', 'fwd5']:
                rows.append(test_cell(f'{name}_{tgt}excess', 'H3_extreme',
                                       ev[tgt] - uncond[tgt],
                                       e1[tgt] - uncond[tgt] if len(e1) else pd.Series(dtype=float),
                                       e2[tgt] - uncond[tgt] if len(e2) else pd.Series(dtype=float)))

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
        tgt = 'fwd5' if hyp.endswith('fwd5excess') else 'fwd1'
        if hyp.startswith('H3_shockRiskOff'):
            sub = shock_lo
        elif hyp.startswith('H3_shockRiskOn'):
            sub = shock_hi
        else:
            for prefix, subd in quintile_subs.items():
                if hyp.startswith(prefix + '_'):
                    qlabel = hyp[len(prefix) + 1:].rsplit('_fwd', 1)[0]
                    if qlabel in subd:
                        sub = subd[qlabel]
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

    res.to_csv(f'{OUT}/global_overnight_leadlag_results.csv', index=False)

    n_pass = res['verdict'].eq('PASS').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()
    n_fail = res['verdict'].astype(str).str.startswith('FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]
    overall = 'PASS' if n_pass > 0 else ('PARTIAL' if n_partial > 0 else 'FAIL')

    with open(f'{OUT}/global_overnight_leadlag_summary.md', 'w') as f:
        f.write('# Global overnight lead-lag (EWJ/EWG/FXI/EEM) vs SPX next-day return\n\n')
        f.write(f'n={len(df)} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                "(Alpaca feed=sip, sample limited to 2016+ since that is this account's sip history "
                'start for these ETFs, same limitation as every other ETF pull in this program). '
                'See script docstring for pre-registered H1-H3.\n\n')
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
            f.write('No cell clears the pre-registered bar. Neither individual-ETF quintile sorts, the '
                    'composite equal-weighted global-risk basket, nor extreme-shock event days show a stable '
                    'next-day (or fwd5) SPX return signature over this sample. The "Asia/Europe leads the US '
                    'open" contagion thesis does not show up as a usable lagged signal in daily ETF-proxy '
                    'returns over 2016-2026.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - '
                    'treat as noise. Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar and survives post-hoc robustness checks. Flag for '
                    'backtest_strategy stage before any further action.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/global_overnight_leadlag_summary.md')


if __name__ == '__main__':
    main()
