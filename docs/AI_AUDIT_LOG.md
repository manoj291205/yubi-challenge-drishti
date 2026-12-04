# AI assistance audit log (feeds SUBMISSION.md §8)

Tools used: Claude Code (Opus 5.5 for planning, checkpoints and math audits; Sonnet 5.5 for coding; Haiku 5.5 for test/mandate/doc checks) and OpenAI Codex (frontend). Codex's own entries are in `.codex/AI_BUGS.md`.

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
