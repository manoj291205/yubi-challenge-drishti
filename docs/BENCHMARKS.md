# Benchmarks (generated)

Written by `make benchmarks` from the walk-forward backtest. Do not edit by hand.

Out-of-sample rows: 4614 (17 monthly refits, 0 without a band for lack of evidence).

## Coverage at 90% (band with the online tracker)

| Measure | Value |
|---|---|
| Coverage | 0.897 (95% CI 0.888 to 0.906) |
| Coverage, static split-conformal band | 0.881 (under-covered cells and unions: 6 (A \| 60d+, AA \| 60d+, AAA \| 60d+, A \| all, AA \| all, all \| 60d+)) |
| Mean width | 145.7 bp, about 4.17 per 100 face |
| Interval (Winkler) score | 291.6 |
| Worst Mondrian cell shortfall | 0.038 |
| Worst union shortfall | 0.026 |
| Cells and unions significantly under-covered | 1 (all \| 60d+) |

## Reliability

| Nominal | Empirical | 95% CI |
|---|---|---|
| 0.80 | 0.783 | 0.771 to 0.795 |
| 0.90 | 0.897 | 0.888 to 0.906 |
| 0.95 | 0.946 | 0.939 to 0.952 |

## Median accuracy against the baselines

| Method | MAE (bp) | RMSE (bp) |
|---|---|---|
| model | 32.6 | 132.7 |
| B0 | 28.7 | 104.0 |
| B1 | 46.4 | 114.4 |
| B2 | 48.0 | 143.2 |

## Statistical tests

| Test | Statistic | p-value |
|---|---|---|
| kupiec | 0.442 | 0.5064 |
| christoffersen_ind | 0.030 | 0.8625 |
| christoffersen_cc | 0.472 | 0.7900 |
| dm_vs_B0 | 2.635 | 0.0084 |
| dm_vs_B1 | -7.229 | 0.0000 |
| dm_vs_B2 | -8.425 | 0.0000 |

A negative Diebold-Mariano statistic means the model has the smaller absolute error.

## Crisis replay

Shock 2018-09-21; rolling window of 50 trades; target 0.90.

| Measure | Value |
|---|---|
| Minimum rolling coverage, static band | 0.680 |
| Minimum rolling coverage, tracker | 0.740 |
| Trades to recover, tracker (observed) | 21 |
| Trades to recover, tracker (predicted) | 1 |
| Trades to recover, static band (observed) | 181 |
