#!/usr/bin/env python3
"""
fetchBitcoinWeekendLeadlag.py
=====================
Backfills Coinbase Bitcoin USD price (FRED CBBTCUSD, free, no key) for the
bitcoin_weekend_risk_leadlag candidate. CBBTCUSD is one of the few FRED
series that updates on weekends/holidays (crypto trades 24/7), which is the
whole point of this candidate -- it lets us see a true Friday-close-to-
Monday-open information channel that US-exchange-hours-only ETF proxies
(already tested in the closed global_overnight_leadlag study) structurally
cannot.

Output: outputs/markets/cache/bitcoin_btcusd_daily.csv
Columns: date, btc

Usage:
  venv/bin/python3 python/fetchBitcoinWeekendLeadlag.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CBBTCUSD"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/bitcoin_btcusd_daily.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/btc_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/btc_raw.csv")
    df.columns = ["date", "btc"]
    df["date"] = pd.to_datetime(df["date"])
    df["btc"] = pd.to_numeric(df["btc"], errors="coerce")
    df = df.dropna(subset=["btc"]).sort_values("date").reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    # Diagnostic: how many of the last 2 years' calendar days are covered,
    # and what fraction are weekends (Sat=5/Sun=6) -- confirms the weekend-
    # coverage premise this whole candidate depends on.
    recent = df[df["date"] >= df["date"].max() - pd.Timedelta(days=730)]
    wk = recent["date"].dt.weekday
    weekend_frac = (wk.isin([5, 6])).mean()
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min().date()} - {df.date.max().date()}")
    print(f"Last 2y: {len(recent)} rows, weekend-day fraction of rows = {weekend_frac:.3f} "
          f"(expect ~0.286 if every calendar day incl. weekends is covered)")


if __name__ == "__main__":
    main()
