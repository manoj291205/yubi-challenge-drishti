# Defense pack

Numbers are from the committed sample run (`docs/BENCHMARKS.md`, `artifacts/*.json`) and are measurements on synthetic data, not claims about the real market. Keys, classes and click paths for live changes are in `docs/CONSTRAINT_PLAYBOOK.md`.

## One-minute story

Rarely traded Indian corporate bonds have a last trade that is days or weeks old, so today's price is a matrix lookup with no error bar. Drishti prices the bond from its last trade and the market's move since, predicts the residual with a quantile model, and wraps the band in conformal calibration per rating and staleness cell. The band is judged against the next real trade: 90.2% coverage at the 90% setting on 4,614 out-of-sample trades (95% CI 89.3 to 91.1), a median error of 28.1 bp against 28.7 (last trade), 46.4 (matrix roll) and 48.0 (AMFI-style waterfall). When a shock arrives the online tracker keeps the floor higher than the static band: minimum rolling coverage 0.74 against 0.58.

## Live constraint changes (rehearse each on the frozen commit)

| # | Judge says | Key (class) | Do | Expect |
|---|---|---|---|---|
| 1 | "95%, not 90%" | `conformal.alpha` 0.10 → 0.05 (hot) | Panel preset, Preview, Apply | Wider nested bands in 0.8 s, no retrain; 0.948 empirical |
| 2 | "AA must hit 90% alone" | already per rating cell; finer cells: `conformal.rating_buckets` (cold) | Calibration Lab AA row and union with exact CI | Coverage at or above target within the bound (I11) |
| 3 | "Make the crisis worse" | `scenarios.ilfs.nbfc_mult` 2.0 → 3.0, `ramp_days` 40 → 20 (cold) | `make run YUBI__data__source=synthetic YUBI__scenarios__ilfs__nbfc_mult=3.0 YUBI__scenarios__ilfs__ramp_days=20` | Static band dips deeper; tracker floor stays higher |
| 4 | "Lot size 2 crore" | `eligibility.min_lot_cr` 5 → 2 (cold) | `make run YUBI__eligibility__min_lot_cr=2` | More, noisier trades; compare coverage and width |
| 5 | "Turn off / speed up adaptation" | `conformal.tracker.enabled`, `eta_factor` 0.1 → 0.3 (hot) | Panel | Static band 0.873 coverage against 0.902; faster shock tracking, noisier widths |

Also ready: "would it have caught TruCap?" (priced-like flag, I22), "attack it live" (`make adversary`, I17), "is this quote fair?" (quote checker, I21), "new issuer" (cell mean, I14 and I20), "feed a live trade" (`POST /v1/trades`), "run on our data" (`DATA_DIR=...`, I16).

## 12 likely questions

1. **Why is the interval valid?**
   Split-conformal CQR gives finite-sample coverage of at least 1 - alpha under exchangeability for any regressor (Romano, Patterson and Candes), and per Mondrian cell (Angelopoulos and Bates). We calibrate each tail at alpha/2 with the order statistic k = ceil((n+1)(1 - alpha/2)). Under drift the quantile tracker keeps the long-run miss rate within (B + eta)/(eta T) of alpha/2 for any sequence (tested on adversarial sequences, I12). The backtest is the empirical check: Kupiec p = 0.61, Christoffersen independence p = 0.99 and conditional coverage p = 0.88, so neither the miss rate nor miss clustering is rejected.

2. **The data is synthetic. Isn't coverage circular?**
   It is the main limitation and we say so. Three things keep it from being a tautology: the generator uses a Svensson hump, per-ISIN noise, Ornstein-Uhlenbeck spreads with a sector factor and INGARCH arrivals while the fitter is plain Nelson-Siegel plus LightGBM; the walk-forward test only uses information before each date; and an out-of-sample test reruns the whole pipeline on another seed, a smaller universe and a different, milder shock, asserting coverage and the median advantage without retuning. Real NSE/BSE trade reports and the FBIL curve are the next step; the pipeline takes them through the same data contract.

3. **Why a residual to an anchor, not the spread level?**
   Trees cannot extrapolate. The anchor (last spread plus a share w of the sector x rating index move since) carries a stress level the training set never saw straight into the price. w is the least-squares slope on training rows only, clipped to [0, 1], because a 20-day median index measures composition as well as market moves.

4. **Why separable Nelson-Siegel? FBIL uses a spline.**
   Given tau the three betas are linear, so a grid over tau has no local minima and the fit is deterministic day to day. Median fit error on the sample is 1.18 bp (max 2.43). FBIL uses a cubic spline and CCIL publishes NSS; a spline is the next step if fit error matters. (We first claimed FBIL used NSS; that was our logged AI error, A-1.)

5. **How do you prevent look-ahead?**
   One row per bond-day, strict `<` ASOF join, ratings joined on publication time, an embargo between train, calibration and test, a `merge_asof` oracle, a shuffle-invariance test and a perturb-the-future test (I5). A global running total once let other keys change past features; that bug is logged (A-12).

6. **Why a quantile tracker instead of ACI?**
   ACI adapts alpha and can return infinite intervals. The tracker adapts the threshold itself, keeps the same long-run guarantee and its recovery time is computable. Be honest about recovery: the tracker's quantile took 148 observed trades to reach the post-shock level at 90% (lower bound 10, every trade a miss) while the static band's rolling coverage came back on its own after 94. The tracker's value is the higher floor during the shock (0.74 against 0.58) and the proven long-run rate.

7. **What happens to a bond with almost no data?**
   It uses the cell index as its anchor, sits in a long-staleness cell and gets a wider band. If the merged cell still has fewer than 20 scores for the requested alpha: `insufficient_evidence`, no band, tier Challenge, never a fabricated interval (I15). A new issuer gets the cell mean exactly.

8. **How do you know you beat the AMFI waterfall?**
   Diebold-Mariano on absolute errors with a Newey-West variance (lag 5), against each baseline separately: versus B2 (simplified AMFI waterfall) statistic -13.1, p < 0.0001; versus B1 (matrix roll) -13.2, p < 0.0001; versus B0 (last trade carried forward) -2.45, p = 0.014. B0 is the hard one: the margin is 28.1 against 28.7 bp MAE, significant but small, and it does not hold on every data set: on judge-style variants of the sample (dates shifted 4 years, 300 bonds, data before 2018-07) the model's MAE was 26.6 vs 26.6, 30.9 vs 30.7 and 20.0 vs 18.7 bp against B0, while it beat B1 and B2 on all of them. The larger gain is that B0 has no error bar.

9. **"You used lookup tables."**
   The model has none; it learns from trades. Two tables are config inputs: the AMFI outlier band for the baseline we beat, and the generator's rating-transition matrix. The rating order is an ordinal encoding. Neither is a price table, and the out-of-sample run changes seed and scenario without retuning.

10. **What breaks at 10x?**
    `make stress` runs 13,915 bonds: pipeline 89 s on an idle machine, shipped coverage 0.915, nesting checked on 2,000 bonds. Bottlenecks: monthly LightGBM refits, the point-in-time joins, one in-memory snapshot, and 2 to 3 s per eligible live trade because each rebuilds its bond-day calibration. Remedies: incremental refits, partitioned Parquet or Polars for features, incremental calibration updates, a shared snapshot store for several API processes.

11. **How does a live config change stay safe under concurrent requests?**
    The state is an immutable snapshot. Readers use the current reference without a lock. A write (config apply, trade ingest) takes one lock, builds a new snapshot and swaps the reference. Every response carries the config hash. Rollback restores the exact previous hash (I18). Concurrent ingests equal the sequential result and duplicates are idempotent (I17). Under the load benchmark (8 readers plus the adversary) there were zero errors; throughput was 6.6 requests per second at p99 1.4 s, which is the cost of rebuilding state on writes.

12. **Why are most bonds Challenge?**
    Because the band is honest. On 31 Dec 2019 at α 0.1, the 1,401 outstanding bonds split 16 Auto (1.1%), 196 Review (14.0%) and 1,189 Challenge (84.9%). Every Challenge bond is there for one reason: its price range is wider than `tiers.challenge_bp` (75 bp of price). A calibrated 90% band averages 142 bp of spread, which on a bond with a few years of duration is far above 75 bp of price (INE901NE0703: ±305 bp). Most of the universe has not traded for weeks, so a desk should check it. The thresholds are hot settings, not part of the model. Previewed live: `tiers.challenge_bp` 150 gives 16 / 390 / 995; 300 with `tiers.auto_bp` 50 gives 43 / 654 / 704; α 0.2 narrows the band to 101 bp and gives 23 / 276 / 1,102. Coverage is unchanged by the tier settings. Lowering the bar to make the tiers look better would hide risk; it is the risk team's call.

## Numbers to have in your head

| What | Value |
|---|---|
| Universe | 1,877 bonds in the sample data; 1,401 outstanding on 31 Dec 2019 (Home's "of 1,401 bonds") |
| Tiers at α 0.1, 31 Dec 2019 | Auto 16, Review 196, Challenge 1,189 |
| Coverage at 90% (tracker band) | 0.902 on 4,614 trades, CI 0.893 to 0.911 |
| Reliability at 80 / 90 / 95% | 0.797 / 0.902 / 0.948 |
| Mean width | 142 bp (about 4.1 per 100 face) |
| Median MAE (bp): model, B0, B1, B2 | 28.1, 28.7, 46.4, 48.0 |
| Crisis minimum rolling coverage: static, tracker | 0.58, 0.74 |
| Single valuation latency (idle machine, test client) | p50 123 ms, p95 171 ms, p99 195 ms (CI 155 to 234) |
| Alpha switch | apply 783 ms, preview 737 ms |
| Batch valuation | 1,494 bonds/s |
| Vectorised yield solver vs scalar Decimal loop, 10k bonds | 0.045 s vs 27.3 s, about 600x (589x to 605x over repeated runs; `artifacts/bench_pricing.json`) |
| Pipeline in the container | about 15 s here, 32 s on the CI runner; cold build plus pipeline 139 s in CI (`run-budget`), 228 s here on a first image pull |
| Tests | 424 pass in about 4 min 7 s; the 85% coverage gate is met |

## Demo flow (about 6 minutes; follows the in-app guided tour)

1. Show `make run` (or the CI time-run), open `localhost:8000`: Home, the problem in one line and three proof tiles from the artifacts. Start the guided demo.
2. Heatmap: click an NBFC cell and a stale bond.
3. Bond Valuation: fan chart, "why this price", tier and its reason, the quote checker with a rich quote.
4. Calibration Lab: per-cell table, reliability diagram, alpha preview.
5. Crisis Replay: split against tracker, with the recovery counters.
6. Live change 1: panel, preset "95%", Apply (the table updates behind the panel), Roll back.
7. `make test` summary and the invariant list; `make adversary` against the running app.

**Backup if the live demo fails:** `artifacts/*.json` and `docs/BENCHMARKS.md` (the pipeline output the UI reads). If Docker is unavailable on the demo machine, `make local` runs the same pipeline.
