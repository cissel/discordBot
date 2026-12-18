#!/usr/bin/env python3
"""
fetchGdpNow.py
=====================
Backfills the Atlanta Fed GDPNow real-time GDP growth nowcast (FRED GDPNOW,
free, no key) for the gdpnow_growth_nowcast candidate.

NOTE on what this series actually is: FRED's GDPNOW series stores ONE value
per quarter (observation_date = first day of the quarter), which is the
LAST nowcast value the Atlanta Fed produced for that quarter, i.e. the
estimate immediately before BEA's advance GDP release for that quarter
(roughly ~4 weeks after quarter-end). It is NOT a quarter-START forecast.
Treat the no-lookahead signal date as quarter_end + 30 calendar days (a
conservative proxy for the BEA advance-release timing), not the
observation_date itself - see study script docstring for the full
pre-registered no-lookahead handling.

Output: outputs/markets/cache/gdpnow.csv
Columns: date (quarter start, FRED's own observation_date), gdpnow

Usage:
  venv/bin/python3 python/fetchGdpNow.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDPNOW"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/gdpnow.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/gdpnow_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/gdpnow_raw.csv")
    df.columns = ["date", "gdpnow"]
    df["gdpnow"] = pd.to_numeric(df["gdpnow"], errors="coerce")
    df = df.dropna(subset=["gdpnow"]).reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min()} - {df.date.max()}")


if __name__ == "__main__":
    main()
