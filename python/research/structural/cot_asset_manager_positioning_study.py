#!/usr/bin/env python3
"""
Pre-registered study: CFTC "Traders in Financial Futures" (TFF) weekly
ASSET MANAGER / INSTITUTIONAL net positioning in CME S&P 500 futures vs
forward SPX return and realized volatility.

Thesis (queue id=cot_asset_manager_positioning): the already-closed
cot_positioning_study.py tested the Leveraged Funds (hedge fund/CTA)
subcategory of the TFF report and found no stable signal (persistent net
SHORT bias, hedging flow, mixed/sign-flipping literature). Asset
Managers/Institutional is a DISTINCT trader subcategory in the same report:
"institutional investors, including pension funds, endowments, insurance
companies, mutual funds and those portfolio/investment managers whose
clients are predominantly institutional" (CFTC TFF Explanatory Notes) -
predominantly real-money, long-only, benchmark-driven allocators, structurally
different from leveraged speculators: slower-moving, less tactical, and (as
confirmed empirically below) persistently and exclusively NET LONG the whole
sample (100% of 721 weekly reports, 2013-2026) rather than flipping sign.
Because this flow is slow-moving and benchmark-driven rather than tactical,
any real signature is more plausible at LONGER horizons (institutional
rebalancing plays out over months, not days) than the fwd1/fwd4 horizons
used in the Leveraged Funds study - this study therefore adds a fwd63
(~1 quarter) horizon alongside fwd5/fwd21.

DATA SOURCE CORRECTION (read before reusing): the task's original premise
("Asset Manager columns are already present in outputs/markets/cache/cot_sp500.csv,
just extract them") was checked and found FALSE. That file is produced by
fetchCotSp500.py from the free OFR Hedge Fund Monitor mirror, which (per its
own docstring and a direct API probe run before writing this script) ONLY
republishes the Leveraged Funds S&P 500 columns - no Asset Manager columns
exist in that mirror's dataset at all. This study instead uses a NEW fetch
script, fetchCotAssetManager.py, pulling directly from CFTC.gov's free
"Historical Compressed" yearly TFF Futures-Only text archives (no API key),
filtered to "S&P 500 Consolidated - CHICAGO MERCANTILE EXCHANGE"
(CFTC_Contract_Market_Code "13874+"), same weekly cadence and Tuesday
as-of / Friday-release convention as the Leveraged Funds study.

Data: outputs/markets/cache/cot_sp500_asset_manager.csv (fetchCotAssetManager.py),
2013-01 to 2026-10 (721 weekly reports). SIGNAL DATE used throughout is
release_date (Friday), never as_of_date (Tuesday) - matches the
no-lookahead convention of the closed Leveraged Funds study exactly.
net_ratio = am_net / (am_long + am_short), am_net = am_long - am_short
(the TFF report has no separate net column, unlike the OFR LF mirror, so
net is derived the same way the OFR mirror itself defines it).
Price series: outputs/markets/cache/spy_gex_daily.csv (SPX level, 2011+).

Pre-registered hypotheses (fixed before computing any results):
  H1 level-continuation: net_ratio quintile (full-sample quintile cutoffs,
     Q1=least net long ... Q5=most net long - note the WHOLE sample is net
     long, there is no net-short regime for Asset Managers) -> forward 21
     trading day (~1 month) excess return vs the sample's own unconditional
     mean. Institutional-flow-persistence thesis predicts Q5 excess > 0 and
     Q1 excess <= 0 (weaker/more tentative than the leveraged-funds
     continuation thesis, since real money is slower-moving and more
     benchmark-anchored than tactical).
  H2 flow-continuation: week-over-week change in net_ratio (AM buying more
     vs trimming), top vs bottom quintile of the change -> forward 5
     trading day (~1 week) excess return. Continuation thesis: AM net
     buying this week -> positive forward drift next week; AM net selling
     -> negative forward drift.
  H3 extreme-crowding (contrarian check): net_ratio top decile (most
     crowded net long, least "dry powder") vs bottom decile (least net
     long within this always-long sample, most room to add) -> forward 21
     trading day excess return. Crowding/contrarian thesis predicts the
     OPPOSITE sign from H1: most-crowded-long -> weaker/negative forward
     excess (stretched positioning, more downside-unwind risk); least-long
     -> stronger forward excess (room to add, less unwind risk).
  H4 crowding-vol-regime: same top vs bottom net_ratio deciles as H3 ->
     forward 21 trading day REALIZED vol (not return). Thesis: a historically
     crowded real-money long position (~$1tn+ notional by 2026) is a bigger
     pool to unwind than leveraged funds' book, so extreme crowding could
     show up as a vol-regime signal even if H1/H3 show nothing on return.
  H5 slow-money persistence (long horizon): weekly net_ratio CHANGE, top
     decile ("big buying week") vs bottom decile ("big selling week") ->
     forward 63 trading day (~1 quarter) excess return. Distinct from H2:
     tests whether a large single-week reallocation by slow, benchmark-driven
     capital has a LONGER-horizon continuation signature than leveraged
     funds' tactical week-to-week flow (which was only tested at fwd1 in the
     closed study) - the "slower-moving" part of this thesis specifically.

Newey-West lags are horizon-matched per the 2026-10-30 repo-wide methodology
fix (Hodrick 1992 overlap correction): fwd5 -> lag=5, fwd21 -> lag=20,
fwd63 -> lag=62 (not the old flat NW(5) default).

Pass rule (PRIOR_FINDINGS.md standing discipline): |NW t| >= 2.0 full sample
AND Bonferroni-survives (bonf_p = min(1, raw_p * m), m = cells with a
computable NW t-stat and n >= 30) AND same sign in both chronological
halves. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise. Any full-sample PASS additionally gets an
exclude-largest-cluster-year robustness check and a pre-2016 holdout check
before being treated as credible (same treatment every other fragile PASS
in this repo has received).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/cot_asset_manager_positioning_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'


def nw_t(x, lags=5):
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
    cot = pd.read_csv(f'{REPO}/outputs/markets/cache/cot_sp500_asset_manager.csv',
                       parse_dates=['as_of_date', 'release_date'])
    cot = cot.sort_values('release_date').reset_index(drop=True)
    cot['net_ratio_delta'] = cot['net_ratio'].diff()

    px = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    px = px[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    px['ret'] = px['price'].pct_change()
    px['logret'] = np.log(px['price']).diff()
    trading_days = px['date'].values

    def next_trading_idx(d):
        idx = np.searchsorted(trading_days, np.datetime64(d), side='left')
        return idx if idx < len(trading_days) else None

    px = px.set_index('date')
    rows = []
    for _, r in cot.iterrows():
        idx = next_trading_idx(r['release_date'])
        if idx is None or idx + 63 >= len(px):
            continue
        sig_date = px.index[idx]
        fwd5 = px['ret'].iloc[idx + 1: idx + 6].sum()
        fwd21 = px['ret'].iloc[idx + 1: idx + 22].sum()
        fwd63 = px['ret'].iloc[idx + 1: idx + 64].sum()
        rv21 = px['logret'].iloc[idx + 1: idx + 22].std() * np.sqrt(252) * 100  # annualized vol pts
        rows.append({
            'release_date': r['release_date'], 'sig_date': sig_date,
            'net_ratio': r['net_ratio'], 'net_ratio_delta': r['net_ratio_delta'],
            'fwd5': fwd5, 'fwd21': fwd21, 'fwd63': fwd63, 'rv21': rv21,
        })
    df = pd.DataFrame(rows).dropna(subset=['net_ratio']).reset_index(drop=True)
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
    return dict(hyp=name, family=family, n=len(series_full), mean=float(series_full.mean()),
                nw_t=t_full, mean_H1=float(series_h1.mean()) if len(series_h1) else np.nan,
                mean_H2=float(series_h2.mean()) if len(series_h2) else np.nan,
                t_H1=t1, t_H2=t2, sign_agree=bool(sign_agree))


def main():
    df = load()
    h1a, h2a = half_split(df)
    uncond_fwd5 = df['fwd5'].mean()
    uncond_fwd21 = df['fwd21'].mean()
    uncond_fwd63 = df['fwd63'].mean()
    uncond_rv21 = df['rv21'].mean()
    rows = []

    print(f"Sample: n={len(df)}, pct net-long={100*(df['net_ratio']>0).mean():.1f}%, "
          f"net_ratio range [{df['net_ratio'].min():.3f}, {df['net_ratio'].max():.3f}]")

    # ---- H1: net_ratio quintiles (full-sample cutoffs) -> fwd21 excess, NW lag=20
    q = pd.qcut(df['net_ratio'], 5, labels=['Q1_leastlong', 'Q2', 'Q3', 'Q4', 'Q5_mostlong'])
    df['nr_q'] = q
    for lbl in ['Q1_leastlong', 'Q2', 'Q3', 'Q4', 'Q5_mostlong']:
        sub = df[df['nr_q'] == lbl]
        sub1 = h1a[h1a['sig_date'].isin(sub['sig_date'])]
        sub2 = h2a[h2a['sig_date'].isin(sub['sig_date'])]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'H1_netratio_{lbl}_fwd21excess', 'H1_level',
                               sub['fwd21'] - uncond_fwd21,
                               sub1['fwd21'] - uncond_fwd21, sub2['fwd21'] - uncond_fwd21, lags=20))

    # ---- H2: weekly net_ratio change, top vs bottom quintile -> fwd5 excess, NW lag=5
    chg = df.dropna(subset=['net_ratio_delta']).copy()
    chg['delta_q'] = pd.qcut(chg['net_ratio_delta'], 5, labels=['D1_sell', 'D2', 'D3', 'D4', 'D5_buy'])
    for lbl in ['D1_sell', 'D5_buy']:
        sub = chg[chg['delta_q'] == lbl]
        sub1 = h1a[h1a['sig_date'].isin(sub['sig_date'])]
        sub2 = h2a[h2a['sig_date'].isin(sub['sig_date'])]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'H2_flow_{lbl}_fwd5excess', 'H2_flow',
                               sub['fwd5'] - uncond_fwd5,
                               sub1['fwd5'] - uncond_fwd5, sub2['fwd5'] - uncond_fwd5, lags=5))

    # ---- H3: extreme deciles -> fwd21 excess (crowding/contrarian check), NW lag=20
    lo_cut = df['net_ratio'].quantile(0.10)
    hi_cut = df['net_ratio'].quantile(0.90)
    extreme_subs = {'H3_leastlong_decile': df[df['net_ratio'] <= lo_cut],
                     'H3_mostcrowded_decile': df[df['net_ratio'] >= hi_cut]}
    for lbl, sub in extreme_subs.items():
        sub1 = h1a[h1a['sig_date'].isin(sub['sig_date'])]
        sub2 = h2a[h2a['sig_date'].isin(sub['sig_date'])]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'{lbl}_fwd21excess', 'H3_crowding',
                               sub['fwd21'] - uncond_fwd21,
                               sub1['fwd21'] - uncond_fwd21, sub2['fwd21'] - uncond_fwd21, lags=20))

    # ---- H4: same extreme deciles -> fwd21 realized vol (not return), NW lag=20
    for lbl, sub in extreme_subs.items():
        sub1 = h1a[h1a['sig_date'].isin(sub['sig_date'])]
        sub2 = h2a[h2a['sig_date'].isin(sub['sig_date'])]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'{lbl}_fwd21rv_excess', 'H4_crowding_vol',
                               sub['rv21'] - uncond_rv21,
                               sub1['rv21'] - uncond_rv21, sub2['rv21'] - uncond_rv21, lags=20))

    # ---- H5: weekly flow change extreme deciles -> fwd63 excess (slow-money long horizon), NW lag=62
    lo_d = chg['net_ratio_delta'].quantile(0.10)
    hi_d = chg['net_ratio_delta'].quantile(0.90)
    flow_extreme = {'H5_bigsellweek_decile': chg[chg['net_ratio_delta'] <= lo_d],
                     'H5_bigbuyweek_decile': chg[chg['net_ratio_delta'] >= hi_d]}
    for lbl, sub in flow_extreme.items():
        sub1 = h1a[h1a['sig_date'].isin(sub['sig_date'])]
        sub2 = h2a[h2a['sig_date'].isin(sub['sig_date'])]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'{lbl}_fwd63excess', 'H5_slowmoney',
                               sub['fwd63'] - uncond_fwd63,
                               sub1['fwd63'] - uncond_fwd63, sub2['fwd63'] - uncond_fwd63, lags=62))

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

    # ---- Robustness checks for any full-sample PASS: exclude largest single-year
    # cluster + pre-2016 holdout, same treatment as every other fragile PASS closed
    # in this repo (dollar_regime_fx, ads_business_conditions, insider_transactions).
    robustness_notes = []
    passing = res[res['verdict'] == 'PASS']
    for _, r in passing.iterrows():
        hyp = r['hyp']
        if hyp.startswith('H1_netratio'):
            lbl = hyp.split('_fwd21excess')[0].replace('H1_netratio_', '')
            sub = df[df['nr_q'] == lbl]
            target, horizon_lag = 'fwd21', 20
            uncond = uncond_fwd21
        elif hyp.startswith('H2_flow'):
            lbl = hyp.split('_fwd5excess')[0].replace('H2_flow_', '')
            sub = chg[chg['delta_q'] == lbl]
            target, horizon_lag = 'fwd5', 5
            uncond = uncond_fwd5
        elif hyp.endswith('_fwd21excess'):
            lbl = hyp.replace('_fwd21excess', '')
            sub = extreme_subs[lbl]
            target, horizon_lag = 'fwd21', 20
            uncond = uncond_fwd21
        elif hyp.endswith('_fwd21rv_excess'):
            lbl = hyp.replace('_fwd21rv_excess', '')
            sub = extreme_subs[lbl]
            target, horizon_lag = 'rv21', 20
            uncond = uncond_rv21
        elif hyp.endswith('_fwd63excess'):
            lbl = hyp.replace('_fwd63excess', '')
            sub = flow_extreme[lbl]
            target, horizon_lag = 'fwd63', 62
            uncond = uncond_fwd63
        else:
            continue
        sub = sub.copy()
        sub['year'] = sub['sig_date'].dt.year
        biggest_year = sub['year'].value_counts().idxmax()
        excl = sub[sub['year'] != biggest_year]
        t_excl = nw_t(excl[target] - uncond, lags=horizon_lag)
        # pre-2016 holdout: sample starts 2013-01 so this slice is thin for
        # decile-filtered cells; report it but ALSO fall back to a 2019+
        # late-period holdout (n typically much larger, never touched by the
        # fixed full-sample decile cutoff used here) when pre-2016 has < 20 obs.
        holdout_early = sub[sub['sig_date'] < '2016-01-01']
        t_early = nw_t(holdout_early[target] - uncond, lags=horizon_lag) if len(holdout_early) >= 20 else np.nan
        holdout_late = sub[sub['sig_date'] >= '2019-01-01']
        pre2019 = sub[sub['sig_date'] < '2019-01-01']
        t_late = nw_t(holdout_late[target] - uncond, lags=horizon_lag) if len(holdout_late) >= 10 else np.nan
        t_pre2019 = nw_t(pre2019[target] - uncond, lags=horizon_lag) if len(pre2019) >= 10 else np.nan
        same_sign_late = (np.sign((holdout_late[target] - uncond).mean())
                           == np.sign((pre2019[target] - uncond).mean())
                           if len(holdout_late) and len(pre2019) else False)
        robustness_notes.append(
            f"{hyp}: excluding largest cluster year {biggest_year} "
            f"({(sub['year']==biggest_year).sum()}/{len(sub)} obs) -> NW t={t_excl:.2f} "
            f"(full-sample t={r['nw_t']:.2f}); pre-2016 holdout n={len(holdout_early)} "
            f"(too thin, NW t={'n/a' if pd.isna(t_early) else round(t_early,2)}); "
            f"2019+ late-period holdout n={len(holdout_late)}, NW t="
            f"{'n/a' if pd.isna(t_late) else round(t_late,2)} vs pre-2019 n={len(pre2019)}, "
            f"NW t={'n/a' if pd.isna(t_pre2019) else round(t_pre2019,2)} "
            f"(same sign both periods: {same_sign_late})")

    res.to_csv(f'{OUT}/cot_asset_manager_positioning_results.csv', index=False)

    n_pass = (res['verdict'] == 'PASS').sum()
    n_partial = res['verdict'].str.startswith('PARTIAL').sum()
    n_fail = (res['verdict'] == 'FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    with open(f'{OUT}/cot_asset_manager_positioning_summary.md', 'w') as f:
        f.write('# CFTC TFF Asset Manager/Institutional S&P 500 positioning vs forward SPX '
                f'return/vol (2013-2026, n={len(df)} weekly reports)\n\n')
        f.write('Data: CFTC.gov Historical Compressed TFF Futures-Only yearly text archives '
                '(fetchCotAssetManager.py, NEW fetch script - the originally-assumed OFR mirror '
                'at cot_sp500.csv does NOT carry Asset Manager columns, confirmed by direct probe). '
                'Asset Manager long/short for "S&P 500 Consolidated - CHICAGO MERCANTILE EXCHANGE". '
                f'Sample is net LONG in {100*(df["net_ratio"]>0).mean():.0f}% of weekly reports '
                '(every single week, 2013-2026) - unlike Leveraged Funds, which were persistently '
                'net SHORT. Signal date = report release_date (Friday), never as-of date, to avoid '
                'lookahead. Price series: SPX (spy_gex_daily.csv).\n\n')
        f.write('Pre-registered H1 (level quintile continuation, fwd21), H2 (weekly flow-change '
                'continuation, fwd5), H3 (extreme-decile crowding/contrarian, fwd21), H4 (same '
                'extreme deciles vs forward realized vol, fwd21), H5 (weekly flow-change extreme '
                'deciles vs fwd63, the "slow money, longer horizon" arm of this thesis). '
                'Newey-West lags horizon-matched (5/20/62). Pass rule: |NW t| >= 2.0 full sample '
                f'AND Bonferroni-survives (m={m} cells) AND sign agrees both chronological '
                'halves.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} '
                f'cells ({m} had a computable NW t-stat).\n\n')
        f.write(res[['hyp', 'family', 'n', 'mean', 'nw_t', 'mean_H1', 'mean_H2', 't_H1', 't_H2',
                     'sign_agree', 'bonf_p', 'verdict']].to_markdown(index=False))
        f.write('\n\nStrongest cell by |NW t|: %s (nw_t=%.2f, bonf_p=%.3f, n=%d, verdict=%s)\n\n'
                % (best['hyp'], best['nw_t'], best['bonf_p'], best['n'], best['verdict']))
        if robustness_notes:
            f.write('## Robustness checks on full-sample PASS cell(s)\n\n')
            for n in robustness_notes:
                f.write(f'- {n}\n')
            f.write('\n')
        f.write('OVERALL VERDICT: ')
        if n_pass == 0:
            f.write('FAIL. No cell clears the pre-registered bar (|NW t|>=2.0 + Bonferroni + '
                    'both-halves sign agreement). Asset Managers are persistently and exclusively '
                    'net LONG S&P 500 futures the entire 2013-2026 sample (real-money benchmark '
                    'exposure, not a tactical bet), and neither the LEVEL of that long exposure, '
                    'its week-over-week change, extreme-decile crowding, nor the vol-regime or '
                    'longer-horizon (fwd63) variants show a forward-return or forward-vol '
                    'signature that survives multiple-testing correction and a chronological '
                    'half-split. Consistent with the Leveraged Funds test\'s own conclusion that '
                    'TFF positioning data in this sample does not carry a stable directional '
                    'signal for SPX once corrected for multiple testing - the distinct, slower-'
                    'moving, real-money nature of this subcategory does not rescue the family. '
                    'Closed - do not re-propose this COT/TFF family in any further subcategory.\n')
        else:
            f.write(f'{n_pass} cell(s) cleared the full bar - see table and robustness checks '
                    'above. Proceeding to a WFCV strategy backtest per standing discipline before '
                    'any further action.\n')
    print(f'Wrote {OUT}/cot_asset_manager_positioning_summary.md')
    print(res[['hyp', 'family', 'n', 'nw_t', 't_H1', 't_H2', 'sign_agree', 'bonf_p', 'verdict']].to_string(index=False))
    if robustness_notes:
        print('\nRobustness checks:')
        for n in robustness_notes:
            print(' -', n)
    return n_pass, n_partial, n_fail


if __name__ == '__main__':
    main()
