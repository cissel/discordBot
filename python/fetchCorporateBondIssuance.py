#!/usr/bin/env python3
"""
fetchCorporateBondIssuance.py
==============================
Backfills the corporate_bond_issuance_supply candidate.

DATA SOURCE PIVOT (documented up front): the queue's original data_source
field pointed at SIFMA's "US Corporate Bonds Statistics" xlsx
(sifma.org/wp-content/uploads/2024/01/US-Corporate-Bonds-Statistics-SIFMA.xlsx).
That file downloads fine (not WAF-blocked) but turned out to be a ROLLING
SNAPSHOT with far too little history for this repo's discipline: only 13
months of monthly data (2025-11 to 2026-11), 9 quarters of quarterly data
(3Q24-3Q26), and 11 points of annual data (2015-2025) - none even close to
the n=60-62 quarterly floor every other quarterly macro study in this
program has used. Wayback Machine has only 3 snapshots of that exact URL,
all from within 2026, so stitching it the way sp500_aggregate_buyback_
dollars did for its WAF-blocked source is not viable either (too few
snapshots, each with the same thin rolling window).

Instead this uses FRED's own Z.1 Financial Accounts "Net issues" series for
corporate and foreign bonds (all sectors, all issuers combined) -
BOGZ1FA893063005Q - which is free, no-key, not WAF-blocked, and covers
1945-Q4 to the present (301+ quarterly observations), the same Z.1 release
whose F3.5.t "Corporate and foreign bonds" table underlies it (confirmed by
cross-checking the FRED CSV value against the Z.1 release table's own
"Net issues" line for Q2 2026: both show $1,351,916mm identically). This is
arguably a BETTER operationalization of the thesis than SIFMA's gross
issuance figure: it is NET of maturities/calls, i.e. actual net new supply
dealers and the market must absorb, which is precisely the "primary-market
supply-absorption pressure" mechanism the queue thesis describes - not a
different mechanism, a cleaner measurement of the same one.

Output: outputs/markets/cache/corporate_bond_net_issuance.csv
Columns: date (quarter-start), net_issues_mm ($ millions, NSA, all sectors)

Usage:
  venv/bin/python3 python/fetchCorporateBondIssuance.py
"""
import os
import requests
import pandas as pd

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BOGZ1FA893063005Q"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/corporate_bond_net_issuance.csv")


def main():
    r = requests.get(URL, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    tmp = "/tmp/bogz1fa893063005q_raw.csv"
    with open(tmp, "w") as f:
        f.write(r.text)
    df = pd.read_csv(tmp)
    df.columns = ["date", "net_issues_mm"]
    df["date"] = pd.to_datetime(df["date"])
    df["net_issues_mm"] = pd.to_numeric(df["net_issues_mm"], errors="coerce")
    df = df.dropna(subset=["net_issues_mm"]).sort_values("date").reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min().date()} - {df.date.max().date()}")
    print(df.tail(10).to_string(index=False))


if __name__ == "__main__":
    main()
