# US corporate bond net issuance (dealer/underwriter supply-absorption channel) vs SPX forward returns/vol

n=60 quarterly observations, signal dates (quarter_end + 75-day Z.1 publication-lag proxy) 2011-06-14 to 2026-03-16. Limited to 2011-05+ by spy_gex_daily.csv SPX price history start, same binding constraint as every other monthly/quarterly macro study in this program. Data source pivoted from the queue's original SIFMA xlsx (too thin, see fetchCorporateBondIssuance.py docstring) to FRED Z.1 BOGZ1FA893063005Q net issues. See script docstring for pre-registered H1-H3.

Result: 0 PASS, 1 PARTIAL, 19 FAIL out of 20 cells (20 had a computable NW t-stat, Bonferroni m=20).

Best cell by |NW t|: H2_qoqchg_q5_fwd63ret (family H2_momentum), n=12, NW t=+2.10, bonf_p=0.715, sign_agree=True, verdict=PARTIAL.

| hyp                   | family      |   n |      nw_t |   bonf_p |      mean_H1 |      mean_H2 | sign_agree   | verdict   |
|:----------------------|:------------|----:|----------:|---------:|-------------:|-------------:|:-------------|:----------|
| H1_issz_q1_fwd63ret   | H1_level    |  12 |  0.549856 | 1        | -0.0192101   |  0.0465997   | False        | FAIL      |
| H1_issz_q1_fwd63rv    | H1_level    |  12 |  0.999807 | 1        | -0.0239857   |  0.0844782   | False        | FAIL      |
| H1_issz_q2_fwd63ret   | H1_level    |  12 | -0.756268 | 1        | -0.0259697   | -0.000936792 | True         | FAIL      |
| H1_issz_q2_fwd63rv    | H1_level    |  12 | -0.34933  | 1        | -0.00924165  | -0.00530876  | True         | FAIL      |
| H1_issz_q3_fwd63ret   | H1_level    |  12 |  0.906658 | 1        | -0.00112707  |  0.0191765   | False        | FAIL      |
| H1_issz_q3_fwd63rv    | H1_level    |  12 | -0.441091 | 1        |  0.0115061   | -0.0200935   | False        | FAIL      |
| H1_issz_q4_fwd63ret   | H1_level    |  12 | -0.87594  | 1        |  0.00105168  | -0.0570131   | False        | FAIL      |
| H1_issz_q4_fwd63rv    | H1_level    |  12 | -0.137724 | 1        | -0.0366968   |  0.0614149   | False        | FAIL      |
| H1_issz_q5_fwd63ret   | H1_level    |  12 |  0.536491 | 1        |  0.0124476   |  0.00370028  | True         | FAIL      |
| H1_issz_q5_fwd63rv    | H1_level    |  12 | -0.832586 | 1        | -0.0423771   |  0.00961019  | False        | FAIL      |
| H2_qoqchg_q1_fwd63ret | H2_momentum |  12 |  0.823118 | 1        |  3.59509e-07 |  0.0311293   | True         | FAIL      |
| H2_qoqchg_q1_fwd63rv  | H2_momentum |  12 |  1.40126  | 1        | -0.0305507   |  0.0648739   | False        | FAIL      |
| H2_qoqchg_q2_fwd63ret | H2_momentum |  12 | -1.21507  | 1        | -0.0268413   | -0.0364559   | True         | FAIL      |
| H2_qoqchg_q2_fwd63rv  | H2_momentum |  12 |  0.429274 | 1        | -0.0197207   |  0.0573998   | False        | FAIL      |
| H2_qoqchg_q3_fwd63ret | H2_momentum |  12 | -0.67769  | 1        | -0.010017    | -0.00659657  | True         | FAIL      |
| H2_qoqchg_q3_fwd63rv  | H2_momentum |  12 | -0.847329 | 1        | -0.0138734   | -0.016719    | True         | FAIL      |
| H2_qoqchg_q4_fwd63ret | H2_momentum |  12 | -0.443819 | 1        | -0.00224965  | -0.00721235  | True         | FAIL      |
| H2_qoqchg_q4_fwd63rv  | H2_momentum |  12 | -0.563837 | 1        | -0.00150818  | -0.0173117   | True         | FAIL      |
| H2_qoqchg_q5_fwd63ret | H2_momentum |  12 |  2.09989  | 0.714771 |  0.0194269   |  0.0252196   | True         | PARTIAL   |
| H2_qoqchg_q5_fwd63rv  | H2_momentum |  12 | -1.50669  | 1        | -0.0663751   | -0.000657834 | True         | FAIL      |


OVERALL VERDICT: PARTIAL. At least one cell clears |NW t|>=2.0 but fails Bonferroni and/or one half disagrees in sign - treat as noise given the quarterly power ceiling. Not moved to backtest_strategy stage.
