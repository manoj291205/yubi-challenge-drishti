# Progress

Status: `[ ]` todo · `[~]` in progress · `[x]` done (tag pushed and verified) · `[-]` cut (stated limitation)

Clock check: compare against CLAUDE.md §6.1 at every session start.

## Claude track (main)
### Stage A · Engine → Gate 1
- [x] M0 skeleton · Thu 18:30–21:30 · `m0-skeleton`
- [x] M1 pricing core · Thu 21:30–02:00 · `m1-pricing-core`
- [x] M2 contract freeze · Fri 08:00–10:00 · `m2-contract` · **I1 10:00**
- [x] M3 synthetic market + data contract · Fri 10:00–13:30 · `m3-market`
- [x] M4 curve + PIT store · Fri 13:30–16:30 · `m4-curve-pit`
- [ ] CP1 Opus checkpoint · Fri 16:30–17:30
- [x] M5 baselines + features + model · Fri 17:30–21:30 · `m5-model`
- [x] M6 conformal + engine · Fri 21:30–02:00 · `m6-conformal`
- [ ] **Gate 1** (owner)

### Stage B · Proof + API → Gate 2

- [x] M7 backtest + stats + crisis · Sat 08:00–11:30 · `m7-backtest`
- [ ] CP2 Opus checkpoint · Sat 11:30–12:30
- [ ] M8 real API + live config + live feed · Sat 12:30–15:30 · `m8-api` · **I2 15:30**
- [ ] M9 invariants + stress + benchmarks · Sat 15:30–19:00 · `m9-invariants` · **must-haves complete**
- [ ] **Gate 2** (owner) + I3 merge `web` → `main`

### Stage C · Ship → Final gate

- [ ] M10 Docker+frontend, e2e · Sat 19:00–21:00 · `m10-integration` · **I3 19:00**
- [ ] M11 hardening + rehearsal · Sat 21:00–02:00 · `m11-hardening` (no new features)
- [ ] M12 docs + defense pack · Sun 07:30–10:00 · `m12-docs` · **I4 10:00**
- [ ] CP3 final audit + code freeze · Sun 10:00–11:00 · `v1.0-freeze`
- [ ] **Final gate** (owner)
- [ ] Submission commit + submit · by Sun 14:00 · `submission`

## Design (D0, parallel Claude session; `docs/design/`)
- [ ] tokens.md · [ ] 01 Home · [ ] 02 Bond · [ ] 03 Calibration · [ ] 04 Crisis · [ ] 05 Batch · [ ] Config panel
- [ ] Owner approved core pages (Fri 09:00) · [ ] Crisis + Config approved (Sat 09:00) · [ ] committed at M2

## Codex track (branch `web`; Codex updates `.codex/WEB_PROGRESS.md`, owner mirrors here)
- [ ] C0 scaffold · [ ] C1 component kit · [ ] C2 Bond Valuation + Home market card · [ ] C3 Calibration + Batch
- [ ] C4 Crisis Replay · [ ] C5 Live config panel · [ ] C6 live API · [ ] C7 Home proof tiles + guided tour + polish · [ ] C8 fixes / freeze

## Invariant tests (CLAUDE.md §3.15)
I1 [x] I2 [x] I3 [x] I4 [ ] I5 [ ] I6 [ ] I7 [ ] I8 [ ] I9 [ ] I10 [ ] I11 [ ] I12 [ ] I13 [ ] I14 [ ] I15 [ ] I16 [ ] I17 [ ] I18 [x] I19 [ ] I20 [ ] I21 [ ] I22 [ ]

## Cuts taken
(none)

## Latest numbers (filled from real runs only)
| Metric | Value | Source |
|---|---|---|
| `make run` cold seconds | — | CI time-run |
| Pipeline seconds | — | `/health` |
| 90% coverage (all) | — | artifacts/calibration.json |
| Worst cell gap | — | same |
| Crisis min rolling coverage split / tracker | — | artifacts/crisis.json |
| Median MAE vs B0 / B1 / B2 (bp) | — | artifacts/backtest.json |

## Log (one line per milestone: tag · tests · audit verdict · pipeline seconds)
- M0 · `m0-skeleton` · 29 tests, ruff + mypy strict clean, coverage 96% · Opus step audit: FAIL on first pass (config hash differed Windows vs Linux; fixed, logged A-5, plus non-blocking items), mandate-checker: only M-3 open (invariant tests start M1) · cold docker build + run 67 s, pipeline < 1 s
- M1 · `m1-pricing-core` · 93 tests (ruff, mypy strict clean, coverage 97.7%) · Opus step audit: FAIL then PASS (NaN solver price, coupon_freq validation, 10k benchmark; logged A-7) · mandate-checker: nothing open at M1 · solver 10k bonds 0.046 s vs scalar Decimal 26.6 s = 581x · pipeline < 1 s
- M2 · `m2-contract` · 136+ tests, ruff + mypy strict clean · Opus step audit: FAIL, FAIL (error shapes, fixture contradictions; logged A-8), then fixes verified by the new cross-fixture tests (third audit not re-run, the audit items are now tests) · mandate-checker: nothing due open · contract 1.0.0, additive owner-approved fields: BatchResponse.elapsed_ms, CrisisSummary.recovery_trades_split_observed
- M3 · `m3-market` · 206 tests, ruff + mypy strict clean, coverage 97% · Opus step audit: FAIL, FAIL, then fixes verified by new tests (dispersion/correlation checks that could not fail, contract holes, additive bp dynamics, validate-data crash on judge-style data; logged A-10) · mandate-checker: data/sample to be committed with this tag, I16 tests named, literals moved to config; Docker time-run not measured (daemon down) · generator 5-8 s (budget 15), pipeline load_data 0.14 s · full suite 3.4 min here under coverage on a loaded machine (CI is the reference)
- M4 · `m4-curve-pit` · 238 tests, ruff + mypy strict clean · CP1 Opus checkpoint: one blocking finding (expiring trade or quote crashed the run; fixed in the follow-up commit, A-11), rest non-blocking · I4 (on-grid recovery < 0.5 bp price error, DF in (0,1], deterministic) and I5 (strict ASOF equals merge_asof oracle, example and Hypothesis property, shuffle-invariant) pass · curves for 735 days 7.8 s, median fit RMSE 1.18 bp (max 2.43), 15,882 trade spreads 0 rejected, 8,503 eligible · pipeline about 11 s
- M5 · `m5-model` · 289 tests, ruff + mypy strict clean · quant-reviewer leakage audit: FAIL (float rounding in window_sum let other keys and future dates change the model by a bit; logged A-12; fixed, exact-equality tests added); owner-approved B-1: LightGBM rejects monotone constraints for quantiles, replaced by monotone rearrangement over rating notch · I5 (exact), I6, I7, I13 pass · holdout month Mar 2019: model MAE 31.5 bp vs B0 37.7, B1 58.3, B2 46.6 (smoke number, not asserted) · features 3.2 s, pipeline about 14 s
- M8 · `m8-api` · 392 tests pass (the 15 s generator timing test is load-sensitive), ruff + mypy strict clean, OpenAPI export identical to contracts · Opus step-auditor: FAIL (8 blocking: warm keys that did nothing, back-dated live prints, tracker counted twice per bond-day, rollback toggled, literals, dead code, unlogged rejection), fixed; re-audit found one more (summary endpoint 500 on tiny alpha), fixed · A-15, OQ-32 (six keys reclassified cold, owner to confirm) · live-contract tests are in `tests/integration/test_api_live.py` (not `test_contract_live.py`) · hot config apply ~1.8 s and live ingest 2-3 s per eligible trade on a loaded machine, above the 1 s target; M9 to re-time idle and incrementalise `_add_eligible` if it limits the adversary burst
- M9 · `m9-invariants` · full suite green + `make stress` (10x bonds: 13,915 bonds, 191 s pipeline, shipped coverage 0.915) + `make bench` · I1-I22 all have named tests; I17 (same-ISIN and duplicate concurrency) and I21 (hypothesis property) strengthened · OOS test (seed 7, later and milder IL&FS shock, 250 issuers) passes unretuned · adversary agent (`make adversary`, 16 checks incl. median/band-edge move, tracker once per bond-day, replay, 409) · load benchmark 0 errors · single valuation p50 165 ms / p99 199 ms via the test client (CI guard 500 ms; our own 50 ms example in CLAUDE.md, not a PDF requirement, is above the measured value: LightGBM predicts at every rating notch and fan horizon), alpha apply ~1.0 s and preview ~1.03 s (our own < 1 s goal, not a PDF requirement, is proven for the engine rebuild in test_engine) · concurrent readers under adversary load get ~5 req/s (ingest takes 2-3 s of GIL per eligible trade) · `test_live_feed.py` of the spec is `test_api_live.py` · Opus step-audit FAIL (6 blocking: adversary assertions, literals, vacuous guard test, benchmark status checks, bench marker, cache guard) fixed · A-16
- M10 · `m10-integration` · 419 tests pass (6 min 44 s, coverage gate met), ruff + mypy strict clean · web merged into main (I3, a19e1fe) after web-c6 PASS; npm lint/typecheck/test (83)/build pass on main · Dockerfile gains a digest-pinned node web stage and copies only src/valuation + the built dist; Makefile `web` target; CI gains a web job, a frontend build before pytest and a container-serves-UI check · `tests/integration/test_e2e.py` (7) · Opus step-audit PASS (3 non-blocking notes applied) · NOT VERIFIED: the image build and the cold `make time-run` < 180 s (no Docker daemon on this machine; the CI run-budget job is the first real measurement), and the UI click-through and guided tour in a container
- M11 · `m11-hardening` · 419 tests pass in 5 min 41 s on an idle machine, ruff + mypy strict clean · three constants moved to config (due-date rule, crisis tail percentile, explanation count), one shared pipeline fixture for integration and benchmark tests · idle-machine measurements (not PDF targets): single valuation p50 123 ms, p99 195 ms [155, 234]; alpha apply 783 ms, preview 737 ms; batch 1,494 bonds/s; readers plus adversary 6.6 req/s, p99 1.4 s, 0 errors, 16/16 adversary checks; 10x stress test 94 s on the idle machine (13,915 bonds, coverage 0.915); container run after the commit: pipeline 18 s, cold build plus run 228 s with a first image pull, API and UI served; it found the missing libgomp1 (A-17, fixed); demo rehearsals not run
- M12 · `m12-docs` · README, FAILURE_MODES, CONSTRAINT_PLAYBOOK, DEFENSE_PACK, SUBMISSION draft (785 words) · docs-checker (haiku) FAIL on first pass, fixed (bond count, unsourced 43 vs 160, stale lines, Docker prerequisite) · web-c9, web-c10, web-c11 audited PASS · I4: web-c11 (3c755ed) merged into main on the owner's word; ruff, mypy, openapi, npm lint/typecheck/test (102)/build pass, 419 backend tests pass (5 min 52 s), container serves UI and API (pipeline 14 s, warm-cache run 36 s)

## Gate reports
(append each §7 gate report summary)
- M6 · `m6-conformal` · 335 tests pass (the 15 s generator timing test fails only while another heavy process loads the CPU), ruff + mypy strict clean · Opus step-auditor: FAIL then fixed (fan ignored an insufficient main band; I12 bound loosened to 2 eta; mis-named float-rank test; logged A-13) · I8 (unmerged cells, tracker off), I9, I12, I15 pass · holdout month Mar 2019: coverage 0.904 at the 90% target, mean width 138 bp, model MAE 32.5 bp vs B0 37.7, B1 58.3, B2 46.6 (smoke) · pipeline about 19 s
- M7 · `m7-backtest` · 363 tests pass (the 15 s generator timing test is load-sensitive and passes alone), ruff + mypy strict clean · Opus CP2 (quant): formulas and leakage verified, one hand-recomputed coverage and LR matched; found A-14 (I11 unions were the cells) and blocker B-2, resolved by owner-approved changes (learned anchor weight, tracker carried across refits) · 17 monthly refits, 4614 out-of-sample rows: shipped-band coverage 0.902 (Kupiec p=0.68, Christoffersen cc p=0.50), no cell or union under-covered, static split band 0.873; model MAE 28.0 bp vs B0 28.7 (DM p=0.010), B1 46.4, B2 48.0 · crisis: minimum rolling coverage static 0.60 vs tracker 0.76; recovery: tracker quantile 178 trades observed (11 predicted, a lower bound), static band's rolling coverage 94 (see OQ-31) · pipeline about 25 s
- Post-M12 robustness fix (`v1.3-freeze`) · external-data run on six datasets: pipeline, API checks and live trades pass on all; adversary failed on two sets (brittle median-direction check; Windows localhost delay) and an empty CSV raised a raw pandas error; fixed, logged A-19 · 424 tests pass (4 min 7 s), ruff + mypy strict clean, adversary 16/16 on the sample and sets A to D
