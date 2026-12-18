#!/usr/bin/env python3
"""
fetchM2MoneySupply.py
======================
Backfills FRED M2SL (M2 Money Stock, seasonally adjusted, billions $,
monthly) for the m2_money_supply_growth_regime candidate.

M2SL = currency + checking deposits + savings deposits + retail money
market funds + small time deposits - the classic broad monetarist
aggregate (distinct from net_liquidity's Fed-balance-sheet plumbing
quantity and from money_market_fund_cash_sidelines' MMF-only RMFSL,
both already closed in this program).

Output: outputs/markets/cache/m2_money_supply.csv
Columns: date, m2sl (billions $, SA)

Usage:
  venv/bin/python3 python/fetchM2MoneySupply.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=M2SL"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/m2_money_supply.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/m2sl_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/m2sl_raw.csv")
    df.columns = ["date", "m2sl"]
    df["m2sl"] = pd.to_numeric(df["m2sl"], errors="coerce")
    df = df.dropna(subset=["m2sl"]).reset_index(drop=True)
    df = df[df["m2sl"] > 0].reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min()} - {df.date.max()}")


if __name__ == "__main__":
    main()
