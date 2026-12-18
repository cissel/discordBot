#!/usr/bin/env python3
"""
fetchMoneyMarketFundCash.py
============================
Backfills FRED RMFSL (Retail Money Market Funds, monthly, seasonally
adjusted, billions $) for the money_market_fund_cash_sidelines candidate.

NOTE on scope: RMFSL is the RETAIL component of M2 money-market funds only
(~$3.1T as of 2026-09). The financial-media "$6-7 trillion cash on the
sidelines" narrative typically refers to TOTAL (retail + institutional) MMF
assets. The weekly retail/institutional split series (WRMFSL/WIMFSL) was
discontinued by the Fed in Feb 2021 when H.6 moved to monthly-only, and per
PRIOR_FINDINGS.md's queue note, ICI's own total-AUM figure is not freely
scrapable with sufficient history (same WAF/thin-history dead end as the
already-closed ici_fund_flows candidate). RMFSL is used as the best free,
long-history, no-key proxy available, consistent with the queue's explicit
instruction to use it as the primary/sufficient source. This is a genuine
scope limitation, pre-registered here rather than swept under the rug.

Output: outputs/markets/cache/money_market_fund_cash.csv
Columns: date, rmfsl (billions $, SA)

Usage:
  venv/bin/python3 python/fetchMoneyMarketFundCash.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=RMFSL"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/money_market_fund_cash.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/rmfsl_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/rmfsl_raw.csv")
    df.columns = ["date", "rmfsl"]
    df["rmfsl"] = pd.to_numeric(df["rmfsl"], errors="coerce")
    df = df.dropna(subset=["rmfsl"]).reset_index(drop=True)
    # RMFSL has a long run of literal 0.0 in the 1970s before the series
    # actually starts reporting non-zero values - drop those, they are not
    # real $0 money-market-fund assets, just FRED's pre-inception padding.
    df = df[df["rmfsl"] > 0].reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min()} - {df.date.max()}")


if __name__ == "__main__":
    main()
