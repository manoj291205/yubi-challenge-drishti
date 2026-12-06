# AI assistance audit log (feeds SUBMISSION.md §8)

Tools used: Claude Code (Opus 5.5 for planning, checkpoints and math audits; Sonnet 5.5 for coding; Haiku 5.5 for test/mandate/doc checks) and OpenAI Codex (frontend). Codex's own entries are in `docs/FRONTEND_AI_BUGS.md`.

Entry format: date (IST) · tool · what was wrong · how it was caught · fix · guarding test.

## A-1 · FBIL G-sec curve method misstated
- **Date:** 3 Dec 2026, planning
- **Tool:** a Claude planning session
- **Wrong:** it claimed FBIL fits the G-sec curve with Nelson–Siegel–Svensson, and planned to "match FBIL" with NSS.
- **Caught by:** checking FBIL's own methodology document. FBIL uses a cubic spline (Pienaar–Choudhry variant); CCIL publishes NSS. A third-party GitHub note had repeated the wrong claim.
- **Fix:** the curve is separable NS (deterministic, no local minima), not an attempt to "match FBIL". The docs cite the correct bodies: FBIL = cubic spline, CCIL = NSS.
- **Guard:** `tests/unit/test_curve.py` (NS recovers known parameters, fit RMSE reported); an ADR on curve choice that cites both bodies.

## A-2 · Holiday roll direction for redemptions
- **Date:** 3 Dec 2026, planning
- **Tool:** a Claude planning session
- **Wrong:** the plan said every cash flow falling on a holiday moves to the next working day.
- **Caught by:** the algorithm review against the SEBI working-group report (Annex E). Coupons move to the next working day; **redemptions move to the previous** working day.
- **Fix:** each cash flow stores both `due_date` and `payment_date` with direction-specific rolls; pricing uses `due_date` (SEBI circular, Aug 2025).
- **Guard:** invariant I3 golden cases (`tests/golden/test_schedule.py`).

## A-3 · Diebold–Li λ units
- **Date:** 3 Dec 2026, planning
- **Tool:** a Claude planning session
- **Wrong:** λ = 0.0609 was used with maturities in years. That value applies to maturities in months; in years it is ≈ 0.73.
- **Caught by:** the algorithm review.
- **Fix:** the generator config states its units, and the τ grid is in years.
- **Guard:** generator stylized-facts test (curve shape at the 2–3 y hump).

## A-4 · Log helper keyword collision
- **Date:** 4 Dec 2026, M0
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** `log.event(logger, name, level, **fields)` took a positional parameter called `name`, so every call that logged a field named `name` (a stage name) raised `TypeError: got multiple values for argument 'name'`.
- **Caught by:** `tests/unit/test_log.py`, on the first run.
- **Fix:** the parameter is `message`; stage logs keep their `name` field.
- **Guard:** `tests/unit/test_log.py::test_json_record_has_core_fields_and_hash`.

## A-5 · Config hash differed between Windows and Linux
- **Date:** 4 Dec 2026, M0
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** `data.dir` was a `Path`, which dumps as `data\sample` on Windows and `data/sample` on Linux, so the same config gave two different `config_hash` values on the dev box and in Docker.
- **Caught by:** the Opus step audit of M0, which dumped the config on Windows.
- **Fix:** `DataCfg.dir` serialises with `as_posix()`.
- **Guard:** `tests/unit/test_config.py::test_dumped_paths_use_forward_slashes`.

## A-6 · Wrong hand-derived test expectations in M1
- **Date:** 4 Dec 2026, M1
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** two tests encoded the AI's own arithmetic mistakes. A last-coupon-period test divided 91 days by 365 although the span contains 29 Feb 2020 (Act/Act-SEBI uses 366). The face-doubling invariant compared `round(2x)` with `2 * round(x)`, which differ by a rounding step (197.8363 vs 197.8364).
- **Caught by:** the tests failing against code that was right; each expectation was re-derived by hand from the day-count rule.
- **Fix:** denominator 366 in the golden; I1 compares `round(2x)` with `round(2 * single)` and bounds the unrounded gap by 10^-(decimal_prec-4).
- **Guard:** `tests/edge_cases/test_pricing_edges.py::test_last_coupon_period_prices_a_single_flow`, `tests/invariants/test_pricing_invariants.py::test_I1_doubling_face_doubles_the_decimal_price`.

## A-7 · Solver returned NaN on an invalid price
- **Date:** 4 Dec 2026, M1
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** the solver docstring promised "never NaN", but a NaN dirty price produced a NaN starting yield that survived `np.clip` and every bisection, so the result was `x = NaN, converged = False`. Also `coupon_freq = 5` silently built a 2-month schedule.
- **Caught by:** the Opus step audit of M1, which probed the solver with a NaN target and the schedule with freq 5.
- **Fix:** `solve_yield`/`solve_zspread` reject non-finite or non-positive dirty prices and bonds with no flows left; `build_schedule` requires `coupon_freq` to divide 12.
- **Guard:** `tests/edge_cases/test_pricing_edges.py::test_invalid_dirty_price_is_rejected_not_returned_as_nan`, `::test_coupon_frequency_must_divide_twelve`.

## A-8 · Hand-built fixtures contradicted each other and the spec
- **Date:** 4 Dec 2026, M2
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** the first fixture set passed schema validation but disagreed with itself: the fan's 0-day band differed from the headline band, the stale bond's valuation said it last traded 74 days ago while its history ended 27 days ago and its last spread differed (541 vs 571), a trade inside the band was flagged `covered: false`, the crisis series ran past `as_of`, an `insufficient_evidence` cell was not merged to `all`, and a split-recovery figure of 118 trades never appeared in the series. The API also returned FastAPI's default `{detail: ...}` error bodies instead of `{code, message, detail}`.
- **Caught by:** the Opus step audit of M2 (two rounds), which cross-read fixtures against each other and probed the live error bodies.
- **Fix:** the fixture generator derives half-widths, recovery counts and cell labels from the same numbers; error handlers return the contract `Error`.
- **Guard:** the cross-fixture tests in `tests/integration/test_contract.py` (fan h0, tier thresholds, history vs evidence, covered flag, crisis recovery from the series, insufficient-cell merge, error shapes).

## A-9 · Generator draft: G-secs issued after their own quotes, wrong ramp index, invalid log JSON, naive timestamps accepted
- **Date:** 4 Dec 2026, M3
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** (1) the first generator run crashed with "settlement before the issue date": G-secs were issued `maturity - 10y`, so the 2035 bond did not exist yet in 2017; (2) the stylized crisis check indexed the end of the ramp as `first + argmax(profile >= 1)` on an array that already started at day 0, so it read past the end; (3) `make validate-data` logged `Infinity` for an unbounded band, which is not valid JSON; (4) the data contract accepted `2019-03-04 11:30` as an IST timestamp although the contract requires an explicit offset.
- **Caught by:** running the generator and the checks end to end before writing tests (1, 2, 3) and by the I16 parametrised test for a timestamp without an offset (4).
- **Fix:** G-secs are issued before the market starts; the ramp end is `first + ramp_days`; unbounded bands log as null; timestamps need an offset.
- **Guard:** `tests/integration/test_sample_data.py` (stylized facts, sample byte-identity), `tests/unit/test_market_schema.py::test_bad_values_raise_with_the_offending_column`.

## A-10 · Stylized-fact checks that could not fail, and a contract with holes
- **Date:** 4 Dec 2026, M3
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** the first dispersion check pooled variance over all bonds, so the spread in intensity between bonds alone gave an index above 1 and a plain Poisson market (alpha = beta = 0) passed. The sector-correlation check rebuilt the generator's own innovations from its OU series and returned rho by construction (rho = 0.2 gave 0.19 against 0.2). The data contract accepted a percent coupon ("8.00"), a price of 9999, one issuer in two sectors, two ratings at one timestamp, an unrated issuer and empty tables, and an empty bonds table crashed with a raw `TypeError`. The first generator also used multiplicative log-spread dynamics where §3.5 specifies additive bp.
- **Caught by:** the Opus step audit of M3, which re-ran the checks with a plain Poisson market and with other rho values and probed `load_dir` with malformed folders.
- **Fix:** dispersion is measured around each bond's own mean; the correlation is taken on daily fair-spread changes outside the shock window, rating changes and regime flips; the contract rejects each case above with file, row and column; spreads are additive in bp.
- **Also found by the re-audit:** `make validate-data` crashed with a raw `TypeError` on a folder with no defaulted issuer, and with an `IndexError` on trades outside the configured market window, because the first rewrite ran the file checks on `data.dir` against a grid from the config instead of the data.
- **Guard:** `tests/integration/test_sample_data.py::test_a_plain_poisson_market_fails_the_dispersion_check`, `::test_a_wrong_rho_fails_the_sector_correlation_check`, `tests/unit/test_market_schema.py::test_I16_*`, `::test_stylized_checks_run_on_a_hand_made_folder_without_raising`.

## A-11 · One expiring bond or G-sec quote stopped the whole pipeline
- **Date:** 4 Dec 2026, M4 (found at CP1)
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** a trade or G-sec quote dated the day before the last cash flow passed the data contract, but after T+1 settlement no cash flow was left, so the solver raised for the entire batch. The generator never produced such rows, so only judge-supplied data would have hit it. The curve fit also picked the first tau silently when every fit was non-finite.
- **Caught by:** the Opus CP1 review, which reproduced the crash with a two-bond folder.
- **Fix:** such trades go to the rejected log with the reason "no cash flow after settlement", such quotes are left out of the curve inputs, and a curve with no finite fit raises.
- **Guard:** `tests/unit/test_store.py::test_a_trade_settling_on_the_last_cash_flow_is_rejected_not_fatal`, `::test_a_gsec_quoted_on_its_last_cash_flow_is_left_out_of_the_curve_inputs`.

## A-12 · A global running total let other keys and future dates change past features
- **Date:** 4 Dec 2026, M5
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** `window_sum` took windowed sums as differences of one cumulative sum over all keys. Float rounding let rows of other keys, including rows dated after the query, move the issuer effect of earlier rows by about 1e-13 bp, and summation followed input row order. Those bits moved LightGBM bin thresholds, so rewriting future data or shuffling the input rows gave a different trained model. The first leakage test missed it because it compared with a tolerance. A second finding of the same audit: the first spec text for the model asked for LightGBM `monotone_constraints`, which the quantile objective rejects (B-1, resolved by owner-approved rearrangement).
- **Caught by:** the Opus quant-reviewer leakage audit of M5, which rewrote later data and shuffled rows and compared model text.
- **Fix:** running totals restart at each key and add in a fixed (key, pos, value) order; the leakage and shuffle tests compare exactly and also compare the trained model text.
- **Guard:** `tests/unit/test_features.py::test_window_sum_ignores_other_keys_to_the_last_bit`, `::test_window_sum_is_invariant_to_input_order`, `tests/invariants/test_model_invariants.py::test_I5_rewriting_later_data_leaves_an_earlier_model_bit_identical`, `::test_I13_shuffled_daily_input_gives_a_bit_identical_model`.

## A-13 · The fan and the I12 test hid weaknesses in the M6 engine
- **Date:** 4 Dec 2026, M6
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** (1) The fan re-predicted at later horizons even when the main band had too little evidence, so a fan could show numbers with no band behind them. (2) The tracker coverage test (I12) bound was loosened to pass; the proven bound is 2 eta. (3) A test named for float ranking did not test float ranking.
- **Caught by:** the Opus step-auditor of M6.
- **Fix:** fan entries are None when the main band is insufficient; the I12 bound is the stated 2 eta with its derivation in the test; the test was renamed and made to test what it names. A mutation check showed the nesting test fails without the running max.
- **Guard:** `tests/unit/test_engine.py`, `tests/unit/test_conformal.py`.


## A-14 · I11 "unions" were the cells again, so a real under-coverage passed
- **Date:** 4 Dec 2026, M7 (found at CP2)
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** §3.13 asks for Clopper-Pearson coverage per Mondrian cell and per union (rating bucket over all staleness, staleness bucket over all ratings). The backtest grouped "unions" by the merged calibration pool, which on the sample data is always the cell itself, so every union row repeated a cell row and no real union was ever tested. With real unions the shipped tracker band under-covers the 60d+ staleness union (0.874, upper CP limit 0.893 against 0.90), and I11 fails. The duplicated labels also made the static band's count read 6 under-covered groups when there were 3. A second, smaller finding: the embargo test recomputed the index arithmetic (`cal_start - embargo + embargo == cal_start`) instead of looking at what `walk_forward` fitted and calibrated on.
- **Caught by:** the Opus CP2 review, which recomputed coverage by hand from the walk-forward frame and found no row where the pool differed from the cell.
- **Fix:** `backtest.py` records the rating and staleness bucket of every row and scores the two families of unions ("AA | all", "all | 60d+"). The embargo test now spies on `model.fit`, `engine.calibrate` and `_month_bands` and checks the working-day gaps between the frames they receive; removing the train embargo makes it fail.
- **Guard:** `tests/invariants/test_backtest_invariants.py::test_I11_every_cell_and_union_covers_within_its_clopper_pearson_bound` (now red, owner decision pending), `tests/unit/test_backtest.py::test_each_month_trains_and_calibrates_strictly_before_it_with_an_embargo`.

## A-15 · M8 live state: warm keys that did nothing, a double-counted tracker, a rollback that toggled
- **Date:** 4 Dec 2026
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** (1) `eligibility.*`, `conformal.calibration_days` and `conformal.rating_buckets` were declared warm, but a warm change re-reads cached predictions and so changed only the hash (or, for `rating_buckets`, left the history tables built with the old buckets, misaligning every heatmap column). (2) The live feed accepted prints dated before the latest print in the data and after the live window. (3) Each eligible print on one bond-day fed the tracker again, so a burst of k prints moved it k steps where the backtest takes one. (4) A second rollback re-applied the change the first had undone. (5) A valid α of 0.0005 left no banded row and crashed the evaluation with `KeyError: 'all'`.
- **Caught by:** the Opus step-auditor, which probed a real snapshot (the hash changed while coverage, width and n stayed identical; a 2018 print merged into 2018 history; two prints produced two tracker rows). The α crash was found while writing the `no_band` test.
- **Fix:** the five keys are cold (409 with the `make run` command, OQ-32); the live feed rejects prints older than the latest print or past the grid end; a bond-day keeps one live row and the trackers are rebuilt from the cached calibration; rollback uses an undo stack; an α with no banded rows is refused with 422.
- **Guard:** `tests/integration/test_api_live.py` (`test_settings_that_need_a_refit_are_refused_not_silently_ignored`, `test_historic_and_future_prints_are_refused`, `test_a_burst_on_one_bond_day_moves_the_tracker_once_per_day`, `test_I18_two_rollbacks_walk_back_through_two_applies`, `test_a_bad_quote_is_rejected_and_too_small_an_alpha_is_refused`).

## A-16 · Scale and load found three faults the 400-issuer tests could not
- **Date:** 4 Dec 2026
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** (1) `state.alive` listed bonds with `maturity > as_of`, so a bond maturing inside the T+1 settlement lag had no cash flow to price and the 10x stress run died in `solve_yield` ("every bond needs at least one cash flow after settlement"); the 1x sample has no such bond. (2) `PitStore` shared one DuckDB connection and registered query tables under fixed names, so two concurrent valuation requests raised `ResourceInUseException` (the dynamic-workload benchmark). (3) The adversary's first target bond had too few recent prints for the outlier filter (fewer than three in the window never marks an outlier, PSEUDOCODE D-3), so a print 25% off market was accepted and moved the band: the attack was wrong, not the filter.
- **Caught by:** `make stress` (1), `tests/benchmarks/test_load.py` (2), `tests/integration/test_adversarial_feed.py` (3).
- **Fix:** `alive` also requires a cash flow after settlement; every `PitStore` query runs on its own cursor over tables created once; the adversary picks a bond with at least `min_recent_prints` eligible prints in the last `recent_days`.
- **Guard:** `test_a_bond_maturing_inside_the_settlement_lag_is_not_valued`, `tests/integration/test_stress.py`, `tests/benchmarks/test_load.py`, `tests/integration/test_adversarial_feed.py`.

## A-17 · Dockerfile missing the OpenMP runtime
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** the Dockerfile used `python:3.12-slim` and never installed `libgomp1`, so `import lightgbm` failed in the container with `libgomp.so.1: cannot open shared object file` and `make run` would have died on the first pipeline stage. Every local test passed because the Windows wheel bundles its own runtime.
- **Caught by:** the first `make time-run` once a Docker daemon was available, after M10 and M11 had been signed off without one.
- **Fix:** `apt-get install --no-install-recommends libgomp1` in the app stage. The container now runs the pipeline in 17 s and serves the UI and API; a cold build plus run measured 228 s on this machine with a first-time image pull.
- **Guard:** the CI `time-run` and container-serves-UI jobs; no local unit test can see this class of bug.

## A-18 · Two live-defense commands did not work in the container
- **Date:** 4 Dec 2026
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** (1) the image created only `/app/artifacts` for the non-root user, so `data.source=synthetic` ("make the crisis worse", CONSTRAINT_PLAYBOOK change 3) could not create `/app/data/generated` (`mkdir: Permission denied`). (2) `make run` forwarded only `YUBI__` variables, so `DATA_DIR=path make run` (README, "use our data") silently ran on the committed sample instead of the judge's folder.
- **Caught by:** the CP3 Opus audit, running both documented commands against the built image.
- **Fix:** the Dockerfile creates `data/generated` owned by the app user; `make run` mounts `DATA_DIR` read-only at `/app/judge-data` and points the pipeline at it (with Git Bash path conversion off).
- **Guard:** CI `run-budget` step "Judge data folder and synthetic cold changes run in the container".

## A-19 · The live adversary asserted a median direction the model does not guarantee
- **Date:** 5 Dec 2026
- **Tool:** Claude Code (Sonnet 5.5)
- **Wrong:** the adversary required the median spread to rise after a small burst of lower-priced prints, compared with the valuation taken before them. The median also reflects the bond turning fresh (days since trade 22 to 0), which can outweigh a 0.1% price move on a low-volatility bond. On an external dataset (set B) the 0.2% shift was rejected as an outlier, the 0.1% burst was used, and the median went 175.41 to 172.17 bp: `make adversary` failed on correct service behaviour. It passed on the committed sample only because the stimulus happened to be large enough. A second defect: on Windows `urllib` waits about 2 s per request to `localhost`, so the bond scan on a thin dataset took minutes.
- **Caught by:** the external-data robustness run (six datasets, each with the API checks and `make adversary`).
- **Fix:** a second, deeper burst on the same bond-day holds freshness fixed, and the median must rise between the two; the transport sends `localhost` to `127.0.0.1`. The same run found that a zero-byte CSV raised a raw pandas error instead of `DataContractError`; fixed in `_read`.
- **Guard:** `test_every_attack_is_answered_as_the_spec_requires`, `test_localhost_is_sent_to_the_ipv4_loopback`, `test_I16_a_zero_byte_file_names_the_file`; the adversary passes 16 of 16 on the sample and on external sets A to D.
