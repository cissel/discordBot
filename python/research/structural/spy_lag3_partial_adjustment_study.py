#!/usr/bin/env python3
"""
Pre-registered study: SPY/SPX own-asset lag-3 directional partial-adjustment
reversal (microstructure serial-correlation mechanism).

Thesis (arXiv 2606.29591, 2026 Fourier-Residue Identity decomposition of
daily-return serial correlation into a DIRECTION channel - sign(ret) - and a
MAGNITUDE channel - |ret| - tested separately): the paper finds SPY lag-1
serial correlation is entirely a magnitude/bid-ask-bounce effect (direction
sign-test p=0.11, not tradeable on its own), but a slower, genuinely
DIRECTIONAL partial-price-adjustment reversal activates specifically at
lag 3 (sign test p=0.02), consistent with Glosten-Milgrom-style partial
adjustment / overreaction correction, and the directional component is
claimed to survive at weekly frequency while the magnitude component
weakens. This is pure own-asset serial-correlation microstructure -
mechanistically distinct from every closed family in PRIOR_FINDINGS.md:
not calendar (calendar_effects.py), not cross-sectional reversal across
S&P 500 constituents (sp500_short_term_reversal, different lag structure
and a different -- cross-sectional, not own-asset time-series -- feature
entirely), not intraday momentum (different intraday-vs-interday window),
not the overnight/intraday decomposition (different split of the trading
day, not a multi-day lag structure).

Pre-registered hypotheses (fixed before computing any results). All tested
as an explicit REVERSAL BET return series: bet_t = -sign(ret_{t-lag}) *
fwd_ret_t,h (go short if the return `lag` days ago was positive, long if it
was negative, hold `h` trading days forward). A positive mean bet return
with |NW t| >= 2.0 is evidence the direction channel at that lag is real
and reversal-shaped; using a return series (not a bucket mean-excess) lets
the Newey-West correction directly absorb the induced serial correlation
from both the signal's own autocorrelation and multi-day-forward overlap.

  H1 control (lag=1, h=1): replicates the paper's own claimed NULL -
       SPY lag-1 return sign should NOT carry a reversal edge (it's pure
       magnitude/bid-ask-bounce per the paper). Expect to fail to reject.
  H2 main (lag=3, h=1,2,3,5): the paper's central claim - lag-3 return
       sign should carry a REAL reversal edge over the SPY's own forward
       1-3 day return, with some persistence out to the 5d horizon tested
       for completeness. (4 cells)
  H3 lag-specificity controls (lag=2,4,5, h=1): if the effect is genuinely
       specific to lag 3 (not just "any short lag mean-reverts a bit"),
       lags 2/4/5 at h=1 should be weaker/null relative to lag 3. (3 cells)
  H4 weekly frequency (resample to Friday-close weekly bars, lag=3 weeks,
       h=1 week): paper claims the directional component survives at
       weekly frequency. (1 cell)
  H5 magnitude-conditioning (lag=3, h=1, split into terciles of
       |ret_{t-3}|): paper's framing is that this is a DIRECTION-channel
       effect, not a magnitude-channel effect - so it should not be
       concentrated only in the largest-magnitude tercile (which would
       instead look like ordinary large-move mean reversion, a different,
       already-studied mechanism). (3 cells)

Total pre-registered cells: 1 + 4 + 3 + 1 + 3 = 12 (Bonferroni m=12).

Pass rule (identical discipline to every other study in this program, see
PRIOR_FINDINGS.md "Standing statistical discipline"): Newey-West (Bartlett
kernel) |t| >= 2.0 full sample, horizon-matched NW lags for h>1 cells
(lag ~= max(5, h-1), per the 2026-10-30 Hodrick-1992 overlap-correction
fix), Bonferroni-corrected bonf_p < 0.10 across all 12 cells, AND same
sign in both chronological halves. PASS requires all three. PARTIAL =
clears |t|>=2.0 but fails Bonferroni or one half disagrees. FAIL otherwise.
Prefer a pre-2016 holdout check for anything that PASSes before calling it
real (per standing discipline).

Data: outputs/markets/cache/spy_gex_daily.csv (SPX daily price, 2011-05+,
already cached, zero new data engineering).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/spy_lag3_partial_adjustment_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
NW_LAGS_DEFAULT = 5


def nw_t(x, lags=NW_LAGS_DEFAULT):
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


def lag_for_horizon(h):
    """Horizon-matched NW lag per the 2026-10-30 Hodrick(1992) overlap fix."""
    return NW_LAGS_DEFAULT if h <= 1 else max(NW_LAGS_DEFAULT, h - 1)


def load_daily():
    spx = pd.read_csv(f'{REPO}/outputs/markets/cache/spy_gex_daily.csv', parse_dates=['date'])
    spx = spx[['date', 'price']].dropna().sort_values('date').drop_duplicates('date').reset_index(drop=True)
    spx['ret'] = spx['price'].pct_change()
    return spx


def fwd_ret(price, h):
    return price.shift(-h) / price - 1.0


def half_split_mask(dates):
    mid = dates.iloc[len(dates) // 2]
    return dates < mid, dates >= mid


def test_series(name, family, bet, dates):
    """bet: pd.Series indexed to align with dates (same index), may contain NaN."""
    valid = bet.notna()
    b = bet[valid]
    d = dates[valid]
    if len(b) < 30:
        return dict(hyp=name, family=family, n=len(b), mean=np.nan, nw_t=np.nan,
                     mean_H1=np.nan, mean_H2=np.nan, t_H1=np.nan, t_H2=np.nan, sign_agree=False)
    m1, m2 = half_split_mask(d.reset_index(drop=True))
    b_r = b.reset_index(drop=True)
    h1b, h2b = b_r[m1], b_r[m2]
    return dict(
        hyp=name, family=family, n=len(b),
        mean=float(b.mean()), nw_t=nw_t(b.values, lags=_lag_for(name)),
        mean_H1=float(h1b.mean()) if len(h1b) else np.nan,
        mean_H2=float(h2b.mean()) if len(h2b) else np.nan,
        t_H1=nw_t(h1b.values, lags=_lag_for(name)) if len(h1b) else np.nan,
        t_H2=nw_t(h2b.values, lags=_lag_for(name)) if len(h2b) else np.nan,
        sign_agree=bool(np.sign(h1b.mean()) == np.sign(h2b.mean())) if len(h1b) and len(h2b) else False,
    )


_HORIZON_BY_NAME = {}


def _lag_for(name):
    return lag_for_horizon(_HORIZON_BY_NAME.get(name, 1))


def main():
    df = load_daily()
    n0 = len(df)
    rows = []

    # ---- H1 control: lag=1, h=1
    for lag, hz, tag, fam in [
        (1, 1, 'H1_control_lag1_fwd1', 'H1_control'),
    ]:
        sign_lag = np.sign(df['ret'].shift(lag))
        fh = fwd_ret(df['price'], hz)
        bet = (-sign_lag * fh)
        _HORIZON_BY_NAME[tag] = hz
        rows.append(test_series(tag, fam, bet, df['date']))

    # ---- H2 main: lag=3, h=1,2,3,5
    for hz in [1, 2, 3, 5]:
        tag = f'H2_main_lag3_fwd{hz}'
        sign_lag = np.sign(df['ret'].shift(3))
        fh = fwd_ret(df['price'], hz)
        bet = (-sign_lag * fh)
        _HORIZON_BY_NAME[tag] = hz
        rows.append(test_series(tag, 'H2_main', bet, df['date']))

    # ---- H3 lag-specificity controls: lag=2,4,5, h=1
    for lag in [2, 4, 5]:
        tag = f'H3_lag{lag}_fwd1'
        sign_lag = np.sign(df['ret'].shift(lag))
        fh = fwd_ret(df['price'], 1)
        bet = (-sign_lag * fh)
        _HORIZON_BY_NAME[tag] = 1
        rows.append(test_series(tag, 'H3_lag_control', bet, df['date']))

    # ---- H4 weekly frequency: lag=3 weeks, h=1 week
    wk = df.set_index('date')['price'].resample('W-FRI').last().dropna()
    wk = wk.reset_index()
    wk['wret'] = wk['price'].pct_change()
    sign_lag_w = np.sign(wk['wret'].shift(3))
    fh_w = fwd_ret(wk['price'], 1)
    bet_w = (-sign_lag_w * fh_w)
    _HORIZON_BY_NAME['H4_weekly_lag3_fwd1wk'] = 1  # non-overlapping weekly obs, own weekly autocorr -> default lag
    rows.append(test_series('H4_weekly_lag3_fwd1wk', 'H4_weekly', bet_w, wk['date']))

    # ---- H5 magnitude-conditioning: lag=3, h=1, terciles of |ret_{t-3}|
    sign_lag3 = np.sign(df['ret'].shift(3))
    mag_lag3 = df['ret'].shift(3).abs()
    fh1 = fwd_ret(df['price'], 1)
    bet_all = (-sign_lag3 * fh1)
    valid = mag_lag3.notna() & bet_all.notna()
    terc = pd.qcut(mag_lag3[valid], 3, labels=['low_mag', 'mid_mag', 'high_mag'])
    for lab in ['low_mag', 'mid_mag', 'high_mag']:
        tag = f'H5_{lab}_lag3_fwd1'
        sel_idx = terc[terc == lab].index
        bet_sub = bet_all.loc[sel_idx]
        dates_sub = df['date'].loc[sel_idx]
        _HORIZON_BY_NAME[tag] = 1
        rows.append(test_series(tag, 'H5_magnitude', bet_sub.reset_index(drop=True), dates_sub.reset_index(drop=True)))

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

    # ---- Holdout check (pre-2016) for the H2 main cell(s), per standing discipline
    # ("prefer a holdout window for anything that PASSes the half-split test").
    holdout_rows = []
    pre2016 = df[df['date'] < '2016-01-01']
    for hz in [1, 2, 3, 5]:
        sign_lag = np.sign(pre2016['ret'].shift(3))
        fh = fwd_ret(pre2016['price'], hz)
        bet = (-sign_lag * fh)
        valid = bet.notna()
        b = bet[valid].values
        holdout_rows.append({'hyp': f'H2_main_lag3_fwd{hz}', 'holdout_n': len(b),
                              'holdout_mean': float(b.mean()) if len(b) else np.nan,
                              'holdout_nw_t': nw_t(b, lags=lag_for_horizon(hz)) if len(b) else np.nan})
    holdout = pd.DataFrame(holdout_rows)

    res.to_csv(f'{OUT}/spy_lag3_partial_adjustment_results.csv', index=False)
    holdout.to_csv(f'{OUT}/spy_lag3_partial_adjustment_holdout.csv', index=False)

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

    with open(f'{OUT}/spy_lag3_partial_adjustment_summary.md', 'w') as f:
        f.write('# SPY/SPX own-asset lag-3 directional partial-adjustment reversal\n\n')
        f.write(f'n={n0} trading days, {df["date"].min().date()} to {df["date"].max().date()} '
                '(outputs/markets/cache/spy_gex_daily.csv, SPX price). See script docstring for '
                'pre-registered H1-H5. Each cell is a reversal-BET return series '
                '(bet = -sign(ret lagged by `lag`) * forward h-day return), tested via Newey-West '
                '(horizon-matched lags for h>1) mean-vs-zero, not a bucket mean-excess.\n\n')
        f.write(f'Result: {n_pass} PASS, {n_partial} PARTIAL, {n_fail} FAIL out of {len(res)} cells '
                f'(Bonferroni m={m}).\n\n')
        f.write(f'Best cell by |NW t|: {best["hyp"]} (family {best["family"]}), n={best["n"]}, '
                f'NW t={best["nw_t"]:+.2f}, bonf_p={best["bonf_p"]:.3g}, sign_agree={best["sign_agree"]}, '
                f'verdict={best["verdict"]}.\n\n')
        f.write(res.to_markdown(index=False))
        f.write('\n\n## Holdout check (pre-2016, H2 main cells only)\n\n')
        f.write(holdout.to_markdown(index=False))
        f.write(f'\n\n## Comparison to the source paper\'s own claimed H1 control null\n\n')
        h1row = res[res['hyp'] == 'H1_control_lag1_fwd1'].iloc[0]
        f.write(f'H1 (lag-1 reversal bet) NW t={h1row["nw_t"]:+.2f}, verdict={h1row["verdict"]} - '
                f'{"consistent with" if h1row["verdict"].startswith("FAIL") else "INCONSISTENT with"} '
                'the paper\'s own claim that lag-1 carries no tradeable direction signal.\n')
        f.write(f'\n\nOVERALL VERDICT: {overall}. ')
        if overall == 'FAIL':
            f.write('No cell clears the pre-registered bar (|NW t|>=2.0, Bonferroni-survives, both-halves '
                    'sign agreement). The lag-3 directional partial-adjustment reversal claimed in arXiv '
                    '2606.29591 does not replicate against this repo\'s SPX series/discipline - consistent '
                    'with most other own-asset/cross-sectional serial-correlation mechanisms already closed '
                    '(intraday momentum, overnight/intraday decomposition, cross-sectional short-term '
                    'reversal) in this program. Closed, do not re-propose this specific lag/horizon '
                    'combination.\n')
        elif overall == 'PARTIAL':
            f.write('At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in '
                    'sign - treat as noise until an independent holdout confirms it. Not moved to '
                    'backtest_strategy stage.\n')
        else:
            f.write('At least one cell clears the full bar (Bonferroni-survives AND both halves agree). '
                    'Flag for backtest_strategy stage before any further action - do not wire into any live '
                    'strategy yet.\n')

    pd.set_option('display.width', 220, 'display.max_columns', 20, 'display.float_format', '{:.4f}'.format)
    print(f'n={n0} days, {df["date"].min().date()} -> {df["date"].max().date()}')
    print(res[['hyp', 'family', 'n', 'mean', 'nw_t', 'bonf_p', 'mean_H1', 'mean_H2', 'sign_agree', 'verdict']]
          .to_string(index=False))
    print('\nHoldout (pre-2016):')
    print(holdout.to_string(index=False))
    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/spy_lag3_partial_adjustment_summary.md')


if __name__ == '__main__':
    main()
