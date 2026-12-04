# Defense pack (seed; M12 fills in real numbers and timings)

## Live constraint changes (rehearse each one on the frozen commit)
| # | Judge says | What we change | Class | Where | Expected effect | Covering test |
|---|---|---|---|---|---|---|
| 1 | "Make it 95%, not 90%" | `conformal.alpha` 0.10 → 0.05 via the Live config panel (preset "95%") → Preview → Apply, on whatever page is showing | hot (< 1 s, no retrain) | `config/default.yaml` → `src/valuation/conformal.py` | Bands widen and nest (95% ⊇ 90%); coverage table re-reads | I9 |
| 2 | "AA bonds must hit 90% on their own" | Already true per Mondrian cell. Show the AA union row + CP CI. To make AA its own cell: `conformal.rating_buckets` | warm | `conformal.py` | Per-cell/union coverage ≥ 1−α within the CP bound | I11 |
| 3 | "Make the crisis worse" | `market.scenarios.ilfs.nbfc_mult` 2.0 → 3.0, `ramp_days` 40 → 20, then `make run` with `YUBI__data__source=synthetic YUBI__market__scenarios__ilfs__nbfc_mult=3.0` | cold (regenerate + retrain, < 3 min) | `market/generator.py` | Split conformal dips deeper; the tracker recovers in ≈ Δq/(η(1−α/2)) trades | crisis test + I12 |
| 4 | "Lower the lot size to ₹2 crore" | `eligibility.min_lot_cr` 5 → 2 | warm | `store.py` | More, noisier eligible trades; coverage and width shown in the preview | I5 + store tests |
| 5 | "Turn off adaptation" / "faster adaptation" | `conformal.tracker.enabled` false, or `eta_factor` 0.1 → 0.3 | hot | `conformal.py` | Static split conformal under-covers in the crisis; a larger η recovers faster but gives noisier widths | I12 |

Also be ready for: "would it have caught TruCap?" (Bond Valuation shows "Rated BBB, priced like BB" before any downgrade; I22), "attack it with a live agent" (`make adversary`: junk prints never move a band), "is this platform quote fair?" (paste a quoted YTM into the Quote checker on Bond Valuation → verdict + gap in bp; I21), "a new issuer appears" (it gets the cell mean exactly, I14/I20), "feed a live trade" (`POST /v1/trades`, I17) and "run on our data" (`DATA_DIR=...`, data-contract validation, I16).

## 11 likely questions (answers to tighten with real numbers in M12)
1. **Why is your interval mathematically valid?**
   Split-conformal CQR gives finite-sample coverage ≥ 1−α under exchangeability, for any regressor (Romano et al.), and per Mondrian cell (Angelopoulos & Bates). Under drift, the quantile tracker gives |avg miss − α/2| ≤ (B+η)/(ηT) for any sequence.
2. **Your data is synthetic. Isn't coverage circular?**
   Three things break the circle:
   - the generator uses a Svensson hump + per-ISIN noise while the fitter uses NS;
   - spreads come from OU + a one-factor shock while the model is LightGBM;
   - an OOS seed/scenario test runs with no retune.

   The real next step is NSE/BSE trade reports + the FBIL curve. Stated in SUBMISSION.
3. **Why a residual to an anchor and not the spread level?**
   Trees can't extrapolate. The anchor passes a sector shock through linearly, so a stress level never seen in training still moves the price.
4. **Why separable Nelson–Siegel? FBIL uses a spline.**
   Given τ, the β's are linear, so a grid over τ has no local minima and gives deterministic day-to-day fits. We keep NS only: the generator's Svensson hump gives it honest fit error, and the RMSE is reported. FBIL uses a cubic spline and CCIL publishes NSS; a spline is the 10× next step if fit error matters. (This was also our caught AI error: a claim that FBIL uses Svensson.)
5. **How do you prevent look-ahead?**
   One row per bond-day, a strict `<` ASOF join, ratings joined on publication time, an embargo between train/calibration/test, and the `merge_asof` oracle test plus a perturb-the-future test.
6. **Why the quantile tracker instead of ACI?**
   ACI updates α and can return infinite intervals. The tracker updates the threshold, has the same long-run guarantee, and its recovery time is computable.
7. **What happens to a bond with almost no data?**
   It falls down the waterfall to the cell median anchor, sits in a high-staleness cell, and gets wider bands. If the cell (after merging) has < 20 scores: `insufficient_evidence`, no band, tier Challenge.
8. **How do you know you beat the AMFI waterfall?**
   Diebold–Mariano on absolute errors vs B2 (the AMFI waterfall), and separately vs B1 (pure matrix pricing) and B0 (last trade), over the walk-forward test (numbers + p-values in §6).
9. **"You used lookup tables."**
   The model has none; it learns from trades. The only tables are config inputs: the AMFI outlier band for the B2 baseline we beat, and the generator's rating-transition matrix. Changing them is a config change, and the OOS test uses a different seed and scenario with nothing retuned.
10. **What breaks at 10×?**
   LightGBM refits and the PIT joins. Remediation: incremental refits, partitioned Parquet, DuckDB scale-out or Polars for features, and a Redis snapshot cache for the API.
11. **How does a live config change stay safe under concurrent requests?**
    An immutable snapshot with an atomic reference swap under one lock. Reads never block. `config_hash` is on every response. Rollback restores the exact previous hash (I18).

## Demo flow (≈ 6 min; follows the in-app guided demo tour)
1. `make run` timing (show the CI time-run), then open `localhost:8000` → Home: the problem in one line + three proof tiles → **Start guided demo**.
2. Home "Market today" heatmap → click NBFC-BBB → a stale bond.
3. Bond Valuation: the fan chart, "why this price", the tier and its reason.
4. Calibration Lab: per-cell table + reliability diagram; α slider preview.
5. **Wow:** Crisis Replay, split vs tracker, with the recovery counter.
6. Live change #1: open the Live config panel on Calibration Lab, preset "95%", apply (the coverage table updates behind the panel), then rollback.
7. Tests: `make test` summary + the invariant list.

**Backup if the live demo fails:** screenshots in `.codex/screenshots/`, `artifacts/*.json`, and `docs/BENCHMARKS.md`.
