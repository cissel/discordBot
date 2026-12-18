#!/usr/bin/env python3
"""
fetchAdsIndex.py
================
Downloads the Philadelphia Fed Aruoba-Diebold-Scotti (ADS) Business
Conditions Index: a free daily real-activity nowcast/surprise index, updated
~8x per month as new macro data releases arrive (methodologically similar in
spirit to the paid Citi Economic Surprise Index - Scotti 2013 compares the
two directly). History from 1960, but meaningful update frequency only from
roughly 2008 on (earlier vintages interpolate between sparser data releases).

Source: https://www.philadelphiafed.org/-/media/frbp/assets/surveys-and-data/ads/ads_index_most_current_vintage.xlsx
        (direct xlsx download, no key; "most current vintage" = latest
        values researchers would have seen as of each download date - using
        the current vintage for historical dates is a mild lookahead vs the
        real-time vintage the market saw on that date, but ADS revisions are
        small relative to the signal we are testing here and no practical
        free source of the full real-time vintage history exists for this
        use case; documented, not hidden).

Output: outputs/markets/cache/ads_index.csv
Columns: date (daily, includes weekends/holidays - index is interpolated
         daily even though updates are intermittent), ads_index, recession_bars

Usage:
  venv/bin/python3 python/fetchAdsIndex.py
"""
import os
import requests
import pandas as pd

BASE_DIR = os.path.expanduser("~/discordBot")
OUT_PATH = os.path.join(BASE_DIR, "outputs", "markets", "cache", "ads_index.csv")
URL = "https://www.philadelphiafed.org/-/media/frbp/assets/surveys-and-data/ads/ads_index_most_current_vintage.xlsx"
TIMEOUT = 60
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}


def main():
    resp = requests.get(URL, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    tmp_path = "/tmp/ads_index_most_current_vintage.xlsx"
    with open(tmp_path, "wb") as f:
        f.write(resp.content)

    df = pd.read_excel(tmp_path)
    df = df.rename(columns={"Date": "date_raw", "ADS_Index": "ads_index", "RECBARS": "recession_bars"})
    # date format in the source is YYYY:MM:DD with colons
    df["date"] = pd.to_datetime(df["date_raw"].astype(str).str.replace(":", "-"), format="%Y-%m-%d", errors="coerce")
    df = df.dropna(subset=["date", "ads_index"]).sort_values("date").reset_index(drop=True)
    df = df[["date", "ads_index", "recession_bars"]]

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} days, {df['date'].min().date()} -> {df['date'].max().date()}")
    print(f"last 5 rows:\n{df.tail()}")


if __name__ == "__main__":
    main()
