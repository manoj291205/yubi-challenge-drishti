# Failure modes

What the system does when something is wrong, what it cannot do, and which test or number backs each statement. Measured values come from `docs/BENCHMARKS.md` and `PROGRESS.md`.

## Input and data

| Situation | Behaviour | Guard |
|---|---|---|
| Missing column, negative price, maturity before issue, duplicate `trade_id`, unknown rating, empty table | `DataContractError` naming file, row and column; the pipeline does not start | I16, `test_market_schema.py` |
| A bond or G-sec quote expires inside the data window | The bond is dropped from days it is no longer alive; the run continues | A-11, `alive()` also requires a cash flow after settlement |
| Solver does not converge for a bond | Reported in a mask; never a silent NaN. Invalid prices raise | A-7, I2 |
| A bond with no trade yet | Anchor falls back to the sector x rating index, then rating bucket, then all bonds; `has_anchor = 0`; the tier cannot be Auto | I20 |
| A new issuer | Issuer effect is 0, which is exactly the cell mean | I14, I20 |

## Calibration

| Situation | Behaviour | Guard |
|---|---|---|
| A rating x staleness cell has fewer than 20 calibration scores | Merges with the neighbouring staleness bucket, then the rating bucket, then all bonds. The response states n and the merged cell | I15, `test_conformal.py` |
| After merging there are still too few scores for the requested alpha | `insufficient_evidence`: no band, tier Challenge, never a fabricated interval. Batch NAV excludes the bond and lists it | I15 |
| Alpha so small that no row has a band | 422 `InvalidChange` instead of a crash | A-15 |
| Quantile predictions cross | Sorted per row; the pre-sort crossing rate is logged | I6 |
| A shock moves spreads faster than the calibration window | The static band under-covers. On the IL&FS replay its minimum rolling coverage (50 trades) is 0.58 against the 0.90 target; the tracker's is 0.74 | `crisis.py`, BENCHMARKS |
| After the shock the tracker is slower than it looks | The tracker's quantile took 148 observed trades to reach the post-shock level at 90%, against a lower bound of 10 (every trade a miss) and 94 for the static band's rolling coverage to come back by itself. The tracker bounds long-run miss rate; it does not promise the fastest recovery | I12, BENCHMARKS |
| Coverage in the longest-stale cells | The static band is under-covered in 11 cells and unions (mostly the 60-day-plus staleness cells). The shipped band, with the tracker, has none significantly under-covered | I11, BENCHMARKS |

## Live feed and config

| Situation | Behaviour | Guard |
|---|---|---|
| Duplicate `trade_id` | Idempotent: nothing changes | I17 |
| Timestamp older than the latest accepted trade | 409; the feed is ordered | I17, adversary check |
| Trade outside the data window, unknown ISIN, no time zone | Rejected with a reason and a `trade_rejected` log line | `test_api_live.py` |
| Sub-lot, inter-scheme or outlier print | Accepted into the record but not eligible: no band movement, no tracker update | adversary: ineligible prints never move a band |
| A burst of eligible trades in one bond | Moves that bond's band and the tracker once per bond-day, as the formulas say | adversary, A-15 |
| Cold config key (data, model, curve, scenarios, eligibility, rating buckets) | 409 naming the `make run YUBI__...` command | I18, `test_api_live.py` |
| Rollback | Restores the previous hash exactly; live trades are kept | I18 |

## What it cannot do

- **Real data.** All results are on synthetic data calibrated to published numbers. Coverage on the real market is untested.
- **Live trades are held in memory.** A restart rebuilds from the data directory and loses live-ingested trades; config history is also in memory only (the specification mentions a history file; it is not written).
- **Live ingest is slow.** An eligible trade rebuilds that bond-day's calibration and takes 2 to 3 seconds. The adversarial load test (8 readers plus the adversary, 200 requests) sustained 6.6 requests per second with p99 1.4 s and zero errors.
- **One process.** State is one in-memory snapshot. Scaling out needs a shared snapshot store.
- **The NAV range is a bound, not an interval.** It sums band edges and carries no coverage claim; bonds are correlated, so a calibrated portfolio interval is future work.
- **Instrument scope.** Fixed-coupon bullet bonds only.
- **Curve.** Nelson-Siegel fits the sample with a median error of 1.18 bp (max 2.43). FBIL uses a spline; a spline is the next step if fit error matters.
- **Waterfall baseline.** Secondary-trade steps only; primary-issue and polling steps are skipped.

## Environment

- LightGBM needs the OpenMP runtime; the slim Python image lacked it until A-17.
- Determinism is guaranteed on the same platform and library versions; compare artifacts only across identical environments (I13).
- Windows environment variable names are uppercased, so config overrides are lower-cased on load (A-16).
