#!/usr/bin/env python3
"""
fetchPhillyFedManufacturing.py
===============================
Backfills FRED GACDISA066MSFRBPHI (Current General Activity; Diffusion
Index for Federal Reserve District 3: Philadelphia) for the
philly_fed_regional_manufacturing_survey candidate.

The Philadelphia Fed Manufacturing Business Outlook Survey (MBOS) "Current
General Activity" diffusion index is one of the most closely-watched
regional "first read" manufacturing indicators, released before the
national ISM PMI each month (ISM's own series was pulled from free FRED
access in 2016, closing that candidate as infeasible). Survey conducted
over an 8-day period closing the Monday before publication; published
8:30am ET on the THIRD THURSDAY of the SAME reference month (confirmed via
web search of the Philadelphia Fed's own MBOS FAQ page and ALFRED release
history, 2026-12-19) - i.e. the FRED observation dated e.g. 2026-11-01
(covering November conditions) was not actually public until ~2026-11-19.

Output: outputs/markets/cache/philly_fed_manufacturing.csv
Columns: date (month start, FRED convention), philly_fed_activity

Usage:
  venv/bin/python3 python/fetchPhillyFedManufacturing.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=GACDFSA066MSFRBPHI"
# NOTE: the queue item cited GACDISA066MSFRBPHI, which 403s - FRED returns
# "Access Denied" for that id (not a real series). The correct id for
# "Current General Activity; Diffusion Index for Federal Reserve District 3:
# Philadelphia, Seasonally Adjusted" is GACDFSA066MSFRBPHI (confirmed live
# 2026-12-19 via direct fredgraph.csv probe, data from 1968-05).
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/philly_fed_manufacturing.csv")
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}


def main():
    r = requests.get(FRED_URL, headers=HEADERS, timeout=30)
    r.raise_for_status()
    with open("/tmp/philly_fed_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/philly_fed_raw.csv")
    df.columns = ["date", "philly_fed_activity"]
    df["philly_fed_activity"] = pd.to_numeric(df["philly_fed_activity"], errors="coerce")
    df = df.dropna(subset=["philly_fed_activity"]).reset_index(drop=True)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min()} - {df.date.max()}")
    print(df.tail())


if __name__ == "__main__":
    main()
