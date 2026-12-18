#!/usr/bin/env python3
"""
mm_rl_real_data_check.py
===========================
Honest check requested by James (Oct 30 2026): would the already-trained,
already-validated RL quoting policy (python/rl/models/ppo_mm_mixed_1000000.zip,
59-69% win rate vs. baseline in the mm_env.py "historical" simulation) have
actually avoided the real losses that got the SOXL/TQQQ/GME market-making
bots killed on Oct 19 2026 (-$0.27/fill over 6,766 real SOXL fills)?

IMPORTANT METHODOLOGY CAVEAT (stated up front, not buried): mm_env.py's
"historical" mode replays the REAL observed mid/spread PATH from
mm_cycle_log_SOXL.csv, but still uses a SYNTHETIC fill-probability curve
(_fill_prob in mm_env.py) for BOTH the baseline and the RL policy, because
real tick-level fill/queue data doesn't exist. This script does NOT change
that -- it is not possible to re-simulate what would have ACTUALLY filled
differently with a different quote without a tick-level order book, which
this repo does not have. What this script DOES do, that the Oct 2026
validation did not:
  1. Reproduces the REAL observed baseline performance independently from
     the actual fills log (ground truth for what really happened).
  2. Checks whether the environment's SYNTHETIC fill model, when run with
     the baseline action, produces a spread-capture-per-fill distribution
     in the same ballpark as what the REAL fills log shows -- a sanity/
     calibration check on whether the simulation is trustworthy enough to
     use its RL-vs-baseline comparison as a credible estimate.
  3. Runs the RL policy against the REAL historical SOXL mid/spread path
     (not synthetic days) across every logged trading day, and compares its
     simulated P&L to the baseline's simulated P&L on those SAME real days.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/mm_rl_real_data_check.py
"""
import os
import sys
import csv
import datetime as dt

import numpy as np
import pandas as pd

REPO = os.path.expanduser("~/discordBot")
sys.path.insert(0, os.path.join(REPO, "python", "rl"))
from mm_env import MarketMakerEnv, MMEnvConfig, _load_historical_days, _fill_prob, CYCLE_LOG  # noqa

from stable_baselines3 import PPO

OUT = os.path.join(REPO, "outputs", "research", "structural")
FILLS_LOG = os.path.join(REPO, "outputs", "markets", "mm_fills_log_SOXL.csv")
MODEL_PATH = os.path.join(REPO, "python", "rl", "models", "ppo_mm_mixed_1000000.zip")


# ── Part 1: reproduce the REAL observed baseline performance ────────────────
def real_baseline_stats():
    cyc = pd.read_csv(CYCLE_LOG, parse_dates=["timestamp"])
    cyc = cyc[cyc["halted"] != True].dropna(subset=["mid"])  # noqa: E712
    cyc = cyc.sort_values("timestamp").reset_index(drop=True)
    # cyc["timestamp"] is naive US/Eastern (confirmed: 09:44 local = just after
    # 9:30am market open, not 09:44 UTC which would be pre-market).

    fills = pd.read_csv(FILLS_LOG, parse_dates=["filled_at"])
    # fills["filled_at"] is UTC (confirmed: first fill 13:38 UTC = 9:38am ET,
    # right after open) -- convert to naive US/Eastern to match the cycle log.
    fills["filled_at"] = pd.to_datetime(fills["filled_at"], utc=True) \
        .dt.tz_convert("America/New_York").dt.tz_localize(None)
    fills["filled_avg_price"] = fills["filled_avg_price"].astype(float)
    fills["qty"] = fills["qty"].astype(float)
    fills = fills.sort_values("filled_at").reset_index(drop=True)

    # match each fill to the most recent cycle snapshot's mid (asof join)
    cyc_small = cyc[["timestamp", "mid"]].rename(columns={"timestamp": "filled_at"})
    merged = pd.merge_asof(fills, cyc_small, on="filled_at", direction="backward")
    merged = merged.dropna(subset=["mid"])

    # spread_capture per fill: buy below mid = positive edge, sell above mid = positive edge
    merged["spread_capture"] = np.where(
        merged["side"] == "buy",
        (merged["mid"] - merged["filled_avg_price"]) * merged["qty"],
        (merged["filled_avg_price"] - merged["mid"]) * merged["qty"],
    )

    # FIFO realized P&L (true baseline economic outcome, ignores any open inventory marked flat at the end)
    inv_lots = []  # list of [qty, price] for whichever side is currently net long/short
    realized = 0.0
    net_qty = 0.0
    for _, r in fills.iterrows():
        qty = r["qty"]
        price = r["filled_avg_price"]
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

    return dict(
        n_fills=len(fills),
        n_matched_to_mid=len(merged),
        real_spread_capture_total=float(merged["spread_capture"].sum()),
        real_spread_capture_per_fill=float(merged["spread_capture"].mean()),
        real_fifo_realized_pnl=float(realized),
        real_fifo_pnl_per_fill=float(realized) / len(fills),
        n_trading_days=cyc["timestamp"].dt.date.nunique(),
    ), merged


# ── Part 2: run baseline and RL policy through the ENV's historical replay ──
def env_action_for_baseline(market_spread_bps):
    # production rule: quote exactly at the touch, zero skew
    return np.array([market_spread_bps / 2.0, 0.0], dtype=np.float32)


def run_policy_on_real_days(policy, n_repeats=20, seed0=1000):
    """policy: callable(obs, market_spread_bps) -> action, OR None for baseline."""
    cfg = MMEnvConfig(mode="historical", seed=seed0)
    env = MarketMakerEnv(cfg)
    days = env._historical_days
    results = []
    for rep in range(n_repeats):
        for day in days:
            env.cfg.seed = seed0 + rep
            env._rng = np.random.default_rng(seed0 + rep * 1000 + hash(day["date"]) % 1000)
            env.mid_path = day["mid"]
            env.spread_path = day["spread"]
            env.t = 0
            env.mid = env.mid_path[0]
            env.inventory = 0.0
            env.inventory_before = 0.0
            env.avg_entry = env.mid
            env.cash = 0.0
            env.prev_networth = 0.0
            env.day_realized_pnl = 0.0
            env._n_steps = len(env.mid_path)

            obs = env._obs()
            total_reward = 0.0
            total_spread_capture = 0.0
            n_fills = 0
            for _ in range(env._n_steps - 1):
                market_spread_bps = env.spread_path[env.t]
                if policy is None:
                    action = env_action_for_baseline(market_spread_bps)
                else:
                    action, _ = policy.predict(obs, deterministic=True)
                obs, r, term, trunc, info = env.step(action)
                total_reward += r
                total_spread_capture += info["spread_capture"]
                n_fills += int(info["filled_buy"]) + int(info["filled_sell"])
                if term or trunc:
                    break
            results.append(dict(date=day["date"], rep=rep, total_reward=total_reward,
                                 spread_capture=total_spread_capture, n_fills=n_fills,
                                 networth=info["networth"]))
    return pd.DataFrame(results)


def main():
    print("=== Part 1: real observed baseline performance (ground truth) ===")
    real_stats, merged = real_baseline_stats()
    for k, v in real_stats.items():
        print(f"  {k}: {v}")

    print("\n=== Part 2: replay baseline rule through mm_env's historical mode ===")
    sim_base = run_policy_on_real_days(None, n_repeats=20)
    sim_base_per_fill = sim_base["spread_capture"].sum() / sim_base["n_fills"].sum()
    print(f"  simulated days x reps: {len(sim_base)}, total fills: {sim_base['n_fills'].sum()}")
    print(f"  simulated baseline spread_capture per fill: {sim_base_per_fill:.4f}")
    print(f"  REAL baseline spread_capture per fill:       {real_stats['real_spread_capture_per_fill']:.4f}")
    calib_ratio = sim_base_per_fill / real_stats['real_spread_capture_per_fill'] if real_stats['real_spread_capture_per_fill'] else np.nan
    print(f"  calibration ratio (sim/real): {calib_ratio:.2f}")

    print("\n=== Part 3: run the RL policy on the SAME real historical days ===")
    model = PPO.load(MODEL_PATH)
    sim_rl = run_policy_on_real_days(model, n_repeats=20)
    sim_rl_per_fill = sim_rl["spread_capture"].sum() / sim_rl["n_fills"].sum()
    print(f"  RL policy spread_capture per fill: {sim_rl_per_fill:.4f}")
    print(f"  RL policy total simulated reward (mean/day-rep): {sim_rl['total_reward'].mean():.3f}")
    print(f"  baseline total simulated reward (mean/day-rep):  {sim_base['total_reward'].mean():.3f}")

    # paired comparison per (date, rep)
    merged_cmp = sim_base.merge(sim_rl, on=["date", "rep"], suffixes=("_base", "_rl"))
    merged_cmp["reward_diff"] = merged_cmp["total_reward_rl"] - merged_cmp["total_reward_base"]
    win_rate = (merged_cmp["reward_diff"] > 0).mean()
    mean_diff = merged_cmp["reward_diff"].mean()
    from scipy import stats as sstats
    tstat, pval = sstats.ttest_1samp(merged_cmp["reward_diff"], 0)

    print(f"\n  paired win rate (RL beats baseline): {win_rate:.1%} over {len(merged_cmp)} day-reps")
    print(f"  mean paired reward diff: {mean_diff:+.3f} (t={tstat:.2f}, p={pval:.4f})")

    # ── extrapolation to the real $ loss ──
    real_per_fill = real_stats["real_fifo_pnl_per_fill"]
    n_real_fills = real_stats["n_fills"]
    real_total = real_stats["real_fifo_realized_pnl"]
    # scale factor: how much better (in spread-capture terms) did RL do per fill, in the SIMULATION
    sim_edge_per_fill = sim_rl_per_fill - sim_base_per_fill
    projected_rl_per_fill = real_per_fill + sim_edge_per_fill  # naive additive projection
    projected_rl_total = projected_rl_per_fill * n_real_fills

    with open(os.path.join(OUT, "mm_rl_real_data_check_summary.md"), "w") as f:
        f.write("# MM bot kill decision: would the validated RL policy have helped? (real-data check)\n\n")
        f.write("Requested by James 2026-10-30, after questioning whether the MM bots were actually "
                "GPU/speed-constrained (they were not -- see chat) and whether the already-trained, "
                "never-deployed RL policy would have changed the kill outcome.\n\n")
        f.write("## Part 1: real observed baseline (ground truth, from mm_fills_log_SOXL.csv)\n\n")
        for k, v in real_stats.items():
            f.write(f"- {k}: {v}\n")
        f.write(f"\n**Real baseline P&L: ${real_total:,.2f} over {n_real_fills} fills "
                f"(${real_per_fill:+.4f}/fill), {real_stats['n_trading_days']} trading days.**\n\n")
        f.write("## Part 2: simulation calibration check\n\n")
        f.write(f"Replaying the EXACT baseline rule (quote at touch, zero skew) through mm_env.py's "
                f"'historical' mode (real mid/spread path, synthetic fill-probability model) on the same "
                f"days gives a simulated spread-capture/fill of {sim_base_per_fill:.4f} vs the REAL observed "
                f"{real_stats['real_spread_capture_per_fill']:.4f} (ratio {calib_ratio:.2f}). ")
        if 0.3 < calib_ratio < 3.0:
            f.write("Reasonably close - the simulation's fill model is in the right ballpark.\n\n")
        else:
            f.write("NOT close - the simulation's synthetic fill-probability model does not match reality "
                    "well, so treat the RL-vs-baseline comparison below as a rough directional signal only, "
                    "not a precise dollar estimate.\n\n")
        f.write("## Part 3: RL policy vs baseline, same real historical days\n\n")
        f.write(f"- RL policy win rate vs baseline (paired, {len(merged_cmp)} day-reps): {win_rate:.1%}\n")
        f.write(f"- mean paired reward diff: {mean_diff:+.3f} (t={tstat:.2f}, p={pval:.4f})\n")
        f.write(f"- RL spread_capture/fill: {sim_rl_per_fill:.4f} vs baseline {sim_base_per_fill:.4f} "
                f"(simulated edge: {sim_edge_per_fill:+.4f}/fill)\n\n")
        f.write("## Bottom line\n\n")
        f.write(f"Naive extrapolation (real baseline $/fill + simulated RL edge/fill): "
                f"${projected_rl_per_fill:+.4f}/fill x {n_real_fills} fills = **${projected_rl_total:,.2f}** "
                f"vs the real ${real_total:,.2f} loss that triggered the kill.\n\n")
        f.write("CAVEAT: this is a projection built on a synthetic fill-probability model that was never "
                "validated against real tick-level fill/queue data (explicitly flagged in mm_env.py's own "
                "docstring). It answers 'does the simulation consistently say the RL policy is better, on "
                "the actual days that mattered' (useful for a go/no-go decision on trying it live) -- it "
                "does NOT prove the RL policy would have actually turned the real $ loss into a profit.\n")

    print(f"\nWrote {OUT}/mm_rl_real_data_check_summary.md")


if __name__ == "__main__":
    main()
