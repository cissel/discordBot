#!/usr/bin/env python3
"""
soxl_tqqq_intraday_reversal_study.py
========================================
James's question (2026-10-30): does SOXL/TQQQ exhibit real short-horizon
return reversal intraday - i.e., does "accumulate on downswings, distribute
on upswings" have genuine empirical legs, independent of the RL training
simulator (which has zero real autocorrelation by construction, and already
burned the repo once on a spurious version of this exact idea -- see
mm_env.py's "last_step_return... REMOVED" note)?

This tests the premise directly on REAL 5-min SOXL/TQQQ bars (sip feed,
2020-2026, outputs/markets/cache/{SOXL,TQQQ}_5min.csv), regular session
only, same-day windows only (no overnight gaps mixed in -- overnight
gap behavior is a different, often opposite-signed phenomenon).

Pre-registered hypotheses (fixed before computing results):
  H1: trailing L-bar return predicts forward H-bar return, same symbol,
      for (L, H) in {(1,1), (3,3), (6,6), (1,3), (3,6)} bars (5/15/30-min
      lookback/horizon combos spanning the mm bot's actual ~5-min quote
      cadence), tested on SOXL and TQQQ separately = 10 cells.
  Reversal hypothesis predicts a NEGATIVE coefficient (down move -> next
  move up, and vice versa). A positive coefficient would mean momentum,
  not reversal -- i.e. the OPPOSITE of James's intuition.
Bonferroni m=10. PASS requires bonf_p<0.10, correct (negative) sign, AND
both-halves-of-sample sign agreement (standard repo discipline). Horizon-
matched NW lag (lag = H bars, since forward windows overlap by construction
for H>1).

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/soxl_tqqq_intraday_reversal_study.py
"""
import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = '/home/jhcv/discordBot'
OUT = f'{REPO}/outputs/research/structural'
COMBOS = [(1, 1), (3, 3), (6, 6), (1, 3), (3, 6)]


def nw_t(x, lags):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 30:
        return np.nan
    m = x.mean()
    u = x - m
    s = (u @ u) / n
    for L in range(1, lags + 1):
        w = 1.0 - L / (lags + 1.0)
        s += 2.0 * w * np.sum(u[L:] * u[:-L]) / n
    se = np.sqrt(max(s, 0) / n)
    return float(m / se) if se > 0 else np.nan


def load(symbol):
    df = pd.read_csv(f'{REPO}/outputs/markets/cache/{symbol}_5min.csv')
    df['date'] = pd.to_datetime(df['date'], utc=True).dt.tz_convert('America/New_York')
    df = df[df['session'] == 'regular'].sort_values('date').reset_index(drop=True)
    df['trade_date'] = df['date'].dt.date
    return df


def build_day_windows(df, L, H):
    """Within each trading day only, compute trailing L-bar return and
    forward H-bar return at each eligible bar, never crossing day boundaries."""
    rows = []
    for date, g in df.groupby('trade_date'):
        g = g.reset_index(drop=True)
        close = g['close'].values
        n = len(close)
        if n < L + H + 1:
            continue
        for i in range(L, n - H):
            trail_ret = close[i] / close[i - L] - 1.0
            fwd_ret = close[i + H] / close[i] - 1.0
            rows.append((date, trail_ret, fwd_ret))
    return pd.DataFrame(rows, columns=['trade_date', 'trail_ret', 'fwd_ret'])


def regression_cell(w, L, H):
    n = len(w)
    if n < 100:
        return None
    x = w['trail_ret'].values
    y = w['fwd_ret'].values
    x_c = x - x.mean()
    beta = np.sum(x_c * y) / np.sum(x_c ** 2)
    lag = max(H, 1)
    # NW t-stat on the beta via the demeaned covariance score (standard,
    # robust single-regressor screen -- equivalent to NW-correcting the OLS
    # slope's standard error).
    cov_xy = x_c * (y - y.mean())
    t_cov = nw_t(cov_xy, lag)
    return dict(n=n, beta=float(beta), t_cov=t_cov, mean_fwd=float(y.mean()))


def half_split_agree(w, L, H):
    mid = w['trade_date'].iloc[len(w) // 2]
    h1 = w[w['trade_date'] < mid]
    h2 = w[w['trade_date'] >= mid]
    if len(h1) < 100 or len(h2) < 100:
        return None, None, False
    b1 = np.polyfit(h1['trail_ret'], h1['fwd_ret'], 1)[0]
    b2 = np.polyfit(h2['trail_ret'], h2['fwd_ret'], 1)[0]
    return b1, b2, (np.sign(b1) == np.sign(b2))


def main():
    rows = []
    for symbol in ['SOXL', 'TQQQ']:
        df = load(symbol)
        print(f'{symbol}: {len(df)} regular-session 5-min bars, '
              f'{df["trade_date"].min()} -> {df["trade_date"].max()}, '
              f'{df["trade_date"].nunique()} trading days')
        for L, H in COMBOS:
            w = build_day_windows(df, L, H)
            cell = regression_cell(w, L, H)
            if cell is None:
                continue
            b1, b2, agree = half_split_agree(w, L, H)
            rows.append(dict(symbol=symbol, L=L, H=H, **cell, beta_h1=b1, beta_h2=b2, sign_agree=agree))

    res = pd.DataFrame(rows)
    m = int(res['t_cov'].notna().sum())
    res['raw_p'] = res['t_cov'].apply(lambda t: 2 * (1 - sstats.norm.cdf(abs(t))) if pd.notna(t) else np.nan)
    res['bonf_p'] = (res['raw_p'] * m).clip(upper=1.0)

    def verdict(r):
        if pd.isna(r['t_cov']):
            return 'FAIL'
        reversal_sign = r['beta'] < 0
        if r['bonf_p'] < 0.10 and reversal_sign and r['sign_agree']:
            return 'PASS (reversal)'
        if r['bonf_p'] < 0.10 and not reversal_sign and r['sign_agree']:
            return 'PASS (momentum - opposite of hypothesis)'
        if abs(r['t_cov']) >= 2.0:
            return 'PARTIAL'
        return 'FAIL'

    res['verdict'] = res.apply(verdict, axis=1)
    res.to_csv(f'{OUT}/soxl_tqqq_intraday_reversal_results.csv', index=False)
    print('\n' + res[['symbol', 'L', 'H', 'n', 'beta', 't_cov', 'bonf_p', 'sign_agree', 'verdict']].to_string(index=False))

    n_pass_rev = res['verdict'].eq('PASS (reversal)').sum()
    n_pass_mom = res['verdict'].eq('PASS (momentum - opposite of hypothesis)').sum()
    n_partial = res['verdict'].eq('PARTIAL').sum()

    overall = ('REVERSAL CONFIRMED' if n_pass_rev > 0 else
               'MOMENTUM FOUND (opposite of hypothesis)' if n_pass_mom > 0 else
               'PARTIAL/NOISE' if n_partial > 0 else 'NO SIGNAL')

    with open(f'{OUT}/soxl_tqqq_intraday_reversal_summary.md', 'w') as f:
        f.write('# SOXL/TQQQ intraday short-horizon reversal premise test\n\n')
        f.write('James asked (2026-10-30) whether the MM bot should accumulate on downswings and '
                'distribute on upswings to negate adverse directional drift - testing the underlying '
                'empirical premise (real short-horizon reversal in these symbols) directly on real data '
                'before touching the RL training environment, since the synthetic simulator has zero '
                'real autocorrelation by construction and already produced one spurious version of this '
                'exact idea during training (see mm_env.py docstring).\n\n')
        f.write(f'Data: 5-min sip bars, regular session only, same-day windows only (no overnight gaps). '
                f'Bonferroni m={m}.\n\n')
        f.write(res.to_markdown(index=False))
        f.write(f'\n\n## Verdict: {overall}\n\n')
        if overall == 'NO SIGNAL':
            f.write('None of the 10 pre-registered (symbol, lookback, horizon) cells show a reliable '
                    'relationship in either direction. The premise does not hold at these horizons for '
                    'these symbols - intraday 5-30 minute returns on SOXL/TQQQ behave statistically like '
                    'noise, not reversal or momentum. A directional lean-in rule would not have real edge '
                    'to exploit; do not bake this into RL training or a live rule.\n')
        elif overall == 'REVERSAL CONFIRMED':
            f.write('At least one cell confirms genuine reversal - worth building a simple rule and '
                    'testing via the real-day backtest harness before considering RL retraining.\n')
        elif overall == 'MOMENTUM FOUND (opposite of hypothesis)':
            f.write('Found the OPPOSITE of the hypothesis - real short-horizon momentum, not reversal. '
                    'A "buy dips / sell rips" rule would be fighting a real (if modest) trend-following '
                    'effect, not harnessing a reversal one.\n')
        else:
            f.write('Marginal/noisy signal, not robust enough to act on confidently.\n')

    print(f'\nOVERALL VERDICT: {overall}')
    print(f'Wrote {OUT}/soxl_tqqq_intraday_reversal_summary.md')


if __name__ == '__main__':
    main()
