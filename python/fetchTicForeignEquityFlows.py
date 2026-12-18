#!/usr/bin/env python3
"""
fetchTicForeignEquityFlows.py
=====================
Backfills Treasury International Capital (TIC) monthly net foreign purchases
of U.S. corporate equities, for the tic_foreign_equity_flows candidate.

Source: U.S. Treasury TIC monthly press-release historical time series
(npr_history.txt), free, no key, monthly since 1977. Columns (per the file's
own 3-row stacked header, verified 2026-11-21):
  col 8  = "Pvt ... Equity, net"     -> private foreign net purchases of US equities
  col 13 = "Official ... Equity, net" -> official-institution (central bank/SWF)
           net purchases of US equities
  total_equity_net = col8 + col13 (all-foreign net purchases of US corp equity,
  millions of dollars; positive = net foreign buying / net US sales to foreigners,
  negative = net foreign selling)

Publication lag: Treasury's own "Release Dates of TIC Data" page documents a
1.5-month (~45-day) lag between the as-of month and the release date (e.g.
Sept 2026 data released 2026-11-18, a 49-day lag). We use a conservative
50-calendar-day lag from month-end to the no-lookahead signal date (matches
or exceeds every observed lag in the 2023-2026 release calendar).

Output: outputs/markets/cache/tic_foreign_equity_flows.csv
Columns: month_end_date, pvt_equity_net, official_equity_net, total_equity_net, release_date

Usage:
  venv/bin/python3 python/fetchTicForeignEquityFlows.py
"""
import os
import requests
import pandas as pd

URL = "https://treasury.gov/resource-center/data-chart-center/tic/Documents/npr_history.txt"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/tic_foreign_equity_flows.csv")


def main():
    r = requests.get(URL, timeout=30)
    r.raise_for_status()
    lines = r.text.split("\n")

    rows = []
    for line in lines:
        parts = line.split("\t")
        if not parts or not parts[0]:
            continue
        date_str = parts[0].strip()
        # data rows look like "2026-Sep", "1978-May" etc.
        if len(date_str) < 6 or date_str[4] != "-":
            continue
        try:
            dt = pd.to_datetime(date_str, format="%Y-%b")
        except Exception:
            continue
        if len(parts) < 14:
            continue
        try:
            pvt_eq = float(parts[8])
            off_eq = float(parts[13])
        except (ValueError, IndexError):
            continue
        rows.append((dt, pvt_eq, off_eq))

    df = pd.DataFrame(rows, columns=["month_end_date", "pvt_equity_net", "official_equity_net"])
    df = df.drop_duplicates("month_end_date").sort_values("month_end_date").reset_index(drop=True)
    df["total_equity_net"] = df["pvt_equity_net"] + df["official_equity_net"]
    # month_end_date currently holds the 1st of the reference month (pandas %Y-%b
    # default); convert to the actual month-end for the publication-lag calc.
    df["month_end_date"] = df["month_end_date"] + pd.offsets.MonthEnd(0)
    df["release_date"] = df["month_end_date"] + pd.Timedelta(days=int(50))

    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, "
          f"{df.month_end_date.min().date()} -> {df.month_end_date.max().date()}")
    print(df.tail(6).to_string(index=False))


if __name__ == "__main__":
    main()
