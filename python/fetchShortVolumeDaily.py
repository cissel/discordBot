#!/usr/bin/env python3
"""
fetchShortVolumeDaily.py
=========================
Downloads FINRA's daily consolidated (CNMS) off-exchange short sale volume
file and extracts the SPY row. Free, no auth, no registration.

Source : https://cdn.finra.org/equity/regsho/daily/CNMSshvol{YYYYMMDD}.txt
Format : pipe-delimited, one row per NMS symbol:
         Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market
Coverage: reliably available from ~2018-08-01 to present (older dates 403).
         Note: as of 2026-02-23 the three volume fields carry fractional
         shares (6 decimals) -- parse as float, not int.

Output : outputs/markets/cache/spy_short_volume_daily.csv
Columns: date, short_volume, short_exempt_volume, total_volume, short_pct

short_pct = short_volume / total_volume
  This is OFF-EXCHANGE volume only (TRF/ADF), not full consolidated tape --
  it's a proxy for dark-pool / wholesaler short-sale pressure in SPY, not a
  measure of total short interest. FINRA posts by 6pm ET same day, so a
  4:15pm cron run will usually need the PREVIOUS trading day's file.

Usage:
  venv/bin/python3 python/fetchShortVolumeDaily.py            # incremental update
  venv/bin/python3 python/fetchShortVolumeDaily.py --full     # backfill from 2018-08-01
  venv/bin/python3 python/fetchShortVolumeDaily.py --start 2020-01-01
"""

import os
import sys
import time
import argparse
import datetime
import requests
import pandas as pd
from pathlib import Path

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
ROOT       = Path(__file__).resolve().parent.parent
OUT_PATH   = ROOT / "outputs" / "markets" / "cache" / "spy_short_volume_daily.csv"
URL_TMPL   = "https://cdn.finra.org/equity/regsho/daily/CNMSshvol{date}.txt"
SYMBOL     = "SPY"
HEADERS    = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
TIMEOUT    = 20
SLEEP_S    = 0.35          # polite delay between requests
EARLIEST   = datetime.date(2018, 8, 1)   # verified: dates before this 403


def fetch_day(d: datetime.date) -> dict | None:
    """Download one day's CNMS file and extract the SPY row. Returns None on
    missing file (weekend/holiday/out-of-range) or if SPY isn't in the file."""
    url = URL_TMPL.format(date=d.strftime("%Y%m%d"))
    try:
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    except requests.RequestException as e:
        print(f"  [WARN] {d}: request failed ({e})", file=sys.stderr)
        return None

    if resp.status_code != 200:
        return None  # weekend / holiday / out of retained range

    for line in resp.text.splitlines():
        parts = line.strip().split("|")
        if len(parts) >= 5 and parts[1] == SYMBOL:
            try:
                short_vol   = float(parts[2])
                short_exempt = float(parts[3])
                total_vol   = float(parts[4])
            except ValueError:
                return None
            if total_vol <= 0:
                return None
            return {
                "date": d.strftime("%Y-%m-%d"),
                "short_volume": short_vol,
                "short_exempt_volume": short_exempt,
                "total_volume": total_vol,
                "short_pct": round(short_vol / total_vol, 6),
            }
    return None  # SPY not found in this day's file


def load_cached() -> pd.DataFrame:
    if OUT_PATH.exists():
        return pd.read_csv(OUT_PATH)
    return pd.DataFrame(columns=[
        "date", "short_volume", "short_exempt_volume", "total_volume", "short_pct"
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="backfill from 2018-08-01")
    ap.add_argument("--start", type=str, default=None, help="backfill from YYYY-MM-DD")
    args = ap.parse_args()

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    cached = load_cached()

    if args.full:
        start = EARLIEST
    elif args.start:
        start = datetime.datetime.strptime(args.start, "%Y-%m-%d").date()
    elif not cached.empty:
        start = pd.to_datetime(cached["date"].max()).date() + datetime.timedelta(days=1)
    else:
        start = EARLIEST

    yesterday = datetime.date.today() - datetime.timedelta(days=1)
    if start > yesterday:
        print(f"[fetchShortVolumeDaily] cache already current (would start {start}, "
              f"latest available {yesterday})")
        return

    print(f"[fetchShortVolumeDaily] fetching {start} -> {yesterday} ...")
    rows, n_checked, n_hit = [], 0, 0
    d = start
    while d <= yesterday:
        if d.weekday() < 5:  # skip weekends outright, saves a request
            n_checked += 1
            row = fetch_day(d)
            if row is not None:
                rows.append(row)
                n_hit += 1
            time.sleep(SLEEP_S)
        d += datetime.timedelta(days=1)

    print(f"  checked {n_checked} weekdays, got {n_hit} rows "
          f"({n_checked - n_hit} misses -- holidays or gaps)")

    if not rows:
        print("  no new rows fetched.")
        return

    new_df = pd.DataFrame(rows)
    frames = [df for df in (cached, new_df) if not df.empty]
    combined = (
        pd.concat(frames, ignore_index=True)
        .drop_duplicates(subset=["date"], keep="last")
        .sort_values("date")
        .reset_index(drop=True)
    )
    combined.to_csv(OUT_PATH, index=False)
    print(f"  saved {len(combined)} total rows -> {OUT_PATH}")
    print(f"  date range: {combined['date'].min()} to {combined['date'].max()}")
    print(f"  short_pct mean={combined['short_pct'].mean():.4f} "
          f"std={combined['short_pct'].std():.4f} "
          f"min={combined['short_pct'].min():.4f} max={combined['short_pct'].max():.4f}")


if __name__ == "__main__":
    main()
