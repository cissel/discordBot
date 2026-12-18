#!/usr/bin/env python3
"""
fetchConsumerSentiment.py
=====================
Backfills the University of Michigan Consumer Sentiment Index (FRED UMCSENT,
free, no key) for the consumer_sentiment_extremes candidate.

Output: outputs/markets/cache/consumer_sentiment.csv
Columns: date, umcsent

Usage:
  venv/bin/python3 python/fetchConsumerSentiment.py
"""
import os
import requests
import pandas as pd

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=UMCSENT"
OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/consumer_sentiment.csv")


def main():
    r = requests.get(FRED_URL, timeout=30)
    r.raise_for_status()
    with open("/tmp/umcsent_raw.csv", "w") as f:
        f.write(r.text)
    df = pd.read_csv("/tmp/umcsent_raw.csv")
    df.columns = ["date", "umcsent"]
    df["umcsent"] = pd.to_numeric(df["umcsent"], errors="coerce")
    df = df.dropna(subset=["umcsent"]).reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH}: {len(df)} rows, {df.date.min()} - {df.date.max()}")


if __name__ == "__main__":
    main()
