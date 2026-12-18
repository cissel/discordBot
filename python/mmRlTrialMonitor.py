#!/usr/bin/env python3
"""
mmRlTrialMonitor.py
=======================
Daily monitor for the SOXL RL-policy paper trial (started 2026-10-30, see
outputs/research/structural/mm_rl_paper_trial_plan.md for the pre-registered
stop rule and evaluation criteria -- fixed BEFORE the trial started, do not
edit those after seeing results).

Computes real FIFO P&L from the LOCAL fills log, restricted to fills AFTER
the trial start marker (so historical pre-kill fills from Sept-Oct 19 don't
contaminate the trial's numbers), checks the pre-registered stop rule, and
posts a daily summary to #test-env.

Run: /home/jhcv/discordBot/venv/bin/python3 python/mmRlTrialMonitor.py --post
(cron: once daily after the EOD flatten, e.g. 16:05 ET)
"""
import os
import sys
import json
import argparse
import datetime

import pandas as pd

REPO = os.path.expanduser("~/discordBot")
MARKER_PATH = os.path.join(REPO, "outputs", "markets", "mm_rl_trial_marker.json")
FILLS_LOG = os.path.join(REPO, "outputs", "markets", "mm_fills_log_SOXL.csv")

STOP_DAYS = 10
STOP_CUM_LOSS = -300.0
STOP_DAY_LOSS = -150.0
OLD_BASELINE_PER_FILL = -0.2894
PROJECTED_RL_PER_FILL = -0.10


def fifo_realized_pnl(fills):
    inv_lots = []
    realized = 0.0
    net_qty = 0.0
    import numpy as np
    for _, r in fills.iterrows():
        qty = float(r["qty"])
        price = float(r["filled_avg_price"])
        side = 1 if r["side"] == "buy" else -1
        if net_qty == 0 or np.sign(net_qty) == side:
            inv_lots.append([qty, price])
            net_qty += side * qty
        else:
            remaining = qty
            while remaining > 1e-9 and inv_lots:
                lot_qty, lot_price = inv_lots[0]
                take = min(lot_qty, remaining)
                pnl = (price - lot_price) * take if side == -1 else (lot_price - price) * take
                realized += pnl
                lot_qty -= take
                remaining -= take
                net_qty += side * take
                if lot_qty <= 1e-9:
                    inv_lots.pop(0)
                else:
                    inv_lots[0][0] = lot_qty
            if remaining > 1e-9:
                inv_lots.append([remaining, price])
    return realized


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--post", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(MARKER_PATH):
        print("ERROR: no trial marker found -- run mmRlTrialMonitor.py --init first", file=sys.stderr)
        sys.exit(1)
    with open(MARKER_PATH) as f:
        marker = json.load(f)
    trial_start = pd.Timestamp(marker["trial_start_utc"])

    fills = pd.read_csv(FILLS_LOG, parse_dates=["filled_at"])
    fills["filled_at"] = pd.to_datetime(fills["filled_at"], utc=True, format="mixed")
    trial_fills = fills[fills["filled_at"] >= trial_start].sort_values("filled_at").reset_index(drop=True)

    n_fills = len(trial_fills)
    realized = fifo_realized_pnl(trial_fills) if n_fills else 0.0
    per_fill = realized / n_fills if n_fills else 0.0

    trial_fills_et = trial_fills.copy()
    if n_fills:
        trial_fills_et["date_et"] = trial_fills_et["filled_at"].dt.tz_convert("America/New_York").dt.date
        by_day = trial_fills_et.groupby("date_et").apply(
            lambda g: fifo_realized_pnl(g), include_groups=False
        )
        worst_day = by_day.min()
        worst_day_date = by_day.idxmin()
        n_trading_days = by_day.shape[0]
    else:
        worst_day, worst_day_date, n_trading_days = 0.0, None, 0

    today = datetime.date.today()
    calendar_days_elapsed = max((today - trial_start.tz_convert("America/New_York").date()).days + 1, 1)

    stop_triggered = None
    if n_trading_days >= STOP_DAYS:
        stop_triggered = f"reached {STOP_DAYS} trading days"
    elif realized <= STOP_CUM_LOSS:
        stop_triggered = f"cumulative loss ${realized:,.2f} <= stop ${STOP_CUM_LOSS:,.2f}"
    elif worst_day <= STOP_DAY_LOSS:
        stop_triggered = f"single-day loss ${worst_day:,.2f} on {worst_day_date} <= stop ${STOP_DAY_LOSS:,.2f}"

    lines = []
    lines.append("```")
    lines.append(f"MM RL paper trial (SOXL) -- day {n_trading_days}/{STOP_DAYS} with fills "
                 f"(calendar day {calendar_days_elapsed} since {trial_start.date()})")
    lines.append(f"  fills this trial: {n_fills}")
    lines.append(f"  realized P&L:     ${realized:,.2f}")
    lines.append(f"  $/fill:           ${per_fill:+.4f}  "
                 f"(old baseline {OLD_BASELINE_PER_FILL:+.4f}, sim projection {PROJECTED_RL_PER_FILL:+.4f})")
    if worst_day_date is not None:
        lines.append(f"  worst single day: ${worst_day:,.2f} on {worst_day_date}")
    lines.append(f"  stop rule: {STOP_DAYS} days OR ${STOP_CUM_LOSS:,.0f} cum OR ${STOP_DAY_LOSS:,.0f} single-day")
    if stop_triggered:
        lines.append(f"  *** STOP TRIGGERED: {stop_triggered} *** -- evaluate against pre-registered criteria now")
    lines.append("```")
    text = "\n".join(lines)
    print(text)

    if args.post:
        from discordPost import post
        post("test-env", text)
        print("[mmRlTrialMonitor] posted to #test-env")

    if stop_triggered:
        sys.exit(2)  # distinct exit code so cron/log monitoring can flag it


if __name__ == "__main__":
    main()
