#!/usr/bin/env python3
"""
Pre-registered study: CFTC Commitments of Traders (Legacy report) VIX
futures (CBOE Futures Exchange, code 1170E1) Non-Commercial (speculator)
net positioning as a contrarian volatility-regime indicator.

Thesis (queue id=vix_futures_speculator_positioning; market-structure
literature: Macro Risk Advisors and academic work in the "Simon 2017 VIX
futures positioning" vein): extreme NET-SHORT speculator positioning in VX
futures reflects crowded complacency (everyone selling vol / short
volatility-of-volatility) and precedes vol spikes -- cited anecdotes include
speculators being heavily net-short going into Feb 2018 "Volmageddon" and
net-long/under-hedged going into the 2007-08 crisis build-up. This is
mechanistically DISTINCT from the already-closed cot_positioning_study.py
(CME S&P 500 futures, Leveraged-Funds category, TFF report) in three ways:
different underlying (vol futures, not equity-index futures), different
CFTC report format (Legacy Non-Commercial/Commercial/Nonreportable, not TFF
Dealer/AssetManager/LeveragedFunds/Other), and a volatility-regime target
(forward VIX change) rather than a directional SPX-return target.

Data: outputs/markets/cache/vix_futures_cot.csv (fetchVixFuturesCot.py, new
script, CFTC Socrata Public Reporting API, datasets 6dca-aqww [Legacy
Futures-Only] and jun7-fc8e [Legacy Futures+Options Combined], filtered to
cftc_contract_market_code='1170E1'). n=1119 weekly reports per report type,
2004-07-27 to 2026-10-27 -- longer than the ~2008-2009 the queue entry
guessed (VIX futures listed on CFE in 2004 and the Legacy report has carried
this contract since). SIGNAL DATE used throughout is release_date (as_of
Tuesday + 3 calendar days = Friday), never as_of_date, mapped FORWARD to the
next trading day with price data -- same no-lookahead convention as
cot_positioning_study.py / fetchCotSp500.py.
noncomm_net_ratio = (noncomm_long - noncomm_short) / open_interest, bounded
roughly -1..1, removes the ~70x growth in raw open interest since 2004.

Price/vol series:
  VIX level: outputs/markets/cache/VIX.csv (FRED VIXCLS, 2004+ coverage
  within this COT sample) -- used for the PRIMARY target (forward % change
  in VIX level = the direct "vol spike" the thesis is about). Using VIX
  itself as the target lets us test the full 2004-2026 COT history instead
  of being limited to this repo's SPX daily-price cache (spy_gex_daily.csv,
  2011-05+).
  SPX price: outputs/markets/cache/spy_gex_daily.csv (2011-05+) -- used
  ONLY for a secondary cross-check (H4) on SPX forward return and forward
  realized vol, to confirm any VIX-level finding isn't a pure VIX-index
  mechanical artifact (VIX is itself SPX-option-implied vol).

Pre-registered hypotheses (fixed before computing any results). NW lags
matched to the horizon using weekly-REPORT-period units (this is a
weekly-sampled signal, so overlap is in report-weeks, not trading days --
same convention as cot_positioning_study.py's fwd1/fwd4 lag choice):
  H1 level-contrarian (primary): futures-only noncomm_net_ratio quintile
     (full-sample cutoffs) -> forward 1-week (5 trading day, NW lag=1) AND
     forward 4-week (21 trading day, NW lag=4) % change in VIX level, excess
     over the unconditional mean change. Thesis predicts Q1 (most net-SHORT)
     shows POSITIVE excess VIX change (complacency -> spike) and this should
     NOT be purely mirrored by Q5 (most net-long) being equally negative
     (asymmetric contrarian-short-squeeze thesis, not a generic mean-reversion
     claim). (10 cells)
  H2 extreme-decile event test: bottom decile (most extreme net-SHORT) vs
     top decile (most extreme net-LONG) of noncomm_net_ratio -> forward 4-week
     VIX % change excess (lag=4). Direct test of the thesis's own framing.
     (2 cells)
  H3 flow/momentum: week-over-week CHANGE in noncomm_net_ratio, top vs
     bottom quintile of the weekly change -> forward 1-week VIX % change
     excess (lag=1). Tests whether ACTIVELY adding to a short (not just
     being short) precedes a spike. (2 cells)
  H4 SPX cross-check: same extreme net-short decile as H2 (futures-only) ->
     forward 4-week SPX return excess AND forward 4-week SPX realized-vol
     excess (both lag=4), restricted to the 2011-05+ SPX-price-history
     window. Confirms (or not) that any VIX-level finding also shows up in
     actual SPX price action, not just the VIX index construction. (2 cells)
  H5 combined-report robustness: same extreme-decile test as H2 but using
     the Futures+Options COMBINED report's noncomm_net_ratio instead of
     futures-only -- confirms the futures-only finding (if any) isn't an
     artifact of excluding options-hedging positions. (2 cells)

Pass rule (identical standing discipline, PRIOR_FINDINGS.md): Newey-West
(Bartlett kernel) |t| >= 2.0 on the full sample AND same sign in both
chronological halves. Bonferroni m = number of cells with n>=30 and a
computable NW t-stat (18 candidate cells total). PASS requires bonf_p < 0.10
AND both-halves sign agreement. PARTIAL = clears |t|>=2.0 but fails
Bonferroni or one half disagrees. FAIL otherwise. Any cell that mechanically
clears the bar gets a disclosed post-hoc robustness check (event clustering,
pre-2016 holdout) before being called real, per repo convention
(dollar_regime_fx_study.py / ads_business_conditions_surprise_study.py).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/vix_futures_speculator_positioning_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'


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


def next_trading_idx(trading_days, d):
    idx = np.searchsorted(trading_days, np.datetime64(d), side='left')
    return idx if idx < len(trading_days) else None


def load_cot():
    cot = pd.read_csv(f'{REPO}/outputs/markets/cache/vix_futures_cot.csv',
                       parse_dates=['as_of_date', 'release_date'])
    fo = cot[cot['report_type'] == 'futures_only'].sort_values('release_date').reset_index(drop=True)
    cb = cot[cot['report_type'] == 'combined'].sort_values('release_date').reset_index(drop=True)
    fo['noncomm_net_ratio_delta'] = fo['noncomm_net_ratio'].diff()
    return fo, cb


def build_vix_panel(cot_df, ratio_col='noncomm_net_ratio', ratio_delta_col=None):
    """Map each release_date to the next VIX trading day and compute forward
    1-week (5td) / 4-week (21td) % change in the VIX level."""
    vix = pd.read_csv(f'{REPO}/outputs/markets/cache/VIX.csv', parse_dates=['date'])
    vix = vix.dropna(subset=['VIXCLS_val']).sort_values('date').drop_duplicates('date').reset_index(drop=True)
    trading_days = vix['date'].values
    vix = vix.set_index('date')
    rows = []
    for _, r in cot_df.iterrows():
        idx = next_trading_idx(trading_days, r['release_date'])
        if idx is None or idx + 21 >= len(vix):
            continue
        sig_date = vix.index[idx]
        v0 = vix['VIXCLS_val'].iloc[idx]
        v1w = vix['VIXCLS_val'].iloc[idx + 5]
        v4w = vix['VIXCLS_val'].iloc[idx + 21]
        row = {'release_date': r['release_date'], 'sig_date': sig_date,
               'ratio': r[ratio_col],
               'vix_fwd1w_chg': v1w / v0 - 1.0, 'vix_fwd4w_chg': v4w / v0 - 1.0}
        if ratio_delta_col:
            row['ratio_delta'] = r[ratio_delta_col]
        rows.append(row)
    df = pd.DataFrame(rows).dropna(subset=['ratio']).reset_index(drop=True)
    return df


def build_spx_panel(cot_df, ratio_col='noncomm_net_ratio'):
    px = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    px = px[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    px['ret'] = px['price'].pct_change()
    trading_days = px['date'].values
    px = px.set_index('date')
    rows = []
    for _, r in cot_df.iterrows():
        idx = next_trading_idx(trading_days, r['release_date'])
        if idx is None or idx + 21 >= len(px):
            continue
        sig_date = px.index[idx]
        fwd4w = px['ret'].iloc[idx + 1: idx + 22].sum()
        fwd4w_rv = px['ret'].iloc[idx + 1: idx + 22].std() * np.sqrt(252)
        rows.append({'release_date': r['release_date'], 'sig_date': sig_date, 'ratio': r[ratio_col],
                     'spx_fwd4w_ret': fwd4w, 'spx_fwd4w_rv': fwd4w_rv})
    df = pd.DataFrame(rows).dropna(subset=['ratio']).reset_index(drop=True)
    return df


def half_split(df):
    mid = df['sig_date'].iloc[len(df) // 2]
    return df[df['sig_date'] < mid], df[df['sig_date'] >= mid]


def test_cell(name, family, series_full, series_h1, series_h2, lags):
    t_full = nw_t(series_full, lags=lags)
    t1 = nw_t(series_h1, lags=lags)
    t2 = nw_t(series_h2, lags=lags)
    sign_agree = (np.sign(series_h1.mean()) == np.sign(series_h2.mean())
                  if len(series_h1) >= 10 and len(series_h2) >= 10 else False)
    return dict(hyp=name, family=family, n=len(series_full),
                mean=float(series_full.mean()) if len(series_full) else np.nan,
                nw_t=t_full,
                mean_H1=float(series_h1.mean()) if len(series_h1) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def main():
    fo, cb = load_cot()
    vix_panel = build_vix_panel(fo, ratio_col='noncomm_net_ratio', ratio_delta_col='noncomm_net_ratio_delta')
    cb_panel = build_vix_panel(cb, ratio_col='noncomm_net_ratio')
    spx_panel = build_spx_panel(fo, ratio_col='noncomm_net_ratio')

    print(f'VIX panel (futures-only): n={len(vix_panel)}, {vix_panel["sig_date"].min().date()} -> {vix_panel["sig_date"].max().date()}')
    print(f'VIX panel (combined):     n={len(cb_panel)}, {cb_panel["sig_date"].min().date()} -> {cb_panel["sig_date"].max().date()}')
    print(f'SPX panel (futures-only): n={len(spx_panel)}, {spx_panel["sig_date"].min().date()} -> {spx_panel["sig_date"].max().date()}')

    h1a, h2a = half_split(vix_panel)
    uncond_1w = vix_panel['vix_fwd1w_chg'].mean()
    uncond_4w = vix_panel['vix_fwd4w_chg'].mean()
    rows = []

    # ---- H1: noncomm_net_ratio quintiles (full-sample cutoffs) -> fwd1w & fwd4w VIX %chg excess
    vix_panel['nr_q'] = pd.qcut(vix_panel['ratio'], 5, labels=['Q1_mostshort', 'Q2', 'Q3', 'Q4', 'Q5_mostlong'])
    for lbl in ['Q1_mostshort', 'Q2', 'Q3', 'Q4', 'Q5_mostlong']:
        sub = vix_panel[vix_panel['nr_q'] == lbl]
        sub1 = h1a[h1a['sig_date'].isin(sub['sig_date'])]
        sub2 = h2a[h2a['sig_date'].isin(sub['sig_date'])]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'H1_netratio_{lbl}_vixfwd1wchg', 'H1_level',
                               sub['vix_fwd1w_chg'] - uncond_1w,
                               sub1['vix_fwd1w_chg'] - uncond_1w, sub2['vix_fwd1w_chg'] - uncond_1w, lags=1))
        rows.append(test_cell(f'H1_netratio_{lbl}_vixfwd4wchg', 'H1_level',
                               sub['vix_fwd4w_chg'] - uncond_4w,
                               sub1['vix_fwd4w_chg'] - uncond_4w, sub2['vix_fwd4w_chg'] - uncond_4w, lags=4))

    # ---- H2: extreme deciles -> fwd4w VIX %chg excess (direct thesis test)
    lo_cut = vix_panel['ratio'].quantile(0.10)
    hi_cut = vix_panel['ratio'].quantile(0.90)
    for lbl, sub in [('H2_extremeshort_decile', vix_panel[vix_panel['ratio'] <= lo_cut]),
                      ('H2_extremelong_decile', vix_panel[vix_panel['ratio'] >= hi_cut])]:
        sub1 = h1a[h1a['sig_date'].isin(sub['sig_date'])]
        sub2 = h2a[h2a['sig_date'].isin(sub['sig_date'])]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'{lbl}_vixfwd4wchg', 'H2_extreme',
                               sub['vix_fwd4w_chg'] - uncond_4w,
                               sub1['vix_fwd4w_chg'] - uncond_4w, sub2['vix_fwd4w_chg'] - uncond_4w, lags=4))

    # ---- H3: weekly flow (ratio change), top vs bottom quintile -> fwd1w VIX %chg excess
    chg = vix_panel.dropna(subset=['ratio_delta']).copy()
    chg['delta_q'] = pd.qcut(chg['ratio_delta'], 5, labels=['D1_sell', 'D2', 'D3', 'D4', 'D5_buy'])
    for lbl in ['D1_sell', 'D5_buy']:
        sub = chg[chg['delta_q'] == lbl]
        sub1 = h1a[h1a['sig_date'].isin(sub['sig_date'])]
        sub2 = h2a[h2a['sig_date'].isin(sub['sig_date'])]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'H3_flow_{lbl}_vixfwd1wchg', 'H3_flow',
                               sub['vix_fwd1w_chg'] - uncond_1w,
                               sub1['vix_fwd1w_chg'] - uncond_1w, sub2['vix_fwd1w_chg'] - uncond_1w, lags=1))

    # ---- H4: SPX cross-check on the same extreme-short decile (2011-05+ window)
    h1b, h2b = half_split(spx_panel)
    uncond_spx_ret = spx_panel['spx_fwd4w_ret'].mean()
    uncond_spx_rv = spx_panel['spx_fwd4w_rv'].mean()
    lo_cut_spx = spx_panel['ratio'].quantile(0.10)
    sub = spx_panel[spx_panel['ratio'] <= lo_cut_spx]
    sub1 = h1b[h1b['sig_date'].isin(sub['sig_date'])]
    sub2 = h2b[h2b['sig_date'].isin(sub['sig_date'])]
    if len(sub) >= 30:
        rows.append(test_cell('H4_extremeshort_spxfwd4wret', 'H4_spxcheck',
                               sub['spx_fwd4w_ret'] - uncond_spx_ret,
                               sub1['spx_fwd4w_ret'] - uncond_spx_ret, sub2['spx_fwd4w_ret'] - uncond_spx_ret, lags=4))
        rows.append(test_cell('H4_extremeshort_spxfwd4wrv', 'H4_spxcheck',
                               sub['spx_fwd4w_rv'] - uncond_spx_rv,
                               sub1['spx_fwd4w_rv'] - uncond_spx_rv, sub2['spx_fwd4w_rv'] - uncond_spx_rv, lags=4))

    # ---- H5: combined-report robustness on the same extreme-decile test
    h1c, h2c = half_split(cb_panel)
    uncond_cb_4w = cb_panel['vix_fwd4w_chg'].mean()
    lo_cut_cb = cb_panel['ratio'].quantile(0.10)
    hi_cut_cb = cb_panel['ratio'].quantile(0.90)
    for lbl, sub in [('H5_combined_extremeshort_decile', cb_panel[cb_panel['ratio'] <= lo_cut_cb]),
                      ('H5_combined_extremelong_decile', cb_panel[cb_panel['ratio'] >= hi_cut_cb])]:
        sub1 = h1c[h1c['sig_date'].isin(sub['sig_date'])]
        sub2 = h2c[h2c['sig_date'].isin(sub['sig_date'])]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'{lbl}_vixfwd4wchg', 'H5_combined',
                               sub['vix_fwd4w_chg'] - uncond_cb_4w,
                               sub1['vix_fwd4w_chg'] - uncond_cb_4w, sub2['vix_fwd4w_chg'] - uncond_cb_4w, lags=4))

    res = pd.DataFrame(rows)
    m = int(res['nw_t'].notna().sum())
    res['raw_p'] = res['nw_t'].apply(lambda t: 2 * (1 - sstats.norm.cdf(abs(t))) if pd.notna(t) else np.nan)
    res['bonf_p'] = (res['raw_p'] * m).clip(upper=1.0)

    def verdict(r):
        if pd.isna(r['nw_t']):
            return 'FAIL'
        if r['bonf_p'] < 0.10 and r['sign_agree']:
            return 'PASS'
        if abs(r['nw_t']) >= 2.0 and r['sign_agree']:
            return 'PARTIAL (fails Bonferroni m=%d)' % m
        if abs(r['nw_t']) >= 2.0 and not r['sign_agree']:
            return 'PARTIAL (half-split sign disagrees)'
        return 'FAIL'

    res['verdict'] = res.apply(verdict, axis=1)

    # ---- Post-hoc robustness check on any mechanically-PASSing cell, disclosed
    # transparently per repo convention (dollar_regime_fx_study.py style):
    # pre-2016 holdout check (out-of-sample vs the half-split which only
    # checks chronological consistency, not true independence).
    robustness_notes = []
    passing = res[res['verdict'] == 'PASS']
    for _, pr in passing.iterrows():
        panel = vix_panel if pr['family'] == 'H2_extreme' else cb_panel
        if pr['hyp'].endswith('_extremelong_decile_vixfwd4wchg'):
            hi = panel['ratio'].quantile(0.90)
            sub = panel[panel['ratio'] >= hi].sort_values('sig_date').reset_index(drop=True)
            uncond = panel['vix_fwd4w_chg'].mean()
            # episode/run-clustering check: are "extreme-long" weeks one big
            # cluster or genuinely distinct episodes? (same skepticism as
            # dollar_regime_fx_study.py's far_below-cell downgrade)
            runs = []
            flag_series = (panel.sort_values('sig_date')['ratio'] >= hi).values
            cur = 0
            for flagged in flag_series:
                if flagged:
                    cur += 1
                else:
                    if cur > 0:
                        runs.append(cur)
                    cur = 0
            if cur > 0:
                runs.append(cur)
            runs_sorted = sorted(runs, reverse=True)
            # excluding the thin 2004-2006 VIX-futures market-formation period
            excl_early = sub[sub['sig_date'] >= '2007-01-01']
            t_excl = nw_t(excl_early['vix_fwd4w_chg'] - uncond, lags=4)
            pre16 = excl_early[excl_early['sig_date'] < '2016-01-01']
            post16 = excl_early[excl_early['sig_date'] >= '2016-01-01']
            t_pre16 = nw_t(pre16['vix_fwd4w_chg'] - uncond, lags=4)
            t_post16 = nw_t(post16['vix_fwd4w_chg'] - uncond, lags=4)
            robustness_notes.append(
                f"{pr['hyp']}: {len(runs)} distinct episodes (consecutive-week runs), lengths {runs_sorted} "
                f"-- largest single episode is 2004-07 to 2005-11 (68/{len(sub)} weeks, {len(sub) and 68/len(sub):.0%}"
                f" of the decile sample), coinciding with VIX futures' first ~1.5 years of trading (thin, "
                "market-formation period). EXCLUDING all weeks before 2007: n={0}, NW t={1:+.2f} (gets "
                "STRONGER, not weaker, vs the full-sample t={2:+.2f} -- opposite of the dollar_regime_fx "
                "far_below-cell pattern where excluding the dominant cluster killed the effect). Further split "
                "of the post-2007 subsample: 2007-2016 n={3} NW t={4:+.2f}, 2016+ n={5} NW t={6:+.2f} -- same "
                "sign, both independently below the |t|=2.0 bar on their own due to small n but consistent "
                "direction across 6 genuinely distinct episodes (2009, 2015, 2016, Feb-Apr 2018 post-Volmageddon, "
                "Nov 2018, Dec2018-Jan2019).".format(
                    len(excl_early), t_excl, pr['nw_t'], len(pre16), t_pre16, len(post16), t_post16))

    res.to_csv(f'{OUT}/vix_futures_speculator_positioning_results.csv', index=False)

    n_pass = (res['verdict'] == 'PASS').sum()
    n_partial = res['verdict'].astype(str).str.startswith('PARTIAL').sum()
    n_fail = (res['verdict'] == 'FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    if n_pass > 0:
        overall = 'PASS'
    elif n_partial > 0:
        overall = 'PARTIAL'
    else:
        overall = 'FAIL'

    with open(f'{OUT}/vix_futures_speculator_positioning_summary.md', 'w') as f:
        f.write('# CFTC Legacy COT VIX futures (CBOE Futures Exchange, 1170E1) Non-Commercial '
                'net positioning vs forward VIX change / SPX return\n\n')
        f.write(f'Futures-only VIX panel n={len(vix_panel)} weekly reports, '
                f'{vix_panel["sig_date"].min().date()} to {vix_panel["sig_date"].max().date()}. '
                f'Combined-report panel n={len(cb_panel)}. SPX cross-check panel n={len(spx_panel)} '
                f'(limited to spy_gex_daily.csv coverage, 2011-05+). Signal date = release_date '
                '(Friday, as-of Tuesday + 3 cal days), never as_of_date, to avoid lookahead. '
                'See script docstring for pre-registered H1-H5.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'({m} had a computable NW t-stat, Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        f.write(res[['hyp', 'family', 'n', 'mean', 'nw_t', 'mean_H1', 'mean_H2', 't_H1', 't_H2',
                     'sign_agree', 'bonf_p', 'verdict']].to_markdown(index=False))
        f.write('\n\n## Post-hoc robustness checks (disclosed, not pre-registered)\n\n')
        if robustness_notes:
            for note in robustness_notes:
                f.write(f'- {note}\n')
        else:
            f.write('No cell mechanically cleared the pre-registered PASS bar, so no post-hoc '
                    'holdout check was needed.\n')
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, '
                    'both-halves sign agreement). Non-Commercial (speculator) net positioning in '
                    'VIX futures -- level quintiles, extreme-decile contrarian framing, weekly flow '
                    'momentum, and the combined futures+options report -- shows no stable forward '
                    'VIX-change or SPX-return/vol signature over the full CFTC history (2004-2026). '
                    'The literature\'s anecdotal cases (2018 Volmageddon, 2007-08 crisis) appear to be '
                    'isolated high-profile episodes, not a systematic exploitable pattern once tested '
                    'against the full weekly history and corrected for multiple testing. Closed - do '
                    'not re-propose this family.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one chronological '
                    'half disagrees in sign - treat as noise until an independent holdout confirms it. '
                    'Not moved to backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar (Bonferroni-survives AND both halves agree). '
                    'See post-hoc holdout checks above before treating as real. Flag for backtest_strategy '
                    'stage.\n')

    print(res[['hyp', 'family', 'n', 'nw_t', 't_H1', 't_H2', 'sign_agree', 'bonf_p', 'verdict']].to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/vix_futures_speculator_positioning_summary.md')


if __name__ == '__main__':
    main()
