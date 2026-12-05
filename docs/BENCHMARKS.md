# Benchmarks (generated)

The calibration sections are written by `make benchmarks` from the walk-forward backtest and are overwritten by it. The performance section is copied from `make bench` runs.

Out-of-sample rows: 4614 (17 monthly refits, 0 without a band for lack of evidence).

## Coverage at 90% (band with the online tracker)

| Measure | Value |
|---|---|
| Coverage | 0.902 (95% CI 0.893 to 0.911) |
| Coverage, static split-conformal band | 0.873 (under-covered cells and unions: 11 (A \| 60d+, AA \| 60d+, AAA \| 60d+, BBB and below \| 5-20d, BBB and below \| 60d+, A \| all, AA \| all, AAA \| all, BBB and below \| all, all \| 20-60d, all \| 60d+)) |
| Mean width | 142.0 bp, about 4.07 per 100 face |
| Interval (Winkler) score | 213.1 |
| Worst Mondrian cell shortfall | 0.026 |
| Worst union shortfall | 0.012 |
| Cells and unions significantly under-covered | 0 |

## Reliability

| Nominal | Empirical | 95% CI |
|---|---|---|
| 0.80 | 0.797 | 0.785 to 0.809 |
| 0.90 | 0.902 | 0.893 to 0.911 |
| 0.95 | 0.948 | 0.941 to 0.954 |

## Median accuracy against the baselines

| Method | MAE (bp) | RMSE (bp) |
|---|---|---|
| model | 28.1 | 96.6 |
| B0 | 28.7 | 104.0 |
| B1 | 46.4 | 114.4 |
| B2 | 48.0 | 143.2 |

## Statistical tests

| Test | Statistic | p-value |
|---|---|---|
| kupiec | 0.262 | 0.6086 |
| christoffersen_ind | 0.000 | 0.9876 |
| christoffersen_cc | 0.262 | 0.8770 |
| dm_vs_B0 | -2.448 | 0.0144 |
| dm_vs_B1 | -13.163 | 0.0000 |
| dm_vs_B2 | -13.091 | 0.0000 |

A negative Diebold-Mariano statistic means the model has the smaller absolute error.

## Crisis replay

Shock 2018-09-21; rolling window of 50 trades; target 0.90.

| Measure | Value |
|---|---|
| Minimum rolling coverage, static band | 0.580 |
| Minimum rolling coverage, tracker | 0.740 |
| Trades for the tracker quantile to reach the post-shock level, observed | 148 |
| The same, predicted (lower bound: every trade a miss) | 10 |
| Trades for the static band's rolling coverage to come back, observed | 94 |

<!-- perf:start -->

## Performance (measured with `make bench`, copied by hand)

### 10x stress (config/stress10x.yaml)

| metric | value |
|---|---|
| bonds | 13915 |
| backtest rows | 43428 |
| shipped coverage | 0.915 |
| pipeline seconds | 89.0 |
| bonds checked for band nesting | 2000 |

### alpha switch (no retrain)

| metric | value |
|---|---|
| apply ms (95% CI) | 783 [536, 1030] |
| preview ms (95% CI) | 737 [561, 914] |

### batch valuation

| metric | value |
|---|---|
| bonds per request | 500 |
| bonds/s (95% CI) | 1494 [1198, 1791] |

### dynamic workload (readers + adversary)

| metric | value |
|---|---|
| adversary checks passed | 16/16 |
| errors | 0 |
| p50 ms | 1192.8 |
| p95 ms | 1350.0 |
| p99 ms | 1407.8 |
| reader clients | 8 |
| requests | 200 |
| throughput req/s | 6.6 |

### single valuation latency

| metric | value |
|---|---|
| guard ms | 500.0 |
| max ms | 269.8 |
| p50 ms (95% CI over repeats) | 123.2 [118.1, 128.2] |
| p95 ms (95% CI over repeats) | 171.0 [152.1, 189.9] |
| p99 basis | 40 requests per repeat |
| p99 ms (95% CI over repeats) | 194.5 [155.4, 233.7] |
| requests | 200 |

<!-- perf:end -->
