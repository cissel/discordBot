#!/usr/bin/env python3
"""
Pre-registered study: CFTC "Traders in Financial Futures" (TFF) weekly
DEALER/INTERMEDIARY net positioning in CME S&P 500 futures vs forward SPX
return and realized volatility.

Thesis (queue id=cot_dealer_intermediary_positioning): this is the THIRD
and explicitly LAST planned cut at the CFTC TFF S&P 500 futures dataset in
this research program. Leveraged Funds (persistent net-short hedging flow,
FAIL) and Asset Managers (persistent net-long real-money flow, FAIL at
backtest stage) are both closed. Dealer/Intermediary is a third, distinct
trader subcategory: per the CFTC TFF Explanatory Notes, "financial
institutions, acting as dealer or market-maker for customers in response
to customer requests to transact" - i.e. sell-side desks whose futures book
is largely the OTHER SIDE of customer hedging flow, not a directional bet
in itself. Literature treating dealer futures positioning as a proxy for
aggregate customer hedging demand (adjacent in spirit to options-market
GEX, already PASS for vol in this repo, but from the LINEAR futures side
rather than nonlinear dealer gamma) motivates testing it directly. UNLIKE
Asset Managers (100% net long every week, zero regime variation) dealers
are net SHORT 85% of the sample but DO flip net long ~15% of the time
(confirmed via direct probe before writing this study: net_ratio range
-0.82 to +0.56, mean -0.42) - this adds a genuinely new variation this
program hasn't tested in the two prior TFF cuts: a sign-REGIME hypothesis
(H6 below), not just level/flow/crowding within an always-one-sided book.

DATA: outputs/markets/cache/cot_sp500_dealer.csv (fetchCotDealerIntermediary.py,
new fetch script, CFTC.gov TFF Futures-Only yearly archives, same source/
pattern as fetchCotAssetManager.py - Dealer_Positions_Long_All /
Dealer_Positions_Short_All columns, confirmed present via direct probe).
n=721 weekly reports, 2013-01 to 2026-10. SIGNAL DATE used throughout is
release_date (Friday), never as_of_date (Tuesday), matching the no-lookahead
convention of both prior closed TFF studies exactly.
dealer_net = dealer_long - dealer_short (TFF has no separate net column).
net_ratio = dealer_net / (dealer_long + dealer_short), bounded -1..1.
Price series: outputs/markets/cache/spy_gex_daily.csv (SPX level, 2011+).

Pre-registered hypotheses (fixed before computing any results):
  H1 level-continuation: net_ratio quintile (full-sample cutoffs, Q1=most
     net short ... Q5=most net long/least short) -> forward 21 trading day
     excess return vs unconditional mean. Customer-hedging-proxy thesis:
     dealers most net short (Q1, absorbing the most customer long-hedging
     demand / bullish customer flow) -> thesis is ambiguous a priori on
     sign (could read as customers very bullish -> bullish continuation,
     OR as dealers very short -> dealers must cover into any rally,
     mechanical tailwind) - reported both-direction, no sign pre-committed
     beyond "some quintile shows a stable effect."
  H2 flow-continuation: week-over-week change in net_ratio (dealers getting
     MORE short vs covering/going more long), top vs bottom quintile of the
     change -> forward 5 trading day excess return.
  H3 extreme-crowding: net_ratio top decile (least short / most net long)
     vs bottom decile (most net short) -> forward 21 trading day excess
     return. Same crowding framing as the Asset Manager study's H3.
  H4 crowding-vol-regime: same top vs bottom net_ratio deciles as H3 ->
     forward 21 trading day REALIZED vol (not return). Thesis: extreme
     dealer short positioning (most customer hedging demand absorbed) could
     precede elevated forward vol if it reflects elevated customer demand
     for downside protection.
  H5 slow-flow persistence (long horizon): weekly net_ratio CHANGE, top
     decile ("big de-shorting/buying week") vs bottom decile ("big
     increase-short week") -> forward 63 trading day excess return.
  H6 sign-regime (NEW vs the two closed TFF studies - dealers actually flip
     sign, unlike Asset Managers' always-net-long book): dealer net-LONG
     weeks (net_ratio > 0, ~15% of sample, a genuinely rare regime where
     dealers are not short the index) vs net-SHORT weeks -> forward 21
     trading day excess return AND forward 21 realized vol. Rare-regime
     thesis: a dealer book flipping net long could mark unusual customer
     positioning (heavy put buying/hedging unwound, or heavy call-writing
     demand) worth testing as a distinct regime rather than just a
     continuous quintile.

Newey-West lags are horizon-matched per the 2026-10-30 repo-wide methodology
fix (Hodrick 1992 overlap correction): fwd5 -> lag=5, fwd21 -> lag=20,
fwd63 -> lag=62.

Pass rule (PRIOR_FINDINGS.md standing discipline): |NW t| >= 2.0 full sample
AND Bonferroni-survives (bonf_p = min(1, raw_p * m), m = cells with a
computable NW t-stat and n >= 30) AND same sign in both chronological
halves. PARTIAL = clears |t|>=2.0 but fails Bonferroni or one half
disagrees. FAIL otherwise. Any full-sample PASS additionally gets an
exclude-largest-cluster-year robustness check and a pre-2016/2019+ holdout
check before being treated as credible.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/cot_dealer_intermediary_positioning_study.py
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
    cot = pd.read_csv(f'{REPO}/outputs/markets/cache/cot_sp500_dealer.csv',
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
    q = pd.qcut(df['net_ratio'], 5, labels=['Q1_mostshort', 'Q2', 'Q3', 'Q4', 'Q5_leastshort'])
    df['nr_q'] = q
    for lbl in ['Q1_mostshort', 'Q2', 'Q3', 'Q4', 'Q5_leastshort']:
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
    chg['delta_q'] = pd.qcut(chg['net_ratio_delta'], 5, labels=['D1_moreshort', 'D2', 'D3', 'D4', 'D5_cover'])
    for lbl in ['D1_moreshort', 'D5_cover']:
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
    extreme_subs = {'H3_mostshort_decile': df[df['net_ratio'] <= lo_cut],
                     'H3_leastshort_decile': df[df['net_ratio'] >= hi_cut]}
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
    flow_extreme = {'H5_bigmoreshortweek_decile': chg[chg['net_ratio_delta'] <= lo_d],
                     'H5_bigcoverweek_decile': chg[chg['net_ratio_delta'] >= hi_d]}
    for lbl, sub in flow_extreme.items():
        sub1 = h1a[h1a['sig_date'].isin(sub['sig_date'])]
        sub2 = h2a[h2a['sig_date'].isin(sub['sig_date'])]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'{lbl}_fwd63excess', 'H5_slowflow',
                               sub['fwd63'] - uncond_fwd63,
                               sub1['fwd63'] - uncond_fwd63, sub2['fwd63'] - uncond_fwd63, lags=62))

    # ---- H6: sign regime (dealer net LONG weeks vs net SHORT weeks) -> fwd21 excess + fwd21 vol, NW lag=20
    regime_subs = {'H6_dealerNetLong_regime': df[df['net_ratio'] > 0],
                   'H6_dealerNetShort_regime': df[df['net_ratio'] <= 0]}
    for lbl, sub in regime_subs.items():
        sub1 = h1a[h1a['sig_date'].isin(sub['sig_date'])]
        sub2 = h2a[h2a['sig_date'].isin(sub['sig_date'])]
        if len(sub) < 30:
            continue
        rows.append(test_cell(f'{lbl}_fwd21excess', 'H6_signregime',
                               sub['fwd21'] - uncond_fwd21,
                               sub1['fwd21'] - uncond_fwd21, sub2['fwd21'] - uncond_fwd21, lags=20))
        rows.append(test_cell(f'{lbl}_fwd21rv_excess', 'H6_signregime',
                               sub['rv21'] - uncond_rv21,
                               sub1['rv21'] - uncond_rv21, sub2['rv21'] - uncond_rv21, lags=20))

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
    # cluster + pre-2016/2019+ holdout, same treatment as the two prior closed TFF studies.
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
        elif hyp.endswith('_fwd21excess') and hyp.startswith('H3'):
            lbl = hyp.replace('_fwd21excess', '')
            sub = extreme_subs[lbl]
            target, horizon_lag = 'fwd21', 20
            uncond = uncond_fwd21
        elif hyp.endswith('_fwd21rv_excess') and hyp.startswith('H3'):
            lbl = hyp.replace('_fwd21rv_excess', '')
            sub = extreme_subs[lbl]
            target, horizon_lag = 'rv21', 20
            uncond = uncond_rv21
        elif hyp.endswith('_fwd63excess'):
            lbl = hyp.replace('_fwd63excess', '')
            sub = flow_extreme[lbl]
            target, horizon_lag = 'fwd63', 62
            uncond = uncond_fwd63
        elif hyp.startswith('H6') and hyp.endswith('_fwd21excess'):
            lbl = hyp.replace('_fwd21excess', '')
            sub = regime_subs[lbl]
            target, horizon_lag = 'fwd21', 20
            uncond = uncond_fwd21
        elif hyp.startswith('H6') and hyp.endswith('_fwd21rv_excess'):
            lbl = hyp.replace('_fwd21rv_excess', '')
            sub = regime_subs[lbl]
            target, horizon_lag = 'rv21', 20
            uncond = uncond_rv21
        else:
            continue
        sub = sub.copy()
        sub['year'] = sub['sig_date'].dt.year
        biggest_year = sub['year'].value_counts().idxmax()
        excl = sub[sub['year'] != biggest_year]
        t_excl = nw_t(excl[target] - uncond, lags=horizon_lag)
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

    res.to_csv(f'{OUT}/cot_dealer_intermediary_positioning_results.csv', index=False)

    n_pass = (res['verdict'] == 'PASS').sum()
    n_partial = res['verdict'].str.startswith('PARTIAL').sum()
    n_fail = (res['verdict'] == 'FAIL').sum()
    best = res.reindex(res['nw_t'].abs().sort_values(ascending=False).index).iloc[0]

    with open(f'{OUT}/cot_dealer_intermediary_positioning_summary.md', 'w') as f:
        f.write('# CFTC TFF Dealer/Intermediary S&P 500 positioning vs forward SPX '
                f'return/vol (2013-2026, n={len(df)} weekly reports)\n\n')
        f.write('Data: CFTC.gov Historical Compressed TFF Futures-Only yearly text archives '
                '(fetchCotDealerIntermediary.py, NEW fetch script, same source/pattern as '
                'fetchCotAssetManager.py). Dealer/Intermediary long/short for '
                '"S&P 500 Consolidated - CHICAGO MERCANTILE EXCHANGE". '
                f'Sample is net SHORT in {100*(df["net_ratio"]<=0).mean():.0f}% of weekly reports '
                f'(net LONG the other {100*(df["net_ratio"]>0).mean():.0f}%) - unlike both prior '
                'closed TFF cuts (Leveraged Funds always net short, Asset Managers always net '
                'long), dealers actually flip sign, giving this study a genuine sign-regime '
                'hypothesis (H6) the other two could not test. Signal date = report release_date '
                '(Friday), never as-of date, to avoid lookahead. Price series: SPX '
                '(spy_gex_daily.csv). THIS IS THE THIRD AND LAST PLANNED CUT at the CFTC TFF '
                'S&P 500 futures dataset for this research program.\n\n')
        f.write('Pre-registered H1 (level quintile continuation, fwd21), H2 (weekly flow-change '
                'continuation, fwd5), H3 (extreme-decile crowding/contrarian, fwd21), H4 (same '
                'extreme deciles vs forward realized vol, fwd21), H5 (weekly flow-change extreme '
                'deciles vs fwd63), H6 (dealer net-long vs net-short sign REGIME vs fwd21 '
                'return AND vol - new vs the prior two TFF studies). Newey-West lags '
                'horizon-matched (5/20/62). Pass rule: |NW t| >= 2.0 full sample AND '
                f'Bonferroni-survives (m={m} cells) AND sign agrees both chronological '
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
            f.write('FAIL/PARTIAL (see table). No cell with a credible robustness-checked PASS. '
                    'Dealer/Intermediary positioning (level, flow, crowding, vol-regime, or the '
                    'new sign-regime split) does not show a forward-return or forward-vol '
                    'signature for SPX that survives multiple-testing correction and a '
                    'chronological half-split. This closes the CFTC TFF-on-S&P-500-futures '
                    'family entirely (Leveraged Funds, Asset Manager, and Dealer/Intermediary '
                    'all now tested and closed) - do not re-propose any further TFF trader-'
                    'category cut on this dataset.\n')
        else:
            f.write(f'{n_pass} cell(s) cleared the full bar - see table and robustness checks '
                    'above. Proceeding to a WFCV strategy backtest per standing discipline before '
                    'any further action.\n')
    print(f'Wrote {OUT}/cot_dealer_intermediary_positioning_summary.md')
    print(res[['hyp', 'family', 'n', 'nw_t', 't_H1', 't_H2', 'sign_agree', 'bonf_p', 'verdict']].to_string(index=False))
    if robustness_notes:
        print('\nRobustness checks:')
        for n in robustness_notes:
            print(' -', n)
    return n_pass, n_partial, n_fail


if __name__ == '__main__':
    main()
