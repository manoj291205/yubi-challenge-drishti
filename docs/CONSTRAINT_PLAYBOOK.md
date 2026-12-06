# Constraint playbook

A judge changes a constraint live. For each likely change: the exact key, its class, the command or click path, the number to expect, and the test that covers it. Classes are read from the running system (`GET /v1/config` lists them); the API refuses a cold change with 409 and prints the command.

| Class | Meaning | How it lands |
|---|---|---|
| hot | Recompute bands and tiers from stored scores | Live config panel, about 0.8 s, no retrain |
| warm | Re-run the evaluation from cached predictions | Live config panel, seconds |
| cold | Data or model must be rebuilt | `make run YUBI__section__key=value`, pipeline about 15 s plus the image build |

In the panel: open it over any page, pick a preset or type a key, press Preview (shows the change in coverage, width and tier counts without applying), Apply, and Roll back when done. Every response carries the config hash, so the hash before and after proves what changed.

## 1. "Make it 95%, not 90%"

- Key: `conformal.alpha` 0.10 → 0.05. Class: hot.
- Do: panel preset "95%" → Preview → Apply, while the Calibration Lab or a bond is on screen.
- Expect: bands widen and contain the 90% band (nesting, I9). Calibration shows the 95% reliability point: 0.948 empirical on 4,614 trades (CI 0.941 to 0.954).
- Say: no retrain; the conformal scores are sorted once and alpha only changes which order statistic is read. Apply measured 783 ms (CI 536 to 1,030), preview 737 ms.
- Test: `test_engine.py` (alpha switch under a second, no retrain), I9, `test_api_live.py`.
- Trap: alpha too small for the number of scores in a cell returns `insufficient_evidence` for that cell (no band), and alpha with no band anywhere returns 422. That is correct behaviour, not a failure.

## 2. "AA bonds must hit 90% on their own"

- Already true by construction: the conformal cells are rating bucket x staleness, so each rating bucket is calibrated on its own scores, and unions of cells inherit coverage.
- Do: Calibration Lab → the AA rows and the AA union, with the exact (Clopper-Pearson) interval.
- To make the cell finer (for example AA+ separate from AA): `conformal.rating_buckets`. Class: cold, because the calibration pools and trackers are rebuilt. Command: `CONFIG_FILE=buckets.yaml make local` with the new buckets in that file (merged last over the defaults; `make run` only forwards `YUBI__` variables into the container).
- Test: I11 (per-cell and per-union coverage against the exact bound).

## 3. "Make the crisis worse"

- Keys: `scenarios.ilfs.nbfc_mult` 2.0 → 3.0, `scenarios.ilfs.ramp_days` 40 → 20. Class: cold, and it must regenerate the market.
- Do:
  `make run YUBI__data__source=synthetic YUBI__scenarios__ilfs__nbfc_mult=3.0 YUBI__scenarios__ilfs__ramp_days=20`
  (the committed sample is a fixed file, so the generator must be switched on). Open Crisis Replay.
- Expect: the split-conformal band dips deeper; the tracker still beats it. Baseline numbers on the sample for comparison: minimum rolling coverage 0.58 static, 0.74 tracker.
- Say honestly: the tracker's quantile takes 148 trades to reach the new level at 90%, against 94 for the static band's rolling coverage to recover by itself and a lower bound of 10. What the tracker buys is the higher floor during the shock and a proven long-run miss rate, not the fastest recovery. If asked to "recover faster": raise `conformal.tracker.eta_factor` (change 5).
- Test: `test_crisis.py`, I12, `test_oos.py` (a different shock date, size and multiplier, nothing retuned).

## 4. "Lower the lot size to 2 crore"

- Key: `eligibility.min_lot_cr` 5 → 2. Class: cold (the eligibility filter feeds the stored spreads, features and every calibration pool).
- Do: `make run YUBI__eligibility__min_lot_cr=2` (works on the sample data; no regeneration needed).
- Expect: more eligible trades, noisier prints, wider bands in the thinnest cells. Compare coverage and mean width with the baseline 0.902 and 142 bp.
- Test: store and eligibility tests, I5.

## 5. "Turn off adaptation" / "faster adaptation"

- Keys: `conformal.tracker.enabled` true → false, or `conformal.tracker.eta_factor` 0.1 → 0.3. Class: hot.
- Do: panel → Preview → Apply, then look at Calibration and Crisis Replay.
- Expect: with the tracker off the band is the static split band: 0.873 coverage on the sample against 0.902 with the tracker, and under-covered cells in the 60-day-plus staleness buckets. A larger eta follows the shock faster and gives noisier widths.
- Test: I12 (tracker error bound on adversarial sequences), `test_conformal.py`.

## 6. "Make Auto stricter" / "tier thresholds"

- Keys: `tiers.auto_bp` (20), `tiers.challenge_bp` (75), `tiers.auto_max_step` (2), `flags.priced_like_min_grades` (1). Class: hot.
- Expect: tier counts in the preview shift; no bond is Auto when the waterfall step exceeds `auto_max_step`, when it has no anchor or when it is flagged priced worse than its rating (I20, I22).

## 7. "Use our data"

- Folder with the five files: `DATA_DIR=path make run`. Bad input stops the run with the file, row and column (I16). Nothing is retuned: the model refits on whatever it is given.
- Test: `test_sample_data.py`, I16, `test_oos.py`.

## 8. "Attack it live"

- With the app running: `make adversary URL=http://localhost:8000`. It posts off-market prints, sub-lot and inter-scheme trades, duplicate ids, out-of-order timestamps and bursts of eligible trades, and checks after each. In the load benchmark it passed 16 of 16 checks with zero API errors.
- Expect: ineligible prints never move a band; duplicates change nothing; out-of-order is 409; a burst of eligible trades in one bond moves both band edges, and a second burst on the same bond-day moves the median the way its price moved (deeper when the outlier filter allows, otherwise shallower); an off-market print is either stored as ineligible or refused as unpriceable.
- Test: `test_adversarial_feed.py`, I17.

## 9. "Is this quote fair?" and "Would it have caught TruCap?"

- Bond Valuation → Quote checker: paste a price or a yield. The verdict is rich, cheap, inside or no band, with the gap in bp from the nearest band edge. A price and its equivalent yield give the same verdict (I21).
- The "priced like" flag shows "Rated BBB, priced like BB" from the bond's own spread against the grade matrix, before any downgrade, and blocks Auto (I22).

## 10. "What if 10x the bonds?"

- `make stress` runs 13,915 bonds (config/stress10x.yaml). Measured: pipeline 89 s on an idle machine (191 s on a loaded one), shipped coverage 0.915, band nesting checked on 2,000 bonds. The invariants still hold.
- Bottlenecks named: the monthly LightGBM refits, the point-in-time joins, and a single in-memory snapshot. Remedy: incremental refits, partitioned Parquet, a shared snapshot store.

## Do not change live

Seed, `data.dir`, model quantiles, curve settings, backtest embargo: all cold. If a judge asks, say so and run the command; do not try to force them through the panel.
