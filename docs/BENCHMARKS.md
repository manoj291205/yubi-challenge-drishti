# Benchmarks (generated)

Written by `make benchmarks` from the walk-forward backtest. Do not edit by hand.

Out-of-sample rows: 4614 (17 monthly refits, 0 without a band for lack of evidence).

## Coverage at 90% (band with the online tracker)

| Measure | Value |
|---|---|
| Coverage | 0.902 (95% CI 0.893 to 0.910) |
| Coverage, static split-conformal band | 0.873 (under-covered cells and unions: 11 (A \| 60d+, AA \| 60d+, AAA \| 60d+, BBB and below \| 5-20d, BBB and below \| 60d+, A \| all, AA \| all, AAA \| all, BBB and below \| all, all \| 20-60d, all \| 60d+)) |
| Mean width | 142.4 bp, about 4.09 per 100 face |
| Interval (Winkler) score | 214.1 |
| Worst Mondrian cell shortfall | 0.035 |
| Worst union shortfall | 0.014 |
| Cells and unions significantly under-covered | 0 |

## Reliability

| Nominal | Empirical | 95% CI |
|---|---|---|
| 0.80 | 0.797 | 0.785 to 0.809 |
| 0.90 | 0.902 | 0.893 to 0.910 |
| 0.95 | 0.948 | 0.942 to 0.955 |

## Median accuracy against the baselines

| Method | MAE (bp) | RMSE (bp) |
|---|---|---|
| model | 28.0 | 96.6 |
| B0 | 28.7 | 104.0 |
| B1 | 46.4 | 114.4 |
| B2 | 48.0 | 143.2 |

## Statistical tests

| Test | Statistic | p-value |
|---|---|---|
| kupiec | 0.171 | 0.6794 |
| christoffersen_ind | 1.211 | 0.2711 |
| christoffersen_cc | 1.382 | 0.5011 |
| dm_vs_B0 | -2.572 | 0.0101 |
| dm_vs_B1 | -13.175 | 0.0000 |
| dm_vs_B2 | -13.134 | 0.0000 |

A negative Diebold-Mariano statistic means the model has the smaller absolute error.

## Crisis replay

Shock 2018-09-21; rolling window of 50 trades; target 0.90.

| Measure | Value |
|---|---|
| Minimum rolling coverage, static band | 0.600 |
| Minimum rolling coverage, tracker | 0.760 |
| Trades for the tracker quantile to reach the post-shock level, observed | 178 |
| The same, predicted (lower bound: every trade a miss) | 11 |
| Trades for the static band's rolling coverage to come back, observed | 94 |
