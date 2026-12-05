Problem Number & Title: Problem 2 – Illiquid Asset Valuation & Uncertainty Calibration
Candidate Name: Manojkumar Ashokkumar
Institution & Roll Identifier: Vellore Institute of Technology | 23BKT0135
GitHub Repository Link: https://github.com/manoj291205/yubi-challenge-drishti
Target Commit Hash: c94d596892cb2128f00358717ca157dfae9ea680 (content commit, tagged submission-content)

## 1. Problem Definition

Indian corporate bonds trade rarely, so the last print is stale and today's price is a matrix lookup with no error bar. Drishti returns a point price and a calibrated (1 − α) interval in spread, yield and price for fixed-coupon bonds, with coverage proven per rating and staleness cell, and an action tier (Auto, Review, Challenge). Data is synthetic, calibrated to published Indian numbers; real files use the same data contract.

## 2. Solution Approach with usecase

An analyst opens a stale NBFC bond and sees a price, a band widening with staleness, the drivers and a tier with its reason. Pasting a platform quote gives rich, cheap or inside, with the gap in bp. A risk officer changes α in a panel, previews the effect and rolls back.

Trade-offs: predict the residual to an anchor (last spread plus a learned share of the sector × rating index move), since trees cannot extrapolate; calibrate per cell, since a pooled band hides stale-bond under-coverage; add an online tracker, since a fixed band fails after a shock.

## 3. User Interface Design

React app in the same container: Home (proof tiles, guided tour), Bond Valuation (fan chart, quote checker), Calibration Lab, Crisis Replay, Batch Valuation and a Live config panel over any page.

## 4. System Architecture & Technical Approach

Validated data → separable Nelson-Siegel G-sec curve per day (linear betas over a τ grid, no local minima) → z-spread per eligible trade (vectorised safeguarded Newton, Decimal at the boundary, exact-integer Act/Act-SEBI) → DuckDB point-in-time store, strict `<` joins → LightGBM quantiles 10/50/90, monotone in rating notch → conformal quantile regression, each tail at α/2, per rating × staleness cell → online tracker `q ← q + η(err − α/2)` → exact price band (price falls strictly with spread).

An AST test enforces four layers. State is an immutable snapshot swapped under one lock. Config is typed, hashed, classed hot, warm or cold.

## 5. Invariants, Concurrency & Edge Conditions

Twenty-two named invariants are tested, including: price/yield round trip below 1e-8; no feature uses data dated on or after the valuation date; a worse rating never lowers the median; 95% band ⊇ 90% band; tracker error bound; concurrent ingests equal sequential, duplicates idempotent, out-of-order rejected. Edge tests cover leap years, holiday cash flows, stubs, zero coupon and insufficient cells (no band, never a fabricated one).

Opposing agents: a live adversary (off-market and sub-lot prints, duplicates, stale timestamps, bursts) passed 16 of 16 checks; an out-of-sample run changes seed, size and shock, nothing retuned; a 10× stress run keeps the invariants. 419 tests pass.

## 6. Empirical Benchmarks & Performance Metrics

Environment: i7-13650HX, 32 GB, Windows 11, Python 3.12, seed 20261204; synthetic 1,877 bonds, 2017–2019, monthly refits. All values are measurements.

- Coverage at 90%: 0.902 on 4,614 trades (95% CI 0.893–0.910); at 80/95%: 0.797/0.948. Kupiec p = 0.68; Christoffersen conditional p = 0.50. Static band: 0.873.
- Median MAE (bp): model 28.0, last trade 28.7, matrix 46.4, waterfall 48.0; Diebold-Mariano p = 0.010, <0.0001, <0.0001.
- IL&FS replay, minimum 50-trade rolling coverage: 0.60 static, 0.76 tracker.
- Valuation p50 123 ms, p99 195 ms (CI 155–234); α switch 783 ms; batch 1,494 bonds/s; 8 readers plus adversary 6.6 req/s, p99 1.4 s, 0 errors; solver ≈600× scalar Decimal.
- Pipeline ≈15 s in the container; 10× universe (13,915 bonds) 89 s, coverage 0.915.

## 7. Trade-Off Analysis & Scalability Limits

The tracker lifts the coverage floor but recovers no faster: its quantile needed 178 trades to reach the post-shock level at 90%, the static band's rolling coverage 94. Conformal validity assumes exchangeability.

At 10× the limits are monthly refits, point-in-time joins and the single in-memory snapshot; a live eligible trade takes 2–3 s. Remedy: incremental refits, partitioned Parquet, shared snapshot store. Also: synthetic data, fixed-coupon bullets only.

## 8. AI Assistance Audit Log

Tools: Claude Code (Opus 5.5 audits, Sonnet 5.5 coding, Haiku 5.5 checks); OpenAI Codex (frontend). Eighteen backend defects are in `docs/AI_AUDIT_LOG.md`, Codex's in `.codex/AI_BUGS.md`. Examples:

- A-1: the AI claimed FBIL fits Nelson-Siegel-Svensson; its methodology says cubic spline. Design and docs corrected.
- A-10: stylized-fact checks that could not fail; a plain Poisson market passed. Found by an Opus audit; tests now fail on wrong markets.
- A-12: a global running total let later-dated rows shift past features (≈1e-13 bp). Found by the Opus leakage audit; fixed with per-key sums and exact-equality tests.
- A-17: the container lacked the OpenMP runtime, so LightGBM failed to load; found by the first real Docker run.
