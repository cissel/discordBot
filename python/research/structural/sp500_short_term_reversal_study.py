"""
sp500_short_term_reversal_study.py

PRE-REGISTERED HYPOTHESIS (written before computing any results):
Short-term cross-sectional reversal (Jegadeesh 1990, Lehmann 1990): among S&P 500
constituents, stocks in the bottom decile of trailing return (losers) outperform
stocks in the top decile (winners) over the following k trading days. Mechanism:
liquidity-provision / overreaction risk premium, NOT a macro/timing signal - this
is the first cross-sectional, MARKET-NEUTRAL equity strategy tested in this
research program (every prior test has been SPX-level macro/vol/calendar timing,
or single-name MM bots that already failed on fee drag).

Construction: each day, rank all available S&P 500 names by trailing k-day return
(k in {1, 5, 21}), go equal-weight long the bottom decile (losers) and equal-weight
short the top decile (winners), hold h trading days (h = k, non-overlapping
rebalance), sector-neutral variant also tested (demean each stock's trailing
return by its own sector's cross-sectional mean before ranking, to strip out
sector rotation effects already closed in this program).

Hypothesis-test statistic: daily long-short portfolio return, Newey-West t-stat
(Bartlett kernel, lag = h-1, horizon-matched), full sample + chronological
half-split (require same sign), Bonferroni across all cells tested
(m = 3 horizons x 2 variants [raw, sector-neutral] = 6 cells).
PASS requires |NW t| >= 2.0 full sample, Bonferroni-survives (alpha=0.05/6),
AND both halves agree in sign. PARTIAL = clears t but fails Bonferroni or one
half. FAIL otherwise. If PASS, proceed to a costed WFCV-style backtest stage
(not included in this script - separate follow-up) before any live
recommendation.

CAVEAT (pre-registered, not discovered after the fact): sp500_panel_bars.csv
is CURRENT constituents only - no point-in-time membership, no delisted names.
This is real survivorship bias. Literature (e.g. Conrad/Kaul 1993 discussion of
reversal survivorship effects) finds survivorship bias typically modestly
INFLATES measured reversal profits (because delisted/distressed losers that
never reverse are excluded) but does not manufacture the effect from nothing on
large-cap liquid names. Treat any PASS here as directionally suggestive, not a
clean final verdict - note this explicitly in the summary regardless of outcome.

Data: outputs/markets/cache/sp500_panel_bars.csv (symbol,date,close,volume),
      outputs/markets/cache/sp500_constituents.csv (symbol,name,sector)
Run: python3 sp500_short_term_reversal_study.py
"""
import os
import numpy as np
import pandas as pd

BASE = os.path.expanduser("~/discordBot")
CACHE = os.path.join(BASE, "outputs", "markets", "cache")
OUT = os.path.join(BASE, "outputs", "research", "structural")

HORIZONS = [1, 5, 21]
NW_LAG = {1: 5, 5: 5, 21: 20}  # horizon-matched NW lag (Hodrick 1992), fwd1/fwd5 use flat 5
DECILE_FRAC = 0.10
MIN_NAMES_PER_DAY = 300  # require broad coverage before including a day


def newey_west_t(x, lag):
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 10:
        return np.nan, n
    mean = x.mean()
    resid = x - mean
    gamma0 = np.sum(resid * resid) / n
    var = gamma0
    for l in range(1, min(lag, n - 1) + 1):
        w = 1.0 - l / (lag + 1)
        gamma_l = np.sum(resid[l:] * resid[:-l]) / n
        var += 2 * w * gamma_l
    se = np.sqrt(var / n) if var > 0 else np.nan
    t = mean / se if se and se > 0 else np.nan
    return t, n


def load_panel():
    panel = pd.read_csv(os.path.join(CACHE, "sp500_panel_bars.csv"), parse_dates=["date"])
    panel = panel.dropna(subset=["close"])
    panel = panel.sort_values(["symbol", "date"])
    const = pd.read_csv(os.path.join(CACHE, "sp500_constituents.csv"))
    panel = panel.merge(const[["symbol", "sector"]], on="symbol", how="left")
    panel["sector"] = panel["sector"].fillna("Unknown")
    return panel


def build_wide_returns(panel):
    wide = panel.pivot(index="date", columns="symbol", values="close").sort_index()
    rets = wide.pct_change()
    return wide, rets


def run_cell(panel, wide, rets, k, sector_neutral, sector_map):
    # trailing k-day return as of each date (using data available at that close)
    trail = wide.pct_change(k)
    # forward k-day return (non-overlapping horizon return realized after formation)
    fwd = wide.shift(-k) / wide - 1.0

    daily_ls = []
    dates = trail.index
    step = k  # non-overlapping rebalance every k trading days
    i = max(k, NW_LAG.get(k, 5)) 
    while i < len(dates) - k:
        d = dates[i]
        trail_row = trail.loc[d].dropna()
        if sector_neutral:
            sec_of = pd.Series({s: sector_map.get(s, "Unknown") for s in trail_row.index})
            sec_mean = trail_row.groupby(sec_of).transform("mean")
            score = trail_row - sec_mean
        else:
            score = trail_row
        n_names = len(score)
        if n_names < MIN_NAMES_PER_DAY:
            i += step
            continue
        n_decile = max(5, int(n_names * DECILE_FRAC))
        losers = score.sort_values().index[:n_decile]          # bottom decile trailing return
        winners = score.sort_values().index[-n_decile:]        # top decile trailing return
        fwd_row = fwd.loc[d]
        loser_fwd = fwd_row.reindex(losers).dropna()
        winner_fwd = fwd_row.reindex(winners).dropna()
        if len(loser_fwd) < 5 or len(winner_fwd) < 5:
            i += step
            continue
        ls_ret_total = loser_fwd.mean() - winner_fwd.mean()   # long losers, short winners, over k days
        ls_ret_daily = ls_ret_total / k                        # annualize-comparable per-day avg
        daily_ls.append({"date": d, "ls_ret_total": ls_ret_total, "ls_ret_daily": ls_ret_daily,
                          "n_losers": len(loser_fwd), "n_winners": len(winner_fwd)})
        i += step

    df = pd.DataFrame(daily_ls)
    return df


def main():
    panel = load_panel()
    sector_map = panel.drop_duplicates("symbol").set_index("symbol")["sector"].to_dict()
    wide, rets = build_wide_returns(panel)

    results = []
    cell_dfs = {}
    for k in HORIZONS:
        for sector_neutral in [False, True]:
            label = f"fwd{k}_{'sectorneutral' if sector_neutral else 'raw'}"
            df = run_cell(panel, wide, rets, k, sector_neutral, sector_map)
            if df.empty:
                results.append({"cell": label, "n": 0, "verdict": "NO_DATA"})
                continue
            x = df["ls_ret_total"].values
            lag = NW_LAG.get(k, 5)
            t, n = newey_west_t(x, lag)
            mean_bps = np.nanmean(x) * 10000
            mid = len(df) // 2
            h1 = df.iloc[:mid]["ls_ret_total"]
            h2 = df.iloc[mid:]["ls_ret_total"]
            h1_mean, h2_mean = h1.mean(), h2.mean()
            same_sign = np.sign(h1_mean) == np.sign(h2_mean) == np.sign(mean_bps)
            results.append({
                "cell": label, "horizon_days": k, "sector_neutral": sector_neutral,
                "n_rebalances": n, "mean_ls_ret_bps": round(mean_bps, 2),
                "nw_t": round(t, 3) if not np.isnan(t) else None, "nw_lag": lag,
                "h1_mean_bps": round(h1_mean * 10000, 2), "h2_mean_bps": round(h2_mean * 10000, 2),
                "same_sign_both_halves": bool(same_sign),
                "date_start": str(df["date"].min().date()), "date_end": str(df["date"].max().date()),
            })
            cell_dfs[label] = df

    res_df = pd.DataFrame(results)
    m = len([r for r in results if r.get("n_rebalances", 0) > 0])
    alpha_bonf = 0.05 / max(m, 1)
    # two-sided t critical approx for bonferroni via normal approx (n large)
    from scipy import stats
    t_crit = abs(stats.norm.ppf(alpha_bonf / 2))

    def verdict(row):
        if row.get("n_rebalances", 0) == 0:
            return "NO_DATA"
        t = row["nw_t"]
        if t is None or np.isnan(t):
            return "FAIL"
        clears_2 = abs(t) >= 2.0
        clears_bonf = abs(t) >= t_crit
        same_sign = row["same_sign_both_halves"]
        if clears_2 and clears_bonf and same_sign:
            return "PASS"
        if clears_2 and (clears_bonf or same_sign):
            return "PARTIAL"
        return "FAIL"

    res_df["verdict"] = res_df.apply(verdict, axis=1)
    res_df["bonferroni_t_crit"] = round(t_crit, 3)
    res_df.to_csv(os.path.join(OUT, "sp500_short_term_reversal_results.csv"), index=False)

    n_pass = (res_df["verdict"] == "PASS").sum()
    n_partial = (res_df["verdict"] == "PARTIAL").sum()

    lines = []
    lines.append("# S&P 500 short-term cross-sectional reversal (Jegadeesh/Lehmann) - new mechanism class")
    lines.append("")
    lines.append("First cross-sectional, market-neutral equity strategy tested in this research program")
    lines.append("(every prior test was SPX-level macro/vol/calendar timing). Long bottom-decile trailing-return")
    lines.append("losers, short top-decile winners, equal weight, non-overlapping k-day rebalance, both raw and")
    lines.append("sector-neutral (demean trailing return by sector before ranking) variants, k in {1,5,21}.")
    lines.append("")
    lines.append(f"Bonferroni m={m}, alpha=0.05 -> |t| critical = {t_crit:.3f}. PASS requires |NW t|>=2.0 AND")
    lines.append("clears Bonferroni AND both chronological halves agree in sign.")
    lines.append("")
    lines.append("CAVEAT (pre-registered): sp500_panel_bars.csv is CURRENT constituents only, no point-in-time")
    lines.append("membership / no delisted names. Real survivorship bias risk - literature suggests this typically")
    lines.append("modestly INFLATES measured reversal profit (excludes losers that delisted and never reversed),")
    lines.append("it does not manufacture a large-cap effect from nothing, but treat any PASS as directionally")
    lines.append("suggestive pending a point-in-time dataset, not a final clean verdict.")
    lines.append("")
    lines.append("## Results")
    lines.append("")
    lines.append(res_df.to_markdown(index=False))
    lines.append("")
    lines.append(f"## Verdict: {n_pass} PASS, {n_partial} PARTIAL, {len(res_df) - n_pass - n_partial} FAIL/NO_DATA out of {len(res_df)} cells")
    lines.append("")
    if n_pass > 0 or n_partial > 0:
        lines.append("At least one cell clears |t|>=2.0. Per repo discipline: do NOT recommend live use from this")
        lines.append("hypothesis-test stage alone. Needs a costed WFCV backtest (turnover, realistic slippage for")
        lines.append("bottom-decile-liquidity names, borrow cost for the short leg) before any sign-off conversation.")
    else:
        lines.append("No cell survives the full discipline. Closing this candidate - short-term reversal, at least")
        lines.append("in this simple decile-sort form on current S&P 500 constituents, is not a usable live-tradeable")
        lines.append("edge for this program.")

    with open(os.path.join(OUT, "sp500_short_term_reversal_summary.md"), "w") as f:
        f.write("\n".join(lines))

    print(res_df.to_string(index=False))
    print(f"\nWrote {OUT}/sp500_short_term_reversal_summary.md and _results.csv")
    print(f"Verdict counts: PASS={n_pass} PARTIAL={n_partial} total_cells={len(res_df)}")


if __name__ == "__main__":
    main()
