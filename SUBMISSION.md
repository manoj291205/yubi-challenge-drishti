Problem Number & Title: Problem 2 – Illiquid Asset Valuation & Uncertainty Calibration
Candidate Name: Manojkumar Ashokkumar
Institution & Roll Identifier: Vellore Institute of Technology | 23BKT0135
GitHub Repository Link: https://github.com/manoj291205/yubi-challenge-drishti
Target Commit Hash: 6f740bb1c076a951c35b7def12bb93d0f79647e4 (tag submission-v5-content)

## 1. Problem Definition

Indian corporate bonds trade rarely, so the last print is stale and today's price is a matrix lookup with no error bar. Drishti returns a point price and a calibrated (1 − α) interval in spread, yield and price for fixed-coupon bonds, plus an action tier (Auto, Review, Challenge). Synthetic data, calibrated to Indian numbers; real files use the same contract.

What sets it apart: coverage proven per rating × staleness cell against the next real trade; it beats three baselines, AMFI/CRISIL waterfall included; an online tracker lifts the crisis coverage floor from 0.58 to 0.74; α changes live without retraining.

## 2. Solution Approach with usecase

An analyst opens a stale NBFC bond and sees a price, a band widening with staleness, the drivers and a tier with its reason. Pasting a platform quote gives rich, cheap or inside, with the gap in bp. A risk officer changes α in a panel, previews it and rolls back.

Trade-offs: predict the residual to an anchor (last spread plus a learned share of the sector × rating index move), since trees cannot extrapolate; calibrate per cell, since a pooled band hides stale-bond under-coverage; add an online tracker, since a fixed band fails after a shock.

## 3. User Interface Design

React app, same container: Home (proof tiles, guided tour), Bond Valuation (fan chart, quote checker), Calibration Lab, Crisis Replay, Batch Valuation and a Live config panel over any page.

## 4. System Architecture & Technical Approach

Validated data → separable Nelson-Siegel G-sec curve per day (linear betas over a τ grid, no local minima) → z-spread per eligible trade (vectorised safeguarded Newton, Decimal at the boundary, exact-integer Act/Act-SEBI) → DuckDB point-in-time store, strict `<` joins → LightGBM quantiles 10/50/90, monotone in rating notch → conformal quantile regression, each tail at α/2, per rating × staleness cell → online tracker `q ← q + η(err − α/2)` → exact price band (price falls strictly with spread).

An AST test enforces four layers. State is an immutable snapshot swapped under one lock. Config is typed, hashed, classed hot, warm or cold.

## 5. Invariants, Concurrency & Edge Conditions

Twenty-two invariants are tested, including: price/yield round trip below 1e-8; no feature uses data dated on or after the valuation date; a worse rating never lowers the median; 95% band ⊇ 90% band; tracker error bound; concurrent ingests equal sequential, duplicates idempotent, out-of-order rejected. Edge tests cover leap years, holiday cash flows, stubs, zero coupon and insufficient cells (no band, never a fabricated one).

Opposing agents: a live adversary (off-market and sub-lot prints, duplicates, stale timestamps, bursts) passed 16 of 16 checks; an out-of-sample run changes seed, size and shock, nothing retuned; a 10× stress run keeps the invariants. 424 tests pass.

## 6. Empirical Benchmarks & Performance Metrics

Environment: accuracy numbers from the Linux container (python:3.12-slim, seed 20261204); timings on an i7-13650HX, 32 GB, Windows 11. Synthetic 1,877 bonds, 2017–2019, monthly refits.

- Coverage at 90%: 0.902 on 4,614 trades (95% CI 0.893–0.911); at 80/95%: 0.797/0.948. Kupiec p = 0.61; Christoffersen conditional p = 0.88. Static band: 0.873.
- Median MAE (bp): model 28.1, last trade 28.7, matrix 46.4, waterfall 48.0; Diebold-Mariano p = 0.014, <0.0001, <0.0001.
- IL&FS replay, minimum 50-trade rolling coverage: 0.58 static, 0.74 tracker.
- Valuation p50 123 ms, p99 195 ms (CI 155–234); α switch 783 ms; batch 1,494 bonds/s; 8 readers plus adversary 6.6 req/s, p99 1.4 s, 0 errors; solver ≈600× scalar Decimal.
- Pipeline ≈15 s in the container; 10× universe (13,915 bonds) 89 s, coverage 0.915.

## 7. Trade-Off Analysis & Scalability Limits

The tracker lifts the coverage floor but recovers no faster: its quantile needed 148 trades to reach the post-shock level at 90%, the static band's rolling coverage 94.

At 10× the limits are monthly refits, point-in-time joins and the in-memory snapshot; a live eligible trade took 2–3 s when loaded. Remedy: incremental refits, partitioned Parquet, shared snapshot store. Also: synthetic data, fixed-coupon bullets.

## 8. AI Assistance Audit Log

Tools: Claude Code (Opus 5.5 audits, Sonnet 5.5 coding, Haiku 5.5 checks); OpenAI Codex (frontend). Nineteen backend defects are in `docs/AI_AUDIT_LOG.md`, Codex's in `docs/FRONTEND_AI_BUGS.md`. Examples:

- A-1: the AI claimed FBIL fits Nelson-Siegel-Svensson; its methodology says cubic spline. Corrected.
- A-10: stylized-fact checks that could not fail; a plain Poisson market passed. Caught by an Opus audit; tests now fail on wrong markets.
- A-12: a global running total let later-dated rows shift past features (≈1e-13 bp). Found by the Opus leakage audit; fixed with per-key sums and exact-equality tests.
