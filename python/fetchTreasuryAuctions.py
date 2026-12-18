#!/usr/bin/env python3
"""
fetchTreasuryAuctions.py
=========================
Downloads historical U.S. Treasury coupon-security auction results (3-Year,
10-Year, 30-Year notes/bonds, including reopenings) from the free
TreasuryDirect TA_WS REST API and caches them locally.

Source: https://www.treasurydirect.gov/TA_WS/securities/search
        (format=json, type=Note / type=Bond, startDate/endDate range)
        No API key required, full public history since 1998.

We pull ALL Note and Bond auctions in range, then keep only the security
terms that correspond to the 3y/10y/30y "long coupon" refunding cycle
(original issues AND reopenings of the same on-the-run tenor):
  3-Year                                  -> tenor = 3Y
  10-Year, 9-Year 10-Month, 9-Year 11-Month -> tenor = 10Y
  30-Year, 29-Year 10-Month, 29-Year 11-Month -> tenor = 30Y

Event date used = competitiveAuctionCloseDate (the day bids are submitted
and results are announced, ~1:00pm ET) - this is the actual "auction day"
that can move rates/equities intraday, NOT issueDate (settlement, days
later) or announcementDate (days before, no auction occurs that day).

Output: outputs/markets/cache/treasury_auctions.csv
Columns: auction_date, tenor, security_term, reopening, offering_amount,
         bid_to_cover, type

Usage:
  venv/bin/python3 python/fetchTreasuryAuctions.py          # incremental update
  venv/bin/python3 python/fetchTreasuryAuctions.py --full   # force full re-download
"""
import os
import sys
import datetime
import requests
import pandas as pd

BASE_DIR = os.path.expanduser("~/discordBot")
OUT_PATH = os.path.join(BASE_DIR, "outputs", "markets", "cache", "treasury_auctions.csv")
API = "https://www.treasurydirect.gov/TA_WS/securities/search"
TIMEOUT = 60

TENOR_MAP = {
    "3-Year": "3Y",
    "10-Year": "10Y", "9-Year 10-Month": "10Y", "9-Year 11-Month": "10Y",
    "30-Year": "30Y", "29-Year 10-Month": "30Y", "29-Year 11-Month": "30Y",
}


def fetch_type(sec_type, start, end):
    params = {"format": "json", "type": sec_type, "startDate": start, "endDate": end}
    resp = requests.get(API, params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def fetch_remote(start="2011-01-01", end=None):
    end = end or datetime.date.today().isoformat()
    rows = []
    for sec_type in ["Note", "Bond"]:
        data = fetch_type(sec_type, start, end)
        for r in data:
            term = r.get("securityTerm")
            if term not in TENOR_MAP:
                continue
            close_date = r.get("competitiveAuctionCloseDate")
            if not close_date:
                continue
            rows.append({
                "auction_date": close_date[:10],
                "tenor": TENOR_MAP[term],
                "security_term": term,
                "reopening": r.get("reopening"),
                "offering_amount": r.get("offeringAmount") or None,
                "bid_to_cover": r.get("bidToCoverRatio") or None,
                "type": sec_type,
            })
    df = pd.DataFrame(rows)
    df = df.dropna(subset=["auction_date"]).drop_duplicates(subset=["auction_date", "tenor"])
    df = df.sort_values(["auction_date", "tenor"]).reset_index(drop=True)
    return df


def load_cached():
    if os.path.exists(OUT_PATH):
        return pd.read_csv(OUT_PATH)
    return None


def main():
    force_full = "--full" in sys.argv
    cached = None if force_full else load_cached()
    if cached is not None and len(cached):
        last_date = cached["auction_date"].max()
        start = (pd.Timestamp(last_date) - pd.Timedelta(days=5)).strftime("%Y-%m-%d")
        new_df = fetch_remote(start=start)
        combined = pd.concat([cached, new_df], ignore_index=True)
        combined = combined.drop_duplicates(subset=["auction_date", "tenor"]).sort_values(
            ["auction_date", "tenor"]).reset_index(drop=True)
    else:
        combined = fetch_remote(start="2011-01-01")

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    combined.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(combined)} rows, "
          f"{combined['auction_date'].min()} to {combined['auction_date'].max()}")
    print(combined["tenor"].value_counts().to_string())


if __name__ == "__main__":
    main()
