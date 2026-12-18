#!/usr/bin/env python3
"""
fetchCotAssetManager.py
========================
Downloads CFTC "Traders in Financial Futures" (TFF), Futures-Only report,
Asset Manager/Institutional long/short positions for CME S&P 500 Consolidated
futures, directly from CFTC.gov's free "Historical Compressed" yearly text
archives (no API key).

WHY A NEW FETCH SCRIPT (vs re-reading cot_sp500.csv): the OFR Hedge Fund
Monitor mirror used by fetchCotSp500.py / cot_positioning_study.py only
re-publishes the Leveraged Funds columns of the TFF report for S&P 500 -
confirmed by direct probe of its dataset (TFF-LF_SP_LONG_POSITION / NET /
SHORT are the ONLY S&P-500 columns the OFR mirror exposes; no
TFF-AM_SP_* columns exist there at all). The task's original premise ("just
extract the Asset Manager columns from the already-cached CSV") was
therefore factually wrong for this data source - this script goes straight
to CFTC's own historical compressed TFF Futures-Only yearly archives, which
DO carry the full Dealer/Asset-Manager/Leveraged-Funds/Other-Reportables
breakdown (same report, same weekly cadence, same contract:
"S&P 500 Consolidated - CHICAGO MERCANTILE EXCHANGE", CFTC_Contract_Market_Code
"13874+"). Source confirmed via the CFTC Historical Compressed index page
and a direct 2013-archive content check.

Source (per-year zips, Futures-Only TFF report, 2013-2026):
  https://www.cftc.gov/files/dea/history/fut_fin_txt_<YYYY>.zip
  (each zip contains a single FinFutYY.txt, comma-delimited with header)

Report timing / lookahead: Report_Date_as_YYYY-MM-DD is always a Tuesday
as-of date; CFTC publicly releases it the following Friday ~3:30pm ET. We
store BOTH as_of_date (Tuesday) and release_date (as_of_date + 3 calendar
days, Friday) so downstream studies can lag correctly, matching the exact
convention already used by fetchCotSp500.py / cot_positioning_study.py.

Output : outputs/markets/cache/cot_sp500_asset_manager.csv
Columns: as_of_date, release_date, am_long, am_net, am_short, net_ratio
  am_net = am_long - am_short (TFF report has no separate net column -
  unlike the OFR LF mirror - so we derive it the same way).
  net_ratio = am_net / (am_long + am_short), bounded -1..1.

Usage:
  venv/bin/python3 python/fetchCotAssetManager.py            # incremental
  venv/bin/python3 python/fetchCotAssetManager.py --full      # force refetch all years
"""

import os
import sys
import io
import zipfile
import datetime
import requests
import pandas as pd

BASE_DIR = os.path.expanduser("~/discordBot")
OUT_PATH = os.path.join(BASE_DIR, "outputs", "markets", "cache", "cot_sp500_asset_manager.csv")
URL_TMPL = "https://www.cftc.gov/files/dea/history/fut_fin_txt_{year}.zip"
MARKET_NAME = "S&P 500 Consolidated - CHICAGO MERCANTILE EXCHANGE"
TIMEOUT = 60
FIRST_YEAR = 2013  # matches cot_positioning_study.py's sample start (2013-03)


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
    sub = sub[["Report_Date_as_YYYY-MM-DD", "Asset_Mgr_Positions_Long_All", "Asset_Mgr_Positions_Short_All"]]
    sub.columns = ["as_of_date", "am_long", "am_short"]
    return sub


def fetch_remote(years) -> pd.DataFrame:
    parts = []
    for y in years:
        print(f"[fetchCotAssetManager] downloading {y} ...")
        parts.append(fetch_year(y))
    df = pd.concat(parts, ignore_index=True)
    df["as_of_date"] = pd.to_datetime(df["as_of_date"])
    for c in ["am_long", "am_short"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["am_long", "am_short"]).sort_values("as_of_date").drop_duplicates("as_of_date").reset_index(drop=True)
    df["am_net"] = df["am_long"] - df["am_short"]
    df["release_date"] = df["as_of_date"] + pd.Timedelta(days=3)  # Tuesday as-of -> Friday release
    df["net_ratio"] = df["am_net"] / (df["am_long"] + df["am_short"])
    df["as_of_date"] = df["as_of_date"].dt.strftime("%Y-%m-%d")
    df["release_date"] = df["release_date"].dt.strftime("%Y-%m-%d")
    return df[["as_of_date", "release_date", "am_long", "am_net", "am_short", "net_ratio"]]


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
        print(f"[fetchCotAssetManager] cache fresh (last as_of_date: {cached['as_of_date'].max()}) -- nothing to do")
        return

    current_year = datetime.date.today().year
    years = list(range(FIRST_YEAR, current_year + 1))
    remote = fetch_remote(years)
    print(f"  remote rows: {len(remote)} ({remote['as_of_date'].min()} to {remote['as_of_date'].max()})")
    remote.to_csv(OUT_PATH, index=False)
    print(f"[fetchCotAssetManager] wrote {OUT_PATH} ({len(remote)} rows)")


if __name__ == "__main__":
    main()
