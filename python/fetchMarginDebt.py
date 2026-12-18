#!/usr/bin/env python3
"""
fetchMarginDebt.py
===================
Downloads FINRA's monthly Customer Margin Balance statistics (Rule 4521(d)
aggregate): total debit balances in customer securities margin accounts,
plus free credit balances in cash and margin accounts. Free, no API key,
monthly since Jan 1997.

Source: https://www.finra.org/rules-guidance/key-topics/margin-accounts/margin-statistics
        direct xlsx: https://www.finra.org/sites/default/files/2021-03/margin-statistics.xlsx
        (the URL path has a stale-looking 2021-03 date stamp but the file
        content itself is refreshed monthly - verified 2026-10-28 showing
        data through 2026-09).

Output: outputs/markets/cache/margin_debt.csv
Columns: date (month-end, YYYY-MM-01), debit_balances_mm, free_credit_cash_mm,
         free_credit_margin_mm  (all in $ millions, as published)

Usage:
  venv/bin/python3 python/fetchMarginDebt.py
"""
import os
import requests
import pandas as pd

BASE_DIR = os.path.expanduser("~/discordBot")
OUT_PATH = os.path.join(BASE_DIR, "outputs", "markets", "cache", "margin_debt.csv")
URL = "https://www.finra.org/sites/default/files/2021-03/margin-statistics.xlsx"
TIMEOUT = 60


def main():
    resp = requests.get(URL, timeout=TIMEOUT)
    resp.raise_for_status()
    tmp_path = "/tmp/margin-statistics.xlsx"
    with open(tmp_path, "wb") as f:
        f.write(resp.content)

    df = pd.read_excel(tmp_path)
    df = df.rename(columns={
        "Year-Month": "year_month",
        "Debit Balances in Customers' Securities Margin Accounts": "debit_balances_mm",
        "Free Credit Balances in Customers' Cash Accounts": "free_credit_cash_mm",
        "Free Credit Balances in Customers' Securities Margin Accounts": "free_credit_margin_mm",
    })
    df["date"] = pd.to_datetime(df["year_month"], format="%Y-%m")
    df = df[["date", "debit_balances_mm", "free_credit_cash_mm", "free_credit_margin_mm"]]
    df = df.dropna(subset=["debit_balances_mm"]).sort_values("date").reset_index(drop=True)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} months, {df['date'].min().date()} -> {df['date'].max().date()}")


if __name__ == "__main__":
    main()
