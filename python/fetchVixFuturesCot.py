#!/usr/bin/env python3
"""
fetchVixFuturesCot.py
======================
Downloads CFTC "Legacy" Commitments of Traders data for VIX futures (CBOE
Futures Exchange, CFTC contract market code 1170E1) -- BOTH the Futures-Only
and the Futures-and-Options-Combined variants -- via the free CFTC Socrata
"Public Reporting Environment" API (no API key, full history, clean JSON).

Source (confirmed live 2026-10-31, no auth required):
  Futures Only : https://publicreporting.cftc.gov/resource/6dca-aqww.json
  Combined     : https://publicreporting.cftc.gov/resource/jun7-fc8e.json
  filtered with $where=cftc_contract_market_code='1170E1'
History: 2004-07-27 to present (1119 weekly reports as of 2026-10-31) --
longer than the ~2008-2009 the queue entry guessed, because VIX futures
listed on CFE in 2004 and CFTC has carried this contract in its Legacy
report since inception.

The Legacy report classifies traders as Non-Commercial (the literature's
"large speculator" category -- Macro Risk Advisors / Simon 2017 VIX futures
positioning studies use this exact category), Commercial, and Nonreportable.
We keep noncomm long/short/spreading, comm long/short, open interest, and
derive:
  noncomm_net       = noncomm_long - noncomm_short
  noncomm_net_ratio = noncomm_net / open_interest  (bounded roughly -1..1,
                      removes the raw-contract-count scaling as open interest
                      has grown ~70x since 2004)

Report timing / lookahead: report_date_as_yyyy_mm_dd is always a Tuesday
as-of date; CFTC publicly releases the Legacy report the following Friday
~3:30pm ET (same convention as cot_sp500.csv / fetchCotSp500.py). We store
BOTH as_of_date (Tuesday) and release_date (as_of_date + 3 calendar days)
so downstream studies lag correctly and avoid lookahead.

Output: outputs/markets/cache/vix_futures_cot.csv
Columns: as_of_date, release_date, report_type (futures_only|combined),
         open_interest, noncomm_long, noncomm_short, noncomm_spread,
         comm_long, comm_short, noncomm_net, noncomm_net_ratio

Usage:
  venv/bin/python3 python/fetchVixFuturesCot.py          # incremental update
  venv/bin/python3 python/fetchVixFuturesCot.py --full   # force full re-download
"""
import os
import sys
import datetime
import requests
import pandas as pd

BASE_DIR = os.path.expanduser("~/discordBot")
OUT_PATH = os.path.join(BASE_DIR, "outputs", "markets", "cache", "vix_futures_cot.csv")
CONTRACT_CODE = "1170E1"
ENDPOINTS = {
    "futures_only": "https://publicreporting.cftc.gov/resource/6dca-aqww.json",
    "combined": "https://publicreporting.cftc.gov/resource/jun7-fc8e.json",
}
TIMEOUT = 60
PAGE_LIMIT = 5000  # Legacy history for this one contract is ~1100 rows/endpoint, one page is enough


def fetch_one(report_type, url):
    params = {
        "$where": f"cftc_contract_market_code='{CONTRACT_CODE}'",
        "$order": "report_date_as_yyyy_mm_dd",
        "$limit": PAGE_LIMIT,
    }
    resp = requests.get(url, params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    if not data:
        raise RuntimeError(f"CFTC Socrata API returned 0 rows for {report_type} ({url})")
    df = pd.DataFrame(data)
    needed = ["report_date_as_yyyy_mm_dd", "open_interest_all", "noncomm_positions_long_all",
              "noncomm_positions_short_all", "noncomm_postions_spread_all",
              "comm_positions_long_all", "comm_positions_short_all"]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise RuntimeError(f"CFTC Socrata {report_type} response missing expected columns: {missing}")
    df = df[needed].rename(columns={
        "report_date_as_yyyy_mm_dd": "as_of_date",
        "open_interest_all": "open_interest",
        "noncomm_positions_long_all": "noncomm_long",
        "noncomm_positions_short_all": "noncomm_short",
        "noncomm_postions_spread_all": "noncomm_spread",
        "comm_positions_long_all": "comm_long",
        "comm_positions_short_all": "comm_short",
    })
    df["as_of_date"] = pd.to_datetime(df["as_of_date"]).dt.normalize()
    for c in ["open_interest", "noncomm_long", "noncomm_short", "noncomm_spread", "comm_long", "comm_short"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["open_interest", "noncomm_long", "noncomm_short"]).sort_values("as_of_date").reset_index(drop=True)
    df["report_type"] = report_type
    df["release_date"] = df["as_of_date"] + pd.Timedelta(days=3)  # Tuesday as-of -> Friday release
    df["noncomm_net"] = df["noncomm_long"] - df["noncomm_short"]
    df["noncomm_net_ratio"] = df["noncomm_net"] / df["open_interest"]
    return df


def fetch_remote():
    frames = [fetch_one(rt, url) for rt, url in ENDPOINTS.items()]
    out = pd.concat(frames, ignore_index=True)
    out["as_of_date"] = out["as_of_date"].dt.strftime("%Y-%m-%d")
    out["release_date"] = out["release_date"].dt.strftime("%Y-%m-%d")
    cols = ["as_of_date", "release_date", "report_type", "open_interest", "noncomm_long",
            "noncomm_short", "noncomm_spread", "comm_long", "comm_short", "noncomm_net", "noncomm_net_ratio"]
    return out[cols].sort_values(["report_type", "as_of_date"]).reset_index(drop=True)


def load_cached():
    if not os.path.exists(OUT_PATH):
        return None
    return pd.read_csv(OUT_PATH)


def is_stale(cached) -> bool:
    if cached is None or cached.empty:
        return True
    last = pd.to_datetime(cached["as_of_date"].max()).date()
    today = datetime.date.today()
    return (today - last).days > 9  # weekly series; refetch if more than ~1 report stale


def main():
    force_full = "--full" in sys.argv
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    cached = load_cached()

    if not force_full and cached is not None and not is_stale(cached):
        print(f"[fetchVixFuturesCot] cache fresh (last as_of_date: {cached['as_of_date'].max()}) -- nothing to do")
        return

    print("[fetchVixFuturesCot] downloading CFTC Socrata Legacy COT (futures-only + combined)...")
    remote = fetch_remote()
    for rt in ENDPOINTS:
        sub = remote[remote["report_type"] == rt]
        print(f"  {rt}: {len(sub)} rows ({sub['as_of_date'].min()} to {sub['as_of_date'].max()})")

    remote.to_csv(OUT_PATH, index=False)
    print(f"[fetchVixFuturesCot] wrote {OUT_PATH} ({len(remote)} rows)")


if __name__ == "__main__":
    main()
