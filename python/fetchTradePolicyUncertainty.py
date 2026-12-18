#!/usr/bin/env python3
"""
fetchTradePolicyUncertainty.py
===============================
Backfills the Caldara-Iacoviello-Molligo-Prestipino-Raffo daily US Trade
Policy Uncertainty (TPU) Index for the trade_policy_uncertainty_index
candidate (distinct from the already-closed general EPU index tested in
economic_policy_uncertainty_study.py / fetchEpuIndex.py).

Source: https://www.matteoiacoviello.com/tpu.htm (free, no key, CC BY 4.0),
daily sheet TPU_DAILY in the aggregate xlsx, starting 2015-01-01.

Output: outputs/markets/cache/tpu_index.csv
Columns: date, tpu (TPUD_index, raw daily newspaper-share index, 100 = 1%
article share), tpu_ma7, tpu_ma30 (author-provided smoothed columns)

Usage:
  venv/bin/python3 python/fetchTradePolicyUncertainty.py
"""
import os
import requests
import pandas as pd

XLSX_URL = "https://www.matteoiacoviello.com/tpu_files/tpu_web_latest.xlsx"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/tpu_index.csv")
TMP_PATH = "/tmp/tpu_raw.xlsx"


def main():
    r = requests.get(XLSX_URL, timeout=60)
    r.raise_for_status()
    with open(TMP_PATH, "wb") as f:
        f.write(r.content)

    df = pd.read_excel(TMP_PATH, sheet_name="TPU_DAILY")
    df = df.rename(columns={
        "DATE": "date",
        "TPUD_index": "tpu",
        "TPUD_index_MA7": "tpu_ma7",
        "TPUD_index_MA30": "tpu_ma30",
    })[["date", "tpu", "tpu_ma7", "tpu_ma30"]]
    df["date"] = pd.to_datetime(df["date"])
    for c in ["tpu", "tpu_ma7", "tpu_ma30"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["tpu"]).sort_values("date").drop_duplicates("date").reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min().date()} - {df.date.max().date()}")


if __name__ == "__main__":
    main()
