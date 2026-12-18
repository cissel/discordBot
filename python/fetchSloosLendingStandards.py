#!/usr/bin/env python3
"""
fetchSloosLendingStandards.py
=====================
Backfills the Fed Senior Loan Officer Opinion Survey (SLOOS) net
percentage of domestic banks tightening standards for C&I loans to
large/middle-market firms (FRED DRTSCILM, free, no key) for the
senior_loan_officer_lending_standards candidate.

NOTE on timing: FRED's observation_date for this series is the quarter
in which the survey was CONDUCTED (close to quarter start), asking banks
about changes in lending standards over the PRECEDING three months. The
Fed publishes results with a 3-4 week lag after the survey is conducted
(e.g. the Jan survey, covering Q4 conditions, is released in early Feb).
This script just caches the raw observation_date + value; the no-lookahead
signal date (observation_date + 30 calendar days) is computed in the
study script, same proxy-publication-lag pattern as fetchMarginDebt.py /
fetchGdpNow.py.

Output: outputs/markets/cache/sloos_lending_standards.csv
Columns: date (FRED observation_date), drtscilm (net % tightening, +ve
tightening / -ve easing)

Usage:
  venv/bin/python3 python/fetchSloosLendingStandards.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DRTSCILM"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/sloos_lending_standards.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/sloos_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/sloos_raw.csv")
    df.columns = ["date", "drtscilm"]
    df["drtscilm"] = pd.to_numeric(df["drtscilm"], errors="coerce")
    df = df.dropna(subset=["drtscilm"]).reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min()} - {df.date.max()}")


if __name__ == "__main__":
    main()
