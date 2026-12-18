#!/usr/bin/env python3
"""
fetchSp500BuybackDollars.py
============================
Builds a quarterly time series of ACTUAL executed S&P 500 aggregate buyback
dollar volume (S&P Dow Jones Indices' own official quarterly report), as
distinct from the already-closed buyback_blackout_seasonality candidate
(which used a fixed calendar proxy, never the real $ flow).

WHY THIS IS NOT A NORMAL "LIVE" FETCH SCRIPT:
The canonical source file
  https://www.spglobal.com/spdji/en/documents/additional-material/sp-500-buyback.xlsx
is now behind an Akamai-style WAF that blocks curl, requests, a headless
browser tab, AND Exa/Firecrawl's extractors (confirmed 2026-11-19 - all
return 403 or CRAWL_UNEXPECTED_CONTENT_TYPE). Each live snapshot of that
xlsx only contains a ROLLING ~12-13 quarter trailing window (not full
history), so a single current pull would be both unreachable and too short
even if it worked.

Worse: S&P DJI stopped publishing this report entirely after Q3 2025 (their
long-time analyst, Howard Silverblatt, retired in Jan 2026; multiple
independent sources - axis-intelligence.com, walnutinvest.com - confirm no
Q4 2025/Q1 2026/Q2 2026 index-wide release exists as of Oct 2026). So there
is no live series to keep pulling even if the WAF were bypassed - this is a
closed historical dataset ending 2025-09-30, not an ongoing feed.

CONSTRUCTION (one-time reconstruction, documented for reproducibility):
  1. 11 Wayback Machine snapshots of the xlsx (2021-03-22 through
     2025-04-01, found via the CDX API) were downloaded and each snapshot's
     TABLE sheet quarterly rows (PERIOD, MARKET VALUE, BUYBACKS, BUYBACK
     YIELD) were extracted and merged, deduplicating by period-end date.
     This reconstructs quarterly buybacks back to 2016-09-30 (each snapshot
     carries ~12-16 trailing quarters, and stacking 11 snapshots over time
     recovers a long run even though any SINGLE snapshot is short).
  2. The 4 most recent quarters (2024-12-31 through 2025-09-30, after the
     last reachable Wayback snapshot) were taken from S&P DJI's own PDF/HTML
     press releases (press.spglobal.com / spglobal.com corporate-news
     articles), which ARE reachable via the extractor even though the raw
     xlsx is not - confirmed figures: Q4'24 $243.243bn, Q1'25 $293.451bn
     (record), Q2'25 $234.570bn, Q3'25 $249.004bn (last ever published).
     These 4 quarters have no official MARKET_VALUE/BUYBACK_YIELD published
     in the press release text, so market_value is approximated as
     SPX_price * 8.45 (the stable market_value/SPX_price ratio observed
     across 2016-2024, which drifted only ~8.3-8.65 the whole sample) -
     flagged via the `yield_is_approx` column, used only as a secondary cut.

Output: outputs/markets/cache/sp500_buyback_quarterly.csv
Columns: period_date (quarter-end), market_value (S&P 500 $bn, approx for
  last 4 rows), buybacks (S&P 500 aggregate $bn), buyback_yield (buybacks /
  market_value), yield_is_approx (bool), source (wayback_snapshot_xlsx /
  press_release)

This script does NOT re-fetch anything live - it just re-emits the
hardcoded reconstructed series below. It exists so the data construction
and provenance are documented in one place, per this repo's convention,
even though (unusually) there is no live endpoint left to query.

Usage:
  venv/bin/python3 python/fetchSp500BuybackDollars.py
"""
import os
import pandas as pd

BASE_DIR = os.path.expanduser("~/discordBot")
OUT_PATH = os.path.join(BASE_DIR, "outputs", "markets", "cache", "sp500_buyback_quarterly.csv")

# Reconstructed from 11 Wayback Machine snapshots of the S&P DJI xlsx
# (2021-03-22 to 2025-04-01), deduplicated by period-end date.
WAYBACK_ROWS = [
    # period_date, market_value ($bn), buybacks ($bn), buyback_yield
    ("2016-09-30", 18741.646864, 112.203074, 0.005988),
    ("2016-12-31", 19267.932935, 135.292077, 0.007021),
    ("2017-03-31", 20275.974367, 133.149680, 0.006568),
    ("2017-06-30", 20762.061800, 120.109018, 0.005785),
    ("2017-09-29", 21578.975910, 129.169583, 0.005986),
    ("2017-12-29", 22821.240334, 136.969156, 0.006002),
    ("2018-03-29", 22495.974608, 189.051476, 0.008403),
    ("2018-06-30", 23036.316980, 190.620603, 0.008276),
    ("2018-09-30", 24579.278075, 203.755781, 0.008291),
    ("2018-12-31", 21026.901634, 222.980423, 0.010603),
    ("2019-03-29", 23618.593780, 205.810783, 0.008714),
    ("2019-06-28", 24423.485775, 165.458221, 0.006775),
    ("2019-09-30", 24706.917605, 175.886006, 0.007119),
    ("2019-12-31", 26759.686787, 181.583300, 0.006786),
    ("2020-03-31", 21424.383161, 198.721597, 0.009277),
    ("2020-06-30", 25636.608237, 88.661318, 0.003458),
    ("2020-09-30", 27868.073915, 101.786344, 0.003653),
    ("2020-12-31", 31658.700537, 130.592294, 0.004126),
    ("2021-03-31", 33619.358320, 178.132776, 0.005298),
    ("2021-06-30", 36324.736928, 198.843130, 0.005474),
    ("2021-09-30", 36538.388136, 234.640322, 0.006423),
    ("2021-12-31", 40356.495209, 270.101757, 0.006692),
    ("2022-03-31", 38287.997362, 281.010766, 0.007340),
    ("2022-06-30", 31903.193429, 219.637384, 0.006885),
    ("2022-09-30", 30119.071888, 210.843319, 0.006999),
    ("2022-12-31", 32132.906226, 211.188978, 0.006573),
    ("2023-03-31", 34342.046148, 215.532088, 0.006277),
    ("2023-06-30", 37162.328903, 174.923953, 0.004708),
    ("2023-09-30", 35937.530100, 185.615216, 0.005165),
    ("2023-12-31", 40038.562177, 219.091400, 0.005472),
    ("2024-03-28", 44077.581774, 236.822999, 0.005374),
    ("2024-06-28", 45842.872324, 235.926176, 0.005146),
    ("2024-09-30", 48700.731404, 226.557128, 0.004652),
]

# Last 4 quarters: official $ figures from S&P DJI's own press releases
# (press.spglobal.com / spglobal.com corporate-news), the final ones ever
# published (series discontinued after Q3 2025). market_value approximated
# via the stable ~8.45x SPX-price multiplier observed 2016-2024 (ratio
# ranged 8.3-8.65 the whole sample, never wandered far) since these press
# releases don't print S&P 500 aggregate market value directly.
MV_RATIO_APPROX = 8.45
PRESS_RELEASE_ROWS = [
    # period_date, buybacks ($bn)
    ("2024-12-31", 243.243),
    ("2025-03-31", 293.451),
    ("2025-06-30", 234.570),
    ("2025-09-30", 249.004),
]


def main():
    spx = pd.read_csv(f"{BASE_DIR}/outputs/markets/cache/spy_gex_daily.csv", parse_dates=["date"])
    spx = spx[["date", "price"]].dropna().sort_values("date")

    rows = []
    for d, mv, bb, by in WAYBACK_ROWS:
        rows.append(dict(period_date=d, market_value=mv, buybacks=bb, buyback_yield=by,
                          yield_is_approx=False, source="wayback_snapshot_xlsx"))
    for d, bb in PRESS_RELEASE_ROWS:
        px_row = spx[spx["date"] <= pd.Timestamp(d)].iloc[-1]
        mv = px_row["price"] * MV_RATIO_APPROX
        rows.append(dict(period_date=d, market_value=mv, buybacks=bb, buyback_yield=bb / mv,
                          yield_is_approx=True, source="press_release"))

    df = pd.DataFrame(rows)
    df["period_date"] = pd.to_datetime(df["period_date"])
    df = df.sort_values("period_date").drop_duplicates("period_date").reset_index(drop=True)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} quarters, {df['period_date'].min().date()} -> "
          f"{df['period_date'].max().date()} ({df['yield_is_approx'].sum()} rows with approx market_value)")


if __name__ == "__main__":
    main()
