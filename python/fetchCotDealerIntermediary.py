#!/usr/bin/env python3
"""
fetchCotDealerIntermediary.py
==============================
Downloads CFTC "Traders in Financial Futures" (TFF), Futures-Only report,
Dealer/Intermediary long/short positions for CME S&P 500 Consolidated
futures, directly from CFTC.gov's free "Historical Compressed" yearly text
archives (no API key). Same source/pattern as fetchCotAssetManager.py -
just a different TFF trader subcategory (Dealer_Positions_Long_All /
Dealer_Positions_Short_All instead of Asset_Mgr_Positions_*). Columns
confirmed present via direct probe of the 2013 archive before writing this
script (Dealer_Positions_Long_All, Dealer_Positions_Short_All, plus
Spread/Change/Pct_of_OI/Traders variants, same shape as the Asset Manager
columns).

This is the THIRD and explicitly LAST planned cut at the CFTC TFF S&P 500
futures dataset for this research program (Leveraged Funds + Asset Manager
both closed already) - per EDGE_CANDIDATES_QUEUE.json note on
cot_dealer_intermediary_positioning.

Source (per-year zips, Futures-Only TFF report, 2013-2026):
  https://www.cftc.gov/files/dea/history/fut_fin_txt_<YYYY>.zip
  (each zip contains a single FinFutYY.txt, comma-delimited with header)

Report timing / lookahead: Report_Date_as_YYYY-MM-DD is always a Tuesday
as-of date; CFTC publicly releases it the following Friday ~3:30pm ET. We
store BOTH as_of_date (Tuesday) and release_date (as_of_date + 3 calendar
days, Friday) so downstream studies can lag correctly - same convention as
fetchCotSp500.py / fetchCotAssetManager.py.

Output : outputs/markets/cache/cot_sp500_dealer.csv
Columns: as_of_date, release_date, dealer_long, dealer_net, dealer_short, net_ratio
  dealer_net = dealer_long - dealer_short (TFF report has no separate net
  column, same derivation as the Asset Manager fetch).
  net_ratio = dealer_net / (dealer_long + dealer_short), bounded -1..1.

Usage:
  venv/bin/python3 python/fetchCotDealerIntermediary.py            # incremental
  venv/bin/python3 python/fetchCotDealerIntermediary.py --full      # force refetch all years
"""

import os
import sys
import io
import zipfile
import datetime
import requests
import pandas as pd

BASE_DIR = os.path.expanduser("~/discordBot")
OUT_PATH = os.path.join(BASE_DIR, "outputs", "markets", "cache", "cot_sp500_dealer.csv")
URL_TMPL = "https://www.cftc.gov/files/dea/history/fut_fin_txt_{year}.zip"
MARKET_NAME = "S&P 500 Consolidated - CHICAGO MERCANTILE EXCHANGE"
TIMEOUT = 60
FIRST_YEAR = 2013  # matches cot_positioning_study.py / cot_asset_manager_positioning_study.py sample start


def fetch_year(year: int) -> pd.DataFrame:
    url = URL_TMPL.format(year=year)
    resp = requests.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    zf = zipfile.ZipFile(io.BytesIO(resp.content))
    name = zf.namelist()[0]
    with zf.open(name) as f:
        df = pd.read_csv(f, skipinitialspace=True)
    df.columns = [c.strip() for c in df.columns]
    df["Market_and_Exchange_Names"] = df["Market_and_Exchange_Names"].str.strip()
    sub = df[df["Market_and_Exchange_Names"] == MARKET_NAME].copy()
    if sub.empty:
        raise RuntimeError(f"No '{MARKET_NAME}' rows found in {year} archive")
    sub = sub[["Report_Date_as_YYYY-MM-DD", "Dealer_Positions_Long_All", "Dealer_Positions_Short_All"]]
    sub.columns = ["as_of_date", "dealer_long", "dealer_short"]
    return sub


def fetch_remote(years) -> pd.DataFrame:
    parts = []
    for y in years:
        print(f"[fetchCotDealerIntermediary] downloading {y} ...")
        parts.append(fetch_year(y))
    df = pd.concat(parts, ignore_index=True)
    df["as_of_date"] = pd.to_datetime(df["as_of_date"])
    for c in ["dealer_long", "dealer_short"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["dealer_long", "dealer_short"]).sort_values("as_of_date").drop_duplicates("as_of_date").reset_index(drop=True)
    df["dealer_net"] = df["dealer_long"] - df["dealer_short"]
    df["release_date"] = df["as_of_date"] + pd.Timedelta(days=3)  # Tuesday as-of -> Friday release
    df["net_ratio"] = df["dealer_net"] / (df["dealer_long"] + df["dealer_short"])
    df["as_of_date"] = df["as_of_date"].dt.strftime("%Y-%m-%d")
    df["release_date"] = df["release_date"].dt.strftime("%Y-%m-%d")
    return df[["as_of_date", "release_date", "dealer_long", "dealer_net", "dealer_short", "net_ratio"]]


def load_cached():
    if not os.path.exists(OUT_PATH):
        return None
    return pd.read_csv(OUT_PATH)


def is_stale(cached) -> bool:
    if cached is None or cached.empty:
        return True
    last = pd.to_datetime(cached["as_of_date"].max()).date()
    today = datetime.date.today()
    return (today - last).days > 9  # weekly series


def main():
    force_full = "--full" in sys.argv
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    cached = load_cached()

    if not force_full and cached is not None and not is_stale(cached):
        print(f"[fetchCotDealerIntermediary] cache fresh (last as_of_date: {cached['as_of_date'].max()}) -- nothing to do")
        return

    current_year = datetime.date.today().year
    years = list(range(FIRST_YEAR, current_year + 1))
    remote = fetch_remote(years)
    print(f"  remote rows: {len(remote)} ({remote['as_of_date'].min()} to {remote['as_of_date'].max()})")
    remote.to_csv(OUT_PATH, index=False)
    print(f"[fetchCotDealerIntermediary] wrote {OUT_PATH} ({len(remote)} rows)")


if __name__ == "__main__":
    main()
