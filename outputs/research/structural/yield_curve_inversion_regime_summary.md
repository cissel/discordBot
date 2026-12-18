# Treasury yield curve shape (10y-2y, 10y-3mo) vs SPX forward returns/vol

n=3834 trading days, 2011-05-02 to 2026-07-30. FRED T10Y2Y/T10Y3M merged onto the SPX calendar. Horizon-matched NW lags applied (62 for fwd63, 125 for fwd126, 20 for fwd21_rv). Pre-registered with a SKEPTICAL prior (literature itself finds this weak for near-term equity timing despite its recession-timing fame). See script docstring for H1-H4.

Result: 0 PASS, 3 PARTIAL, 20 FAIL out of 23 cells (23 had a computable NW t-stat, Bonferroni m=23).

Best cell by |NW t|: H2_3m10y_q1_lowest_fwd63excess (family H2_3m10y_level), n=781, NW t=+2.26, bonf_p=0.546, sign_agree=False, verdict=PARTIAL.

| hyp                              | family         |   n |         mean |       nw_t |      mean_H1 |      mean_H2 |       t_H1 |       t_H2 | sign_agree   |     raw_p |   bonf_p | verdict   |
|:---------------------------------|:---------------|----:|-------------:|-----------:|-------------:|-------------:|-----------:|-----------:|:-------------|----------:|---------:|:----------|
| H1_2y10y_q1_lowest_fwd63excess   | H1_2y10y_level | 791 |  0.00875478  |  0.839101  |   0.00820833 |   0.00875895 | nan        |   0.833153 | True         | 0.401413  | 1        | FAIL      |
| H1_2y10y_q1_lowest_fwd126excess  | H1_2y10y_level | 791 |  0.0080827   |  0.448991  |   0.00911726 |   0.0080748  | nan        |   0.445141 | True         | 0.653438  | 1        | FAIL      |
| H1_2y10y_q2_fwd63excess          | H1_2y10y_level | 778 | -0.0110371   | -0.694109  |  -0.0375088  |  -0.00266107 |  -1.49897  |  -0.141746 | True         | 0.487614  | 1        | FAIL      |
| H1_2y10y_q2_fwd126excess         | H1_2y10y_level | 778 | -0.000876549 | -0.0388369 |  -0.0628977  |   0.0210064  |  -4.57413  |   0.91713  | False        | 0.96902   | 1        | FAIL      |
| H1_2y10y_q3_fwd63excess          | H1_2y10y_level | 745 |  0.00920131  |  1.06138   |   0.00294337 |   0.0161506  |   0.378599 |   0.963058 | True         | 0.288519  | 1        | FAIL      |
| H1_2y10y_q3_fwd126excess         | H1_2y10y_level | 745 |  0.0112191   |  0.693994  |   0.00728565 |   0.0156121  |   0.83296  |   0.445451 | True         | 0.487686  | 1        | FAIL      |
| H1_2y10y_q4_fwd63excess          | H1_2y10y_level | 758 |  0.00157012  |  0.191141  |  -0.00198525 |   0.0123497  |  -0.198788 |   1.13212  | False        | 0.848415  | 1        | FAIL      |
| H1_2y10y_q4_fwd126excess         | H1_2y10y_level | 758 | -0.0149418   | -0.861017  |  -0.0145541  |  -0.0161174  |  -0.74236  |  -0.456164 | True         | 0.389228  | 1        | FAIL      |
| H1_2y10y_q5_highest_fwd63excess  | H1_2y10y_level | 762 | -0.00837707  | -0.725726  |  -0.00837707 | nan          |  -0.725726 | nan        | False        | 0.468007  | 1        | FAIL      |
| H1_2y10y_q5_highest_fwd126excess | H1_2y10y_level | 762 | -0.00364152  | -0.348694  |  -0.00364152 | nan          |  -0.348694 | nan        | False        | 0.727319  | 1        | FAIL      |
| H2_3m10y_q1_lowest_fwd63excess   | H2_3m10y_level | 781 |  0.0184515   |  2.26123   | nan          |   0.0184515  | nan        |   2.26123  | False        | 0.0237448 | 0.54613  | PARTIAL   |
| H2_3m10y_q1_lowest_fwd126excess  | H2_3m10y_level | 781 |  0.0240747   |  1.90429   | nan          |   0.0240747  | nan        |   1.90429  | False        | 0.0568721 | 1        | FAIL      |
| H2_3m10y_q2_fwd63excess          | H2_3m10y_level | 753 |  0.00548135  |  0.400355  |  -0.0391884  |   0.00805363 |  -2.45043  |   0.558215 | False        | 0.688895  | 1        | FAIL      |
| H2_3m10y_q2_fwd126excess         | H2_3m10y_level | 753 |  0.0309155   |  1.79976   |  -0.0383333  |   0.0352304  |  -4.16884  |   1.97597  | False        | 0.0718983 | 1        | FAIL      |
| H2_3m10y_q3_fwd63excess          | H2_3m10y_level | 766 | -0.00199464  | -0.216685  |  -0.00604563 |   0.00805918 |  -0.528624 |   0.386943 | False        | 0.828454  | 1        | FAIL      |
| H2_3m10y_q3_fwd126excess         | H2_3m10y_level | 766 | -0.0125051   | -0.685203  |  -0.00982362 |  -0.019444   |  -0.55885  |  -0.358609 | True         | 0.493216  | 1        | FAIL      |
| H2_3m10y_q4_fwd63excess          | H2_3m10y_level | 777 | -0.0005791   | -0.0512347 |   0.0114788  |  -0.0386228  |   1.50035  |  -1.26008  | False        | 0.959138  | 1        | FAIL      |
| H2_3m10y_q4_fwd126excess         | H2_3m10y_level | 777 | -0.0146619   | -0.766327  |   0.0058749  |  -0.0794572  |   0.509673 |  -2.11755  | False        | 0.443482  | 1        | FAIL      |
| H2_3m10y_q5_highest_fwd63excess  | H2_3m10y_level | 757 | -0.0218761   | -2.03846   |  -0.0205282  |  -0.0805495  |  -1.91     |  -5.53659  | True         | 0.0415044 | 0.954601 | PARTIAL   |
| H2_3m10y_q5_highest_fwd126excess | H2_3m10y_level | 757 | -0.0258304   | -1.64849   |  -0.0222334  |  -0.182404   |  -1.46766  | -21.2609   | True         | 0.0992518 | 1        | FAIL      |
| H3_inverted_2y10y_fwd126excess   | H3_inversion   | 546 |  0.0313281   |  2.159     | nan          |   0.0313281  | nan        |   2.159    | False        | 0.0308502 | 0.709556 | PARTIAL   |
| H3_inverted_3m10y_fwd126excess   | H3_inversion   | 741 |  0.0241385   |  1.85464   | nan          |   0.0241385  | nan        |   1.85464  | False        | 0.0636473 | 1        | FAIL      |
| H4_inverted2y10y_fwd21rv_excess  | H4_vol         | 546 |  0.00206394  |  0.197209  | nan          |   0.00206394 | nan        |   0.197209 | False        | 0.843664  | 1        | FAIL      |

OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees - treat as noise. Not moved to backtest_strategy stage.
