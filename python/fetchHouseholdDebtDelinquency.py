#!/usr/bin/env python3
"""
fetchHouseholdDebtDelinquency.py
=================================
Downloads the NY Fed Quarterly Report on Household Debt and Credit
(Consumer Credit Panel/Equifax data) for the household_debt_delinquency_
stress candidate. Unlike most of this repo's monthly/quarterly macro
fetchers, the NY Fed publishes a SINGLE xlsx per release that already
contains the FULL historical time series back to 2003:Q1 (verified via
direct probe 2026-12-12: the 2026:Q3 release file's "Page 12 Data" /
"Page 13 Data" sheets run 2003:Q1 -> 2026:Q3 in one file, no need to
stitch multiple quarterly files the way fetchSp500BuybackDollars.py had
to for its WAF-blocked source).

Confirmed NOT WAF-blocked: a plain requests.get() with a UA header
succeeds directly (200, ~950KB xlsx), unlike the SIFMA/ICI/S&P-DJI
sources that needed Wayback-Machine workarounds.

Extracts two series, both from the New York Fed Consumer Credit
Panel/Equifax data (REALIZED credit-performance data, not a survey):
  - agg_90plus_pct: "Percent of Balance 90+ Days Delinquent by Loan
    Type" (Page 12 Data), ALL column - the aggregate household debt
    STOCK delinquency-severity measure.
  - cc_flow30_pct: "New Delinquent* Balances by Loan Type" (Page 13
    Data, *30+ days delinquent), CC column - the credit-card-specific
    FLOW transition-into-delinquency rate, pre-registered as the most
    consumer-discretionary-spending-sensitive loan type and the more
    forward-looking (flow, not stock) of the two features.

Quarter label 'YY:QN' is mapped to that quarter's END date (e.g.
'03:Q1' -> 2003-03-31), since the reported percentage is a point-in-time
snapshot as of quarter-end. Publication lag is NOT applied here (that is
the study script's job, same division of labor as fetchMarginDebt.py /
fetchGdpNow.py) - this script just caches the raw quarter_end + value
pairs.

Output: outputs/markets/cache/household_debt_delinquency.csv
Columns: quarter_end, agg_90plus_pct, cc_flow30_pct

Usage:
  venv/bin/python3 python/fetchHouseholdDebtDelinquency.py
"""
import os
import requests
import openpyxl
import pandas as pd

OUT_PATH = os.path.expanduser("~/discordBot/outputs/markets/cache/household_debt_delinquency.csv")
TMP_PATH = "/tmp/hhdc_latest.xlsx"

# Try a short list of recent-quarter release filenames (lowercase pattern
# confirmed live on the NY Fed CMD databank page as of 2026-12-12); first
# one that downloads successfully (200, valid xlsx) is used - since the
# file already contains full history back to 2003:Q1, we only need ONE
# successful download, not an archive-stitch.
CANDIDATE_URLS = [
    "https://www.newyorkfed.org/medialibrary/interactives/householdcredit/data/xls/hhd_c_report_2026q3.xlsx",
    "https://www.newyorkfed.org/medialibrary/interactives/householdcredit/data/xls/hhd_c_report_2026q2.xlsx",
    "https://www.newyorkfed.org/medialibrary/interactives/householdcredit/data/xls/hhd_c_report_2026q1.xlsx",
]


def quarter_label_to_end_date(lbl):
    # lbl like '03:Q1' -> 2003-03-31
    yy, q = lbl.split(':')
    year = 2000 + int(yy)
    q = int(q.replace('Q', ''))
    month_end = {1: '03-31', 2: '06-30', 3: '09-30', 4: '12-31'}[q]
    return pd.Timestamp(f'{year}-{month_end}')


def sheet_to_df(ws, header_row_idx, value_cols):
    """Read rows of form (quarter_label, col1, col2, ...) starting after header_row_idx."""
    rows = []
    for row in ws.iter_rows(min_row=header_row_idx + 1, values_only=True):
        lbl = row[0]
        if lbl is None or not isinstance(lbl, str) or ':Q' not in lbl:
            continue
        rows.append((lbl,) + tuple(row[1:len(value_cols) + 1]))
    return rows


def main():
    content = None
    used_url = None
    for url in CANDIDATE_URLS:
        try:
            r = requests.get(url, timeout=30, headers={'User-Agent': 'Mozilla/5.0'})
            if r.status_code == 200 and len(r.content) > 100000:
                content = r.content
                used_url = url
                break
        except Exception as e:
            print(f'  {url} failed: {e}')
    if content is None:
        raise RuntimeError('Could not download any candidate HHDC release file - check for a newer quarter URL.')
    with open(TMP_PATH, 'wb') as f:
        f.write(content)
    print(f'Downloaded {used_url} ({len(content)} bytes)')

    wb = openpyxl.load_workbook(TMP_PATH, data_only=True)

    # Page 12 Data: columns (None, MORTGAGE, HELOC, AUTO, CC, STUDENT LOAN, OTHER, ALL)
    ws12 = wb['Page 12 Data']
    header_row = None
    for i, row in enumerate(ws12.iter_rows(min_row=1, max_row=6, values_only=True), start=1):
        if row[1] == 'MORTGAGE':
            header_row = i
            break
    assert header_row is not None, 'Could not find header row in Page 12 Data'
    rows12 = sheet_to_df(ws12, header_row, ['MORTGAGE', 'HELOC', 'AUTO', 'CC', 'STUDENT', 'OTHER', 'ALL'])
    df12 = pd.DataFrame(rows12, columns=['qlabel', 'mortgage', 'heloc', 'auto', 'cc', 'student', 'other', 'agg_90plus_pct'])
    df12['quarter_end'] = df12['qlabel'].apply(quarter_label_to_end_date)
    df12 = df12[['quarter_end', 'agg_90plus_pct']].copy()

    # Page 13 Data: columns (None, AUTO, CC, MORTGAGE, HELOC, STUDENT LOAN, OTHER, Total)
    ws13 = wb['Page 13 Data']
    header_row = None
    for i, row in enumerate(ws13.iter_rows(min_row=1, max_row=6, values_only=True), start=1):
        if row[1] == 'AUTO':
            header_row = i
            break
    assert header_row is not None, 'Could not find header row in Page 13 Data'
    rows13 = sheet_to_df(ws13, header_row, ['AUTO', 'CC', 'MORTGAGE', 'HELOC', 'STUDENT', 'OTHER', 'Total'])
    df13 = pd.DataFrame(rows13, columns=['qlabel', 'auto', 'cc_flow30_pct', 'mortgage', 'heloc', 'student', 'other', 'total'])
    df13['quarter_end'] = df13['qlabel'].apply(quarter_label_to_end_date)
    df13 = df13[['quarter_end', 'cc_flow30_pct']].copy()

    merged = pd.merge(df12, df13, on='quarter_end', how='outer').sort_values('quarter_end').reset_index(drop=True)
    for c in ['agg_90plus_pct', 'cc_flow30_pct']:
        merged[c] = pd.to_numeric(merged[c], errors='coerce')
    merged = merged.dropna(subset=['agg_90plus_pct', 'cc_flow30_pct'], how='all').reset_index(drop=True)

    merged.to_csv(OUT_PATH, index=False)
    print(f'Wrote {OUT_PATH}: {len(merged)} quarters, {merged.quarter_end.min().date()} -> {merged.quarter_end.max().date()}')
    print(merged.tail(8).to_string(index=False))


if __name__ == '__main__':
    main()
