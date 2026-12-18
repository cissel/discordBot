#!/usr/bin/env python3
"""
magnetGate.py (block-magnet research, Oct'26)
==============================================
Pre-registered intraday test of the block-print "magnet" effect:
after a large off-market block print, does price get pulled to the print
level within MINUTES to HOURS more often than the same distance is traversed
on ordinary days?  Earlier studies (block_event_study.py, multiTickerGapFill
Backtest.py) only looked at T+1..T+21 DAYS and found beta, nothing else.

Unit: one print. Reference price: close of the last complete 1-min bar
BEFORE the print minute (market price just before the print, raw/unadjusted).
dev = print / ref - 1. 'above' if dev > +1bp, 'below' if dev < -1bp.

Primary cohort (RTH): prints whose report time is 09:35-15:30 ET.
Touch at horizon h: any bar in (print_min, print_min + h] has high >= print
(above) / low <= print (below). The print's own bar is excluded because the
print itself sits inside that bar's high/low.

Matched control: SAME ticker, SAME minute of day, EVERY OTHER trading day
in the bar file: level = that day's close at m-1 times (1+dev); same touch
rule. control_rate = mean over days. A vol-matched version restricts control
days to those whose open-to-m realised 1-min vol is in the same tercile as
the event day (so an event on a wild day is compared to other wild days).

Excess = touch - control (per event), averaged, 90% bootstrap CI over events.

PRE-REGISTERED PASS: pooled universe, 'above' AND 'below' BOTH show
excess >= +5 pts vs the VOL-MATCHED control with 90% CI excluding 0 at the
60-min OR to-close horizon. Anything less = no magnet beyond ordinary
intraday traversal, and the RL env has nothing to learn.

Outputs: outputs/research/magnet/{gate_results.csv, gate_events.csv,
          gate_summary.md, gate_plot_data.csv}
"""
import os
import numpy as np
import pandas as pd

ROOT = os.path.expanduser("~/discordBot")
BARS_DIR = os.path.join(ROOT, "outputs/research/magnet/bars_1min")
OUT_DIR = os.path.join(ROOT, "outputs/research/magnet")
EVENT_FILES = [
    os.path.join(ROOT, "outputs/research/block_events.csv"),
    os.path.join(ROOT, "outputs/research/multiticker/block_events_multi.csv"),
]
HORIZONS = {"5m": 5, "15m": 15, "30m": 30, "60m": 60, "120m": 120, "close": 390}
RTH_MIN, RTH_MAX = 5, 360          # minute index: 09:35 .. 15:30
MIN_DEV = 1e-4                     # 1bp
NBOOT = 5000
rng = np.random.default_rng(20261029)


def load_bars(ticker):
    """Return dict of 2D arrays [day, minute 0..389] for RTH, plus day index."""
    df = pd.read_parquet(os.path.join(BARS_DIR, f"{ticker}.parquet"))
    df["ts"] = df["ts"].dt.tz_convert("America/New_York")
    df["date"] = df["ts"].dt.date
    df["minute"] = (df["ts"].dt.hour - 9) * 60 + df["ts"].dt.minute - 30
    df = df[(df["minute"] >= 0) & (df["minute"] < 390)]
    days = np.array(sorted(df["date"].unique()))
    day_idx = {d: i for i, d in enumerate(days)}
    n = len(days)
    arrs = {}
    for col in ("high", "low", "close"):
        a = np.full((n, 390), np.nan)
        a[df["date"].map(day_idx).values, df["minute"].values] = df[col].values
        arrs[col] = a
    # forward-fill close within day for missing minutes; high/low NaN = no trade that minute (ignored by nanmax)
    c = arrs["close"]
    for i in range(n):
        row = c[i]
        mask = np.isnan(row)
        if mask.any():
            idx = np.where(~mask, np.arange(390), 0)
            np.maximum.accumulate(idx, out=idx)
            row[mask] = row[idx][mask]
    # realised vol from open to each minute (std of 1-min log returns), for vol matching
    lr = np.diff(np.log(c), axis=1, prepend=np.nan)
    cum_sq = np.nancumsum(lr ** 2, axis=1)
    cnt = np.cumsum(~np.isnan(lr), axis=1)
    arrs["rv"] = np.sqrt(cum_sq / np.maximum(cnt, 1))
    arrs["days"] = days
    arrs["day_idx"] = day_idx
    return arrs


def touch_matrix(high, low, level, direction, m, h):
    """Touch within (m, m+h] for every row. level: array per row."""
    lo_i, hi_i = m + 1, min(m + h, 389) + 1
    if lo_i >= hi_i:
        return np.full(len(level), np.nan)
    if direction == "above":
        ext = np.nanmax(high[:, lo_i:hi_i], axis=1)
        return (ext >= level).astype(float)
    ext = np.nanmin(low[:, lo_i:hi_i], axis=1)
    return (ext <= level).astype(float)


def main():
    ev = pd.concat([pd.read_csv(f) for f in EVENT_FILES], ignore_index=True)
    ev["t"] = pd.to_datetime(ev["time"].str[:26].str.strip(), format="mixed")
    ev["minute"] = (ev["t"].dt.hour - 9) * 60 + ev["t"].dt.minute - 30
    ev["date"] = pd.to_datetime(ev["trade_date"]).dt.date
    print(f"Loaded {len(ev)} prints. RTH window cohort: "
          f"{((ev.minute >= RTH_MIN) & (ev.minute <= RTH_MAX)).sum()}; "
          f"close/after-hours: {(ev.minute > RTH_MAX).sum()}")
    ev = ev[(ev["minute"] >= RTH_MIN) & (ev["minute"] <= RTH_MAX)].copy()

    bars = {t: load_bars(t) for t in ev["ticker"].unique()}
    rows = []
    for _, e in ev.iterrows():
        b = bars[e["ticker"]]
        if e["date"] not in b["day_idx"]:
            continue
        i, m = b["day_idx"][e["date"]], int(e["minute"])
        ref = b["close"][i, m - 1]
        if np.isnan(ref) or ref <= 0:
            continue
        dev = e["price"] / ref - 1
        if abs(dev) < MIN_DEV:
            continue
        direction = "above" if dev > 0 else "below"
        rec = dict(ticker=e["ticker"], date=e["date"], minute=m, price=e["price"], ref=ref,
                   dev=dev, abs_dev=abs(dev), direction=direction, dollar_value=e["dollar_value"],
                   exchange=e["exchange"], universe="SPY" if e["ticker"] == "SPY" else "single")
        # control pool: all other days, same minute, same dev
        others = np.arange(len(b["days"])) != i
        ref_all = b["close"][:, m - 1]
        level_all = ref_all * (1 + dev)
        valid = others & ~np.isnan(ref_all)
        # vol matching: tercile of open-to-m realised vol across days
        rv = b["rv"][:, m]
        q = np.nanquantile(rv[valid], [1 / 3, 2 / 3])
        ev_rv = rv[i]
        ev_terc = np.searchsorted(q, ev_rv)
        vm = valid & (np.searchsorted(q, np.nan_to_num(rv, nan=-1)) == ev_terc)
        rec["rv_tercile"] = int(ev_terc)
        for k, h in HORIZONS.items():
            tch = touch_matrix(b["high"][i:i + 1], b["low"][i:i + 1],
                               np.array([e["price"]]), direction, m, h)[0]
            ctl = touch_matrix(b["high"], b["low"], level_all, direction, m, h)
            rec[f"touch_{k}"] = tch
            rec[f"ctl_{k}"] = np.nanmean(ctl[valid])
            rec[f"ctlvm_{k}"] = np.nanmean(ctl[vm]) if vm.sum() >= 20 else np.nan
            rec[f"n_ctlvm_{k}"] = int(vm.sum())
        rows.append(rec)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT_DIR, "gate_events.csv"), index=False)
    print(f"Usable RTH prints: {len(df)}  (above {(df.direction=='above').sum()}, "
          f"below {(df.direction=='below').sum()})")
    print(df.groupby("universe")["direction"].value_counts())

    # ---- aggregate
    def cell(sub, label, split, value):
        out = []
        for k in HORIZONS:
            t = sub[f"touch_{k}"].values
            c = sub[f"ctl_{k}"].values
            cv = sub[f"ctlvm_{k}"].values
            ok = ~np.isnan(t) & ~np.isnan(c)
            okv = ok & ~np.isnan(cv)
            n = ok.sum()
            if n < 10:
                continue
            ex = t[ok] - c[ok]
            exv = t[okv] - cv[okv]
            bs = rng.choice(ex, (NBOOT, len(ex))).mean(1)
            bsv = rng.choice(exv, (NBOOT, len(exv))).mean(1) if len(exv) >= 10 else np.array([np.nan])
            out.append(dict(split=split, value=value, direction=label, horizon=k, n=int(n),
                            touch=t[ok].mean(), ctl=c[ok].mean(), excess=ex.mean(),
                            ci_lo=np.quantile(bs, .05), ci_hi=np.quantile(bs, .95),
                            ctl_vm=cv[okv].mean() if okv.sum() else np.nan,
                            excess_vm=exv.mean() if len(exv) else np.nan,
                            ci_vm_lo=np.quantile(bsv, .05), ci_vm_hi=np.quantile(bsv, .95),
                            n_vm=int(okv.sum())))
        return out

    res = []
    for d in ("above", "below"):
        sub = df[df.direction == d]
        res += cell(sub, d, "universe", "pooled")
        for u in ("SPY", "single"):
            res += cell(sub[sub.universe == u], d, "universe", u)
        for t in sorted(df.ticker.unique()):
            res += cell(sub[sub.ticker == t], d, "ticker", t)
        sub = sub.copy()
        sub["dev_terc"] = pd.qcut(sub.abs_dev, 3, labels=["dev_lo", "dev_mid", "dev_hi"])
        sub["dv_terc"] = pd.qcut(sub.dollar_value, 3, labels=["dv_lo", "dv_mid", "dv_hi"])
        sub["tod"] = pd.cut(sub.minute, [0, 90, 270, 390], labels=["open90", "midday", "last120"])
        sub["venue"] = np.where(sub.exchange == "D", "TRF_dark", "lit")
        for col in ("dev_terc", "dv_terc", "tod", "venue", "rv_tercile"):
            for v in sorted(sub[col].dropna().unique()):
                res += cell(sub[sub[col] == v], d, col, str(v))
    res = pd.DataFrame(res)
    res.to_csv(os.path.join(OUT_DIR, "gate_results.csv"), index=False)
    res[(res.split == "universe")].to_csv(os.path.join(OUT_DIR, "gate_plot_data.csv"), index=False)

    # ---- summary
    prim = res[(res.split == "universe") & (res.value == "pooled")]
    lines = [f"# Block-print intraday magnet gate ({df.date.min()} to {df.date.max()}, "
             f"{len(df)} RTH prints, {df.ticker.nunique()} tickers)",
             "Touch = price reaches the print level within h minutes after the print (print bar excluded). "
             "Control = same ticker, same minute, every other day, same signed distance. "
             "VM = control restricted to days in the same open-to-print realised-vol tercile.",
             "| universe | dir | h | n | touch | ctl | excess pts [90% CI] | ctl_vm | excess_vm pts [90% CI] |",
             "|---|---|---|---|---|---|---|---|---|"]
    for u in ("pooled", "SPY", "single"):
        for _, r in res[(res.split == "universe") & (res.value == u)].iterrows():
            lines.append(f"| {u} | {r.direction} | {r.horizon} | {r.n} | {r.touch:.3f} | {r.ctl:.3f} | "
                         f"{r.excess*100:+.1f} [{r.ci_lo*100:+.1f}, {r.ci_hi*100:+.1f}] | {r.ctl_vm:.3f} | "
                         f"{r.excess_vm*100:+.1f} [{r.ci_vm_lo*100:+.1f}, {r.ci_vm_hi*100:+.1f}] |")
    passes = []
    for k in ("60m", "close"):
        ok = True
        for d in ("above", "below"):
            r = prim[(prim.direction == d) & (prim.horizon == k)]
            if r.empty or not (r.excess_vm.iloc[0] >= 0.05 and r.ci_vm_lo.iloc[0] > 0):
                ok = False
        if ok:
            passes.append(k)
    verdict = f"PASS at {passes}" if passes else "FAIL"
    n_cells = len(res)
    lines.append(f"Pre-registered criterion: pooled, both directions, excess_vm >= +5 pts with 90% CI > 0 at 60m or close. "
                 f"Verdict: {verdict}. {n_cells} cells reported in total (~{n_cells*0.1:.0f} expected false positives at 90%).")
    sig = res[(res.split != "universe") & (res.ci_vm_lo > 0) & (res.excess_vm >= 0.05)]
    if not sig.empty:
        lines.append("Secondary cells clearing +5 pts VM with CI > 0 (exploratory, not pre-registered): " +
                     "; ".join(f"{r.split}={r.value} {r.direction} {r.horizon} n={r.n} {r.excess_vm*100:+.1f}"
                               for _, r in sig.iterrows()))
    with open(os.path.join(OUT_DIR, "gate_summary.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
