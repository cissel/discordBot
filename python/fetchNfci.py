#!/usr/bin/env python3
"""
fetchNfci.py
=====================
Backfills the Chicago Fed National Financial Conditions Index (NFCI) plus its
3 subindices (Leverage, Credit, Risk) for the chicago_fed_nfci_financial_conditions
candidate. Free, no key, FRED CSV, weekly series (week ending Friday).

Output: outputs/markets/cache/nfci.csv
Columns: week_end_date, nfci, nfci_leverage, nfci_credit, nfci_risk, release_date

NFCI publication schedule: the index for the week ending Friday is released
the following Thursday (per Chicago Fed's own release calendar) - i.e. a
6-day lag. We add a conservative 6-calendar-day lag to get release_date, the
no-lookahead signal date used by the study (same style as fetchMarginDebt.py's
publication-lag handling).

Usage:
  venv/bin/python3 python/fetchNfci.py
"""
import os
import requests
import pandas as pd

SERIES = {
    "nfci": "NFCI",
    "nfci_leverage": "NFCILEVERAGE",
    "nfci_credit": "NFCICREDIT",
    "nfci_risk": "NFCIRISK",
}
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/nfci.csv")


def fetch_series(series_id):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    from io import StringIO
    df = pd.read_csv(StringIO(r.text))
    df.columns = ["date", series_id.lower()]
    df["date"] = pd.to_datetime(df["date"])
    df[series_id.lower()] = pd.to_numeric(df[series_id.lower()], errors="coerce")
    df = df.dropna(subset=[series_id.lower()]).reset_index(drop=True)
    return df


def main():
    merged = None
    for col, sid in SERIES.items():
        df = fetch_series(sid)
        df = df.rename(columns={sid.lower(): col})
        merged = df if merged is None else merged.merge(df, on="date", how="outer")
    merged = merged.sort_values("date").reset_index(drop=True)
    merged = merged.rename(columns={"date": "week_end_date"})
    # publication lag: week-ending-Friday data released the following Thursday (6 calendar days)
    merged["release_date"] = merged["week_end_date"] + pd.Timedelta(days=6)
    merged.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(merged)} rows, "
          f"{merged.week_end_date.min().date()} - {merged.week_end_date.max().date()}")
    print(merged.tail(5).to_string(index=False))


if __name__ == "__main__":
    main()
