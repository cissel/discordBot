#!/usr/bin/env python3
"""
fetchJoblessClaims.py
=====================
Backfills FRED ICSA (Initial Claims, seasonally adjusted, weekly ending
Saturday) for the initial_jobless_claims_regime candidate. Free, no key,
FRED CSV, weekly series since 1967-01-07.

Output: outputs/markets/cache/jobless_claims.csv
Columns: week_end_date, icsa, release_date

Publication schedule: the Unemployment Insurance Weekly Claims Report for
the week ending Saturday is released the following Thursday (per DOL's own
release calendar) - a 5-calendar-day lag. We add that lag to get
release_date, the no-lookahead signal date used by the study (same style as
fetchNfci.py's 6-day lag / fetchMarginDebt.py's publication-lag handling).

Usage:
  venv/bin/python3 python/fetchJoblessClaims.py
"""
import os
from io import StringIO
import requests
import pandas as pd

SERIES_ID = "ICSA"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/jobless_claims.csv")


def fetch_series(series_id):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    df = pd.read_csv(StringIO(r.text))
    df.columns = ["date", series_id.lower()]
    df["date"] = pd.to_datetime(df["date"])
    df[series_id.lower()] = pd.to_numeric(df[series_id.lower()], errors="coerce")
    df = df.dropna(subset=[series_id.lower()]).reset_index(drop=True)
    return df


def main():
    df = fetch_series(SERIES_ID)
    df = df.rename(columns={"date": "week_end_date", SERIES_ID.lower(): "icsa"})
    # publication lag: week-ending-Saturday data released the following Thursday (5 calendar days)
    df["release_date"] = df["week_end_date"] + pd.Timedelta(days=5)
    df = df.sort_values("week_end_date").reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, "
          f"{df.week_end_date.min().date()} - {df.week_end_date.max().date()}")
    print(df.tail(5).to_string(index=False))


if __name__ == "__main__":
    main()
