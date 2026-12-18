#!/usr/bin/env python3
"""
fetchTermPremium.py
====================
Downloads the NY Fed Adrian-Crump-Moench (ACM) Term Premium model output:
a model-based decomposition of fitted Treasury yields into an expected
risk-neutral short-rate-path component (ACMRNYxx) and a TERM PREMIUM
component (ACMTPxx) -- the compensation investors demand for duration risk.
Free, no API key, DAILY frequency since 1961-06-14 (the xls also ships a
monthly sheet, but the daily sheet is used here for statistical power).

Source: https://www.newyorkfed.org/medialibrary/media/research/data_indicators/ACMTermPremium.xls
        (direct xls download, 2 sheets: "ACM Monthly" and "ACM Daily" -- this
        script uses "ACM Daily". Columns ACMYxx = fitted yield, ACMTPxx =
        term premium, ACMRNYxx = risk-neutral yield, xx = maturity in years
        01-10. We only keep the 10y columns (ACMY10/ACMTP10/ACMRNY10), the
        maturity this candidate's thesis targets.)

Output: outputs/markets/cache/term_premium.csv
Columns: date, acm_y10 (fitted 10y yield), acm_tp10 (10y term premium),
         acm_rny10 (10y risk-neutral yield)

Usage:
  venv/bin/python3 python/fetchTermPremium.py
"""
import os
import requests
import pandas as pd

BASE_DIR = os.path.expanduser("~/discordBot")
OUT_PATH = os.path.join(BASE_DIR, "outputs", "markets", "cache", "term_premium.csv")
URL = "https://www.newyorkfed.org/medialibrary/media/research/data_indicators/ACMTermPremium.xls"
TIMEOUT = 60
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}


def main():
    resp = requests.get(URL, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    tmp_path = "/tmp/ACMTermPremium.xls"
    with open(tmp_path, "wb") as f:
        f.write(resp.content)

    df = pd.read_excel(tmp_path, sheet_name="ACM Daily")
    df = df.rename(columns={"DATE": "date_raw", "ACMY10": "acm_y10",
                             "ACMTP10": "acm_tp10", "ACMRNY10": "acm_rny10"})
    df["date"] = pd.to_datetime(df["date_raw"], format="%d-%b-%Y", errors="coerce")
    df = df.dropna(subset=["date", "acm_tp10"]).sort_values("date").reset_index(drop=True)
    df = df[["date", "acm_y10", "acm_tp10", "acm_rny10"]]

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} days, {df['date'].min().date()} -> {df['date'].max().date()}")
    print(f"last 5 rows:\n{df.tail()}")


if __name__ == "__main__":
    main()
