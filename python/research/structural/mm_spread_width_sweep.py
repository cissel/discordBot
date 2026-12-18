#!/usr/bin/env python3
"""
mm_spread_width_sweep.py
===========================
James asked (Oct 30 2026): would widening spreads increase probability of
profitability, or does it just increase probability of holding inventory
through adverse directional moves instead? Testing directly rather than
reasoning abstractly, using the same real-historical-day replay
infrastructure as mm_rl_real_data_check.py (mm_env.py's "historical" mode:
REAL observed SOXL mid/spread path, synthetic fill-probability model).

Sweeps a fixed multiplier k on the production baseline rule's half-spread
(half_spread_bps = k * market_half_spread_bps, skew always 0, same as the
real baseline otherwise) across k in {1.0 (real baseline), 1.25, 1.5, 2.0,
3.0, 4.0} on the 19 real SOXL trading days that led to the Oct 19 kill, 30
repeats each (fill randomness only; price/spread path is fixed/real).
Tracks, per episode:
  - total reward (full P&L: spread_capture + inventory_mark_pnl - risk_penalty
    - holding_cost - flatten_cost, i.e. the actual economic outcome)
  - spread_capture only (the "good" per-fill edge component)
  - inventory_mark_pnl only (the directional/adverse-move component)
  - n_fills
  - mean |inventory| across the day (exposure-to-adverse-moves proxy)
  - max |inventory| reached
  - fraction of steps with nonzero inventory ("time at risk")

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/mm_spread_width_sweep.py
"""
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.expanduser("~/discordBot")
sys.path.insert(0, os.path.join(REPO, "python", "rl"))
from mm_env import MarketMakerEnv, MMEnvConfig  # noqa

OUT = os.path.join(REPO, "outputs", "research", "structural")
MULTIPLIERS = [1.0, 1.25, 1.5, 2.0, 3.0, 4.0]
N_REPEATS = 30


def run_episode(env, day, k, rng):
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
    env._rng = rng

    total_reward = 0.0
    total_spread_capture = 0.0
    total_inv_pnl = 0.0
    n_fills = 0
    inv_abs_sum = 0.0
    inv_nonzero_steps = 0
    max_abs_inv = 0.0
    n_steps = 0

    for _ in range(env._n_steps - 1):
        market_spread_bps = env.spread_path[env.t]
        action = np.array([k * market_spread_bps / 2.0, 0.0], dtype=np.float32)
        obs, r, term, trunc, info = env.step(action)
        total_reward += r
        total_spread_capture += info["spread_capture"]
        total_inv_pnl += info["inventory_mark_pnl"]
        n_fills += int(info["filled_buy"]) + int(info["filled_sell"])
        inv_abs = abs(info["inventory"])
        inv_abs_sum += inv_abs
        if inv_abs > 1e-9:
            inv_nonzero_steps += 1
        max_abs_inv = max(max_abs_inv, inv_abs)
        n_steps += 1
        if term or trunc:
            break

    return dict(
        total_reward=total_reward, spread_capture=total_spread_capture,
        inventory_mark_pnl=total_inv_pnl, n_fills=n_fills,
        mean_abs_inventory=inv_abs_sum / max(n_steps, 1),
        frac_steps_nonzero_inv=inv_nonzero_steps / max(n_steps, 1),
        max_abs_inventory=max_abs_inv, networth=info["networth"],
    )


def main():
    cfg = MMEnvConfig(mode="historical", seed=1)
    env = MarketMakerEnv(cfg)
    days = env._historical_days
    print(f"{len(days)} real historical SOXL trading days loaded")

    rows = []
    for k in MULTIPLIERS:
        for rep in range(N_REPEATS):
            for day in days:
                rng = np.random.default_rng(1000 + rep * 1000 + hash(day["date"]) % 1000)
                res = run_episode(env, day, k, rng)
                res["k"] = k
                res["rep"] = rep
                res["date"] = day["date"]
                rows.append(res)
        print(f"  k={k} done")

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "mm_spread_width_sweep_raw.csv"), index=False)

    summary = df.groupby("k").agg(
        n_episodes=("total_reward", "size"),
        mean_total_reward=("total_reward", "mean"),
        std_total_reward=("total_reward", "std"),
        mean_spread_capture=("spread_capture", "mean"),
        mean_inventory_mark_pnl=("inventory_mark_pnl", "mean"),
        std_inventory_mark_pnl=("inventory_mark_pnl", "std"),
        mean_n_fills=("n_fills", "mean"),
        mean_abs_inventory=("mean_abs_inventory", "mean"),
        mean_frac_nonzero_inv=("frac_steps_nonzero_inv", "mean"),
        mean_max_abs_inventory=("max_abs_inventory", "mean"),
        frac_episodes_profitable=("total_reward", lambda x: (x > 0).mean()),
    ).reset_index()
    summary["spread_capture_per_fill"] = summary["mean_spread_capture"] / summary["mean_n_fills"]
    summary["reward_sharpe"] = summary["mean_total_reward"] / summary["std_total_reward"]
    summary.to_csv(os.path.join(OUT, "mm_spread_width_sweep_summary.csv"), index=False)

    print("\n" + summary.to_string(index=False))

    with open(os.path.join(OUT, "mm_spread_width_sweep_summary.md"), "w") as f:
        f.write("# Does widening MM spreads help profitability, or just change inventory risk? (real-data sweep)\n\n")
        f.write(f"James's question (2026-10-30): would widening spreads increase probability of "
                f"profitability, or does it just increase probability of holding inventory through "
                f"adverse directional moves instead? Tested with a fixed half-spread multiplier k "
                f"(half_spread_bps = k x market_half_spread_bps, zero skew, otherwise identical to the "
                f"real production baseline rule) on the SAME 19 real SOXL historical trading days "
                f"(mm_env.py 'historical' mode) that led to the Oct 19 2026 kill, {N_REPEATS} repeats "
                "per day (fill randomness only -- price/spread path is real and fixed).\n\n")
        f.write(summary.to_markdown(index=False))
        f.write("\n\n## Answer\n\n")

        k1 = summary[summary["k"] == 1.0].iloc[0]
        kmax = summary[summary["k"] == MULTIPLIERS[-1]].iloc[0]
        best_reward_row = summary.loc[summary["mean_total_reward"].idxmax()]
        f.write(f"At k=1.0 (current baseline): mean total reward {k1['mean_total_reward']:.3f}, "
                f"{k1['frac_episodes_profitable']:.1%} of episodes profitable, mean |inventory| "
                f"{k1['mean_abs_inventory']:.2f} shares, {k1['mean_frac_nonzero_inv']:.1%} of the day "
                f"holding a nonzero position.\n\n")
        f.write(f"At k={MULTIPLIERS[-1]} (widest tested): mean total reward {kmax['mean_total_reward']:.3f}, "
                f"{kmax['frac_episodes_profitable']:.1%} profitable, mean |inventory| "
                f"{kmax['mean_abs_inventory']:.2f} shares, {kmax['mean_frac_nonzero_inv']:.1%} time-at-risk.\n\n")
        f.write(f"Best mean total reward: k={best_reward_row['k']} "
                f"({best_reward_row['mean_total_reward']:.3f}).\n\n")

    print(f"\nWrote {OUT}/mm_spread_width_sweep_summary.md")


if __name__ == "__main__":
    main()
