#!/usr/bin/env python3
"""
magnetGateTrades.py (block-magnet research, Oct'26)
====================================================
Trade-level rerun of the intraday block-print magnet gate (see magnetGate.py
for the 1-min bar version and why it was superseded).

Per print:
  ref       = last LAST-SALE-ELIGIBLE trade price strictly before the print
              timestamp (within 60 s), so the distance is measured from where
              the market actually was, not a stale bar close.
  dev       = print / ref - 1 ; above if > +1bp, below if < -1bp.
  pre60     = price already traded at/through the print level in the 60 s
              BEFORE the print stamp (late TRF report: the market was already
              there). PRIMARY cohort EXCLUDES these; both are reported.
  touch_h   = any eligible trade at/through the level in (t, t+h], h in
              10s..60m. time_to_touch in seconds.
  gap_h     = fraction of the distance covered by the max excursion toward
              the level within h, clipped to [0,1].

Control (placebo): same ticker, same day, same signed distance, placebo
times t_k = t - k minutes for k = 5..30 such that t_k + h <= t (the placebo
window never sees the print). Mean over placebos. This is tighter than the
other-day control: same session, same vol regime, minutes apart. For
h = 30m/60m the placebo room is too small, so the vol-matched other-day
control from gate_events.csv (1-min bars) is reported instead.

PRE-REGISTERED PASS: pooled single names, primary cohort (pre60 excluded),
BOTH directions: excess vs placebo >= +5 pts with 90% bootstrap CI > 0 at
60 s AND 300 s. SPY reported separately (1-min gate showed nothing there).

Outputs: outputs/research/magnet/{gate_trades_events.csv, gate_trades_results.csv,
          gate_trades_summary.md, gate_trades_plot_data.csv}
"""
import os
import glob
import numpy as np
import pandas as pd

ROOT = os.path.expanduser("~/discordBot")
OUT_DIR = os.path.join(ROOT, "outputs/research/magnet")
TR_DIR = os.path.join(OUT_DIR, "trades")
EVENT_FILES = [os.path.join(ROOT, "outputs/research/block_events.csv"),
               os.path.join(ROOT, "outputs/research/multiticker/block_events_multi.csv")]
HORIZONS = {"10s": 10, "30s": 30, "60s": 60, "2m": 120, "5m": 300, "15m": 900, "30m": 1800, "60m": 3600}
PLACEBO_K = range(5, 31)                       # minutes before the print
NOT_LAST_SALE = set("WBGTUZPCNMQ479HRV")        # CTA/UTP conditions that do not update last sale
MIN_DEV = 1e-4
NBOOT = 5000
rng = np.random.default_rng(20261029)
NS = 1_000_000_000


def eligible(df):
    bad = df["conditions"].apply(lambda c: any(ch in NOT_LAST_SALE for ch in c))
    return df[~bad]


def touch_stats(ts, px, t0, level, direction, h):
    """ts/px sorted int64 ns / float arrays. Window (t0, t0+h]. Returns touch, time_to_touch, gap_frac."""
    i0 = np.searchsorted(ts, t0, side="right")
    i1 = np.searchsorted(ts, t0 + h * NS, side="right")
    if i1 <= i0:
        return np.nan, np.nan, np.nan
    seg = px[i0:i1]
    hit = seg >= level if direction == "above" else seg <= level
    if hit.any():
        j = np.argmax(hit)
        return 1.0, (ts[i0 + j] - t0) / NS, 1.0
    ref = px[i0 - 1] if i0 > 0 else seg[0]
    ext = seg.max() if direction == "above" else seg.min()
    gap = (ext - ref) / (level - ref) if level != ref else np.nan
    return 0.0, np.nan, float(np.clip(gap, 0, 1))


def main():
    ev = pd.concat([pd.read_csv(f) for f in EVENT_FILES], ignore_index=True)
    ev["t"] = pd.to_datetime(ev["time"].str[:26].str.strip(), format="mixed").dt.tz_localize("America/New_York")
    ev["minute"] = (ev["t"].dt.hour - 9) * 60 + ev["t"].dt.minute - 30
    ev = ev[(ev["minute"] >= 1) & (ev["minute"] <= 385)].copy()
    ev["day"] = ev["t"].dt.strftime("%Y-%m-%d")
    ev["t_ns"] = ev["t"].dt.tz_convert("UTC").astype("int64")
    files = {os.path.basename(f)[:-8]: f for f in glob.glob(os.path.join(TR_DIR, "*.parquet"))}
    print(f"{len(ev)} RTH prints, {len(files)} ticker-day trade files available")

    rows = []
    for (tk, day), grp in ev.groupby(["ticker", "day"]):
        key = f"{tk}_{day}"
        if key not in files:
            continue
        tr = eligible(pd.read_parquet(files[key]))
        ts = tr["ts"].astype("int64").values
        px = tr["price"].values.astype(float)
        for _, e in grp.iterrows():
            t0 = int(e["t_ns"])
            # drop the print itself from the tape (same price & size within 1s of the stamp)
            self_mask = (np.abs(ts - t0) <= NS) & (px == e["price"])
            ts_e, px_e = (ts[~self_mask], px[~self_mask]) if self_mask.any() else (ts, px)
            i_pre = np.searchsorted(ts_e, t0, side="left")
            if i_pre == 0 or t0 - ts_e[i_pre - 1] > 60 * NS:
                continue
            ref = px_e[i_pre - 1]
            dev = e["price"] / ref - 1
            if abs(dev) < MIN_DEV:
                continue
            direction = "above" if dev > 0 else "below"
            level = e["price"]
            j_pre = np.searchsorted(ts_e, t0 - 60 * NS, side="left")
            pre = px_e[j_pre:i_pre]
            pre60 = bool((pre >= level).any() if direction == "above" else (pre <= level).any())
            j_pre5 = np.searchsorted(ts_e, t0 - 300 * NS, side="left")
            pre5 = px_e[j_pre5:i_pre]
            pre300 = bool((pre5 >= level).any() if direction == "above" else (pre5 <= level).any())
            rec = dict(ticker=tk, day=day, minute=int(e["minute"]), price=level, ref=ref, dev=dev,
                       abs_dev=abs(dev), direction=direction, dollar_value=e["dollar_value"],
                       exchange=e["exchange"], universe="SPY" if tk == "SPY" else "single",
                       pre60=pre60, pre300=pre300, n_trades_pre60=int(i_pre - j_pre))
            for k, h in HORIZONS.items():
                tch, ttt, gap = touch_stats(ts_e, px_e, t0, level, direction, h)
                rec[f"touch_{k}"], rec[f"ttt_{k}"], rec[f"gap_{k}"] = tch, ttt, gap
                pl_t, pl_g = [], []
                for km in PLACEBO_K:
                    tp = t0 - km * 60 * NS
                    if tp + h * NS > t0:
                        continue
                    ip = np.searchsorted(ts_e, tp, side="left")
                    if ip == 0 or tp - ts_e[ip - 1] > 60 * NS:
                        continue
                    lvl_p = px_e[ip - 1] * (1 + dev)
                    ptch, _, pgap = touch_stats(ts_e, px_e, tp, lvl_p, direction, h)
                    if not np.isnan(ptch):
                        pl_t.append(ptch)
                        pl_g.append(pgap)
                rec[f"pl_{k}"] = np.mean(pl_t) if pl_t else np.nan
                rec[f"plgap_{k}"] = np.mean(pl_g) if pl_g else np.nan
                rec[f"n_pl_{k}"] = len(pl_t)
            rows.append(rec)
    df = pd.DataFrame(rows)
    # attach the other-day vol-matched 1-min control for the long horizons
    g1 = pd.read_csv(os.path.join(OUT_DIR, "gate_events.csv"))
    g1["day"] = g1["date"].astype(str)
    g1 = g1[["ticker", "day", "price", "ctlvm_30m", "ctlvm_60m"]].drop_duplicates(["ticker", "day", "price"])
    df = df.merge(g1, on=["ticker", "day", "price"], how="left")
    df["pl_30m"] = df["pl_30m"].fillna(df["ctlvm_30m"])
    df["pl_60m"] = df["pl_60m"].fillna(df["ctlvm_60m"])
    df.to_csv(os.path.join(OUT_DIR, "gate_trades_events.csv"), index=False)
    print(f"Usable prints: {len(df)}; pre60 (already traded there): {df.pre60.mean()*100:.1f}%; "
          f"pre300: {df.pre300.mean()*100:.1f}%")
    print(df.groupby(["universe", "direction"]).size())

    def cell(sub, label, split, value):
        out = []
        for k in HORIZONS:
            t, c, g, pg = (sub[f"touch_{k}"].values, sub[f"pl_{k}"].values,
                           sub[f"gap_{k}"].values, sub[f"plgap_{k}"].values)
            ok = ~np.isnan(t) & ~np.isnan(c)
            if ok.sum() < 10:
                continue
            ex = t[ok] - c[ok]
            bs = rng.choice(ex, (NBOOT, len(ex))).mean(1)
            ttt = sub[f"ttt_{k}"].dropna()
            out.append(dict(split=split, value=value, direction=label, horizon=k, n=int(ok.sum()),
                            touch=t[ok].mean(), placebo=c[ok].mean(), excess=ex.mean(),
                            ci_lo=np.quantile(bs, .05), ci_hi=np.quantile(bs, .95),
                            gap=np.nanmean(g[ok]), gap_placebo=np.nanmean(pg[ok]),
                            med_ttt_s=ttt.median() if len(ttt) else np.nan))
        return out

    res = []
    for cohort, dfc in (("primary_no_pre60", df[~df.pre60]), ("all", df), ("pre60_only", df[df.pre60])):
        for d in ("above", "below"):
            sub = dfc[dfc.direction == d]
            for u in ("single", "SPY", "pooled"):
                s2 = sub if u == "pooled" else sub[sub.universe == u]
                res += cell(s2, d, f"{cohort}|universe", u)
            if cohort != "primary_no_pre60":
                continue
            s3 = sub[sub.universe == "single"].copy()
            if len(s3) < 30:
                continue
            s3["dev_terc"] = pd.qcut(s3.abs_dev, 3, labels=["dev_lo", "dev_mid", "dev_hi"])
            s3["dv_terc"] = pd.qcut(s3.dollar_value, 3, labels=["dv_lo", "dv_mid", "dv_hi"])
            s3["tod"] = pd.cut(s3.minute, [0, 90, 270, 390], labels=["open90", "midday", "last120"])
            s3["venue"] = np.where(s3.exchange == "D", "TRF_dark", "lit")
            for col in ("dev_terc", "dv_terc", "tod", "venue", "ticker"):
                for v in sorted(s3[col].dropna().unique()):
                    res += cell(s3[s3[col] == v], d, f"{cohort}|{col}", str(v))
    res = pd.DataFrame(res)
    res.to_csv(os.path.join(OUT_DIR, "gate_trades_results.csv"), index=False)
    res[res.split.str.endswith("|universe")].to_csv(os.path.join(OUT_DIR, "gate_trades_plot_data.csv"), index=False)

    prim = res[(res.split == "primary_no_pre60|universe") & (res.value == "single")]
    ok = all(((prim.direction == d) & (prim.horizon == k) & (prim.excess >= 0.05) & (prim.ci_lo > 0)).any()
             for d in ("above", "below") for k in ("60s", "5m"))
    lines = [f"# Block-print magnet gate, TRADE LEVEL ({df.day.min()} to {df.day.max()}, {len(df)} RTH prints, "
             f"{df.ticker.nunique()} tickers, {(~df.pre60).sum()} in primary cohort)",
             "ref = last eligible trade before the print; touch = any trade at/through the print level within h; "
             "placebo = same ticker/day/distance at t-5..t-30 min (30m/60m use the other-day vol-matched 1-min control). "
             f"pre60 = level already traded in the 60 s before the stamp (excluded from primary): {df.pre60.mean()*100:.0f}% of prints.",
             "| cohort | universe | dir | h | n | touch | placebo | excess pts [90% CI] | gap closed (print/placebo) | median s to touch |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for cohort in ("primary_no_pre60", "all", "pre60_only"):
        for u in ("single", "SPY"):
            for _, r in res[(res.split == f"{cohort}|universe") & (res.value == u)].iterrows():
                lines.append(f"| {cohort} | {u} | {r.direction} | {r.horizon} | {r.n} | {r.touch:.3f} | {r.placebo:.3f} | "
                             f"{r.excess*100:+.1f} [{r.ci_lo*100:+.1f}, {r.ci_hi*100:+.1f}] | "
                             f"{r.gap:.2f} / {r.gap_placebo:.2f} | {r.med_ttt_s:.0f} |")
    lines.append(f"Pre-registered criterion: single names, primary cohort, both directions, excess >= +5 pts with 90% CI > 0 "
                 f"at 60s AND 5m. Verdict: {'PASS' if ok else 'FAIL'}. {len(res)} cells reported "
                 f"(~{len(res)*0.1:.0f} expected false positives at 90%).")
    with open(os.path.join(OUT_DIR, "gate_trades_summary.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
