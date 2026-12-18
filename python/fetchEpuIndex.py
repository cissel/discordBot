#!/usr/bin/env python3
"""
fetchEpuIndex.py
==================
Backfills the Baker-Bloom-Davis daily Economic Policy Uncertainty Index for
the United States (FRED USEPUINDXD, free, no key, 1985-present) for the
economic_policy_uncertainty candidate.

Output: outputs/markets/cache/epu_index.csv
Columns: date, epu

Usage:
  venv/bin/python3 python/fetchEpuIndex.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=USEPUINDXD"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/epu_index.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/epu_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/epu_raw.csv")
    df.columns = ["date", "epu"]
    df["epu"] = pd.to_numeric(df["epu"], errors="coerce")
    df = df.dropna(subset=["epu"]).reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min()} - {df.date.max()}")


if __name__ == "__main__":
    main()
