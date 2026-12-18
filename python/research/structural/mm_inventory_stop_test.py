#!/usr/bin/env python3
"""
mm_inventory_stop_test.py
=============================
Step 2 of James's requested MM-bot next-steps plan (2026-10-30): before
deciding whether to redeploy the full RL policy live, test a much simpler,
interpretable fix inspired by what the RL policy actually learned (skew_bps
vs. inventory correlation -0.95, i.e. inventory-aware unwinding) -- rather
than a black-box policy, a simple rule: "if |inventory| crosses a threshold,
quote aggressively on the unwind side (min half_spread + max skew toward
flattening) instead of the normal zero-skew baseline quote."

Mechanics (mm_env.py action space, half_spread_bps in [0.5,15], skew_bps in
[-8,8]): sell_dist_bps = half_spread_bps + skew_bps, buy_dist_bps =
half_spread_bps - skew_bps. To unwind a LONG position aggressively, want
sell_dist_bps small -> skew_bps = -8 (most negative allowed) + half_spread
at its floor (0.5) -> sell_dist_bps clamped to 0.01 (near-certain fill),
buy_dist_bps = 0.5+8 = 8.5 (passive, won't add to the long). Mirror for
short.

Tested on the SAME 19 real SOXL historical trading days (mm_env.py
"historical" mode) used for the RL-vs-baseline and spread-width-sweep
checks, same 30-repeat structure, so results are directly comparable to:
  - k=1.0 baseline (established 2026-10-30): mean reward 51.46,
    98.6% episodes profitable, mean |inventory| 8.31, max |inventory| 19.5
  - full RL policy on same days (established 2026-10-30): mean reward
    58.66, 73.4% paired win rate vs baseline

Sweeps stop-trigger threshold as a fraction of inventory_cap (30 shares):
0.3 (9 sh), 0.5 (15 sh), 0.7 (21 sh), 0.9 (27 sh), plus a no-stop (1.0,
never triggers within cap since inventory can't exceed cap) control run
identical to the k=1.0 baseline for a sanity check.

Run: /home/jhcv/discordBot/venv/bin/python3 python/research/structural/mm_inventory_stop_test.py
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats as sstats

REPO = os.path.expanduser("~/discordBot")
sys.path.insert(0, os.path.join(REPO, "python", "rl"))
from mm_env import MarketMakerEnv, MMEnvConfig  # noqa

OUT = os.path.join(REPO, "outputs", "research", "structural")
THRESHOLDS = [1.0, 0.9, 0.7, 0.5, 0.3]  # fraction of inventory_cap; 1.0 = never triggers (baseline control)
N_REPEATS = 30


def run_episode(env, day, threshold_frac, rng):
    cap = env.cfg.inventory_cap
    threshold = threshold_frac * cap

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
    n_stop_triggers = 0
    inv_abs_sum = 0.0
    inv_nonzero_steps = 0
    max_abs_inv = 0.0
    n_steps = 0

    for _ in range(env._n_steps - 1):
        market_spread_bps = env.spread_path[env.t]
        inv = env.inventory
        if abs(inv) >= threshold:
            n_stop_triggers += 1
            half_spread_bps = 0.5
            skew_bps = -8.0 if inv > 0 else 8.0   # unwind: sell aggressively if long, buy aggressively if short
        else:
            half_spread_bps = market_spread_bps / 2.0   # same as the k=1.0 baseline
            skew_bps = 0.0
        action = np.array([half_spread_bps, skew_bps], dtype=np.float32)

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
        n_stop_triggers=n_stop_triggers,
        mean_abs_inventory=inv_abs_sum / max(n_steps, 1),
        frac_steps_nonzero_inv=inv_nonzero_steps / max(n_steps, 1),
        max_abs_inventory=max_abs_inv, networth=info["networth"],
    )


def main():
    cfg = MMEnvConfig(mode="historical", seed=1)
    env = MarketMakerEnv(cfg)
    days = env._historical_days
    print(f"{len(days)} real historical SOXL trading days loaded, inventory_cap={env.cfg.inventory_cap}")

    rows = []
    for thr in THRESHOLDS:
        for rep in range(N_REPEATS):
            for day in days:
                rng = np.random.default_rng(2000 + rep * 1000 + hash(day["date"]) % 1000)
                res = run_episode(env, day, thr, rng)
                res["threshold_frac"] = thr
                res["rep"] = rep
                res["date"] = day["date"]
                rows.append(res)
        print(f"  threshold_frac={thr} done")

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "mm_inventory_stop_test_raw.csv"), index=False)

    summary = df.groupby("threshold_frac").agg(
        n_episodes=("total_reward", "size"),
        mean_total_reward=("total_reward", "mean"),
        std_total_reward=("total_reward", "std"),
        mean_spread_capture=("spread_capture", "mean"),
        mean_inventory_mark_pnl=("inventory_mark_pnl", "mean"),
        mean_n_fills=("n_fills", "mean"),
        mean_n_stop_triggers=("n_stop_triggers", "mean"),
        mean_abs_inventory=("mean_abs_inventory", "mean"),
        mean_frac_nonzero_inv=("frac_steps_nonzero_inv", "mean"),
        mean_max_abs_inventory=("max_abs_inventory", "mean"),
        frac_episodes_profitable=("total_reward", lambda x: (x > 0).mean()),
    ).reset_index().sort_values("threshold_frac", ascending=False)
    summary.to_csv(os.path.join(OUT, "mm_inventory_stop_test_summary.csv"), index=False)
    print("\n" + summary.to_string(index=False))

    # paired test: best stop-threshold vs control (1.0 = no stop)
    control = df[df["threshold_frac"] == 1.0].set_index(["date", "rep"])["total_reward"]
    best_thr = summary.loc[summary["mean_total_reward"].idxmax(), "threshold_frac"]
    best = df[df["threshold_frac"] == best_thr].set_index(["date", "rep"])["total_reward"]
    paired = pd.concat([control, best], axis=1, keys=["control", "stop"]).dropna()
    diff = paired["stop"] - paired["control"]
    tstat, pval = sstats.ttest_1samp(diff, 0)
    win_rate = (diff > 0).mean()

    with open(os.path.join(OUT, "mm_inventory_stop_test_summary.md"), "w") as f:
        f.write("# Simple inventory-triggered stop vs. baseline (real-data test)\n\n")
        f.write("Step 2 of James's MM-bot next-steps plan (2026-10-30): test a simple, interpretable "
                "inventory stop (quote aggressively on the unwind side once |inventory| crosses a "
                "threshold) inspired by the RL policy's learned skew-vs-inventory behavior, before "
                "deciding whether to redeploy the full RL policy live. Same 19 real SOXL historical "
                f"days, {N_REPEATS} repeats/day as the earlier RL-vs-baseline and spread-width checks.\n\n")
        f.write(summary.to_markdown(index=False))
        f.write(f"\n\n## Comparison\n\n")
        f.write(f"Best threshold: {best_thr} (fraction of inventory_cap={env.cfg.inventory_cap}). "
                f"Paired vs. no-stop control: win rate {win_rate:.1%}, mean diff {diff.mean():+.3f} "
                f"(t={tstat:.2f}, p={pval:.4f}), over {len(paired)} day-reps.\n\n")
        f.write("Reference points from earlier checks (same days/repeats structure):\n")
        f.write("- k=1.0 baseline (established earlier): mean reward 51.46, 98.6% profitable, "
                "mean |inventory| 8.31\n")
        f.write("- Full RL policy on same days: mean reward 58.66, 73.4% paired win rate vs baseline\n")

    print(f"\nBest threshold_frac={best_thr}: win rate {win_rate:.1%} vs no-stop control, "
          f"mean diff {diff.mean():+.3f} (t={tstat:.2f}, p={pval:.4f})")
    print(f"Wrote {OUT}/mm_inventory_stop_test_summary.md")


if __name__ == "__main__":
    main()
