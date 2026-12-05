# Pre-submission audit · 5 Dec 2026, on `origin/main` 63f9c1e (= tag `submission`) · verdict FAIL (2 owner items)

Update (later 5 Dec): blocking item 2 was resolved by e1d6131 (web-c13 merged), and the minor UI items by web-c14 (see WEB_AUDIT). Note that the pushed tags `v1.0-freeze`, `submission-content` and `submission` were moved to e1d6131 / 11387d0 / b5a5a51 after this audit; the new freeze uses new tag names (v1.1-freeze, submission-v2-content, submission-v2). Item 1 (repo private) stays with the owner.

Read-only. Fresh clone of origin/main in a scratch dir; Docker 29.9 on the owner's i7-13650HX; GitHub Actions run 47504824134 at the same SHA.

## 1 Tests
- CI at 63f9c1e: `uv lock --check`, ruff, mypy strict ✓; **419 passed**, coverage **96.8%**; web **104 passed**; `run-budget` cold build + pipeline **141 s**.
- Local clone: `uv lock --check` ✓, `make lint` ✓, `make openapi` no diff ✓. `make stress` 1 passed (10× universe, 106 s). `make bench` 4 passed: valuation p50 130.6 / p99 192.7 ms, α apply 469 ms, batch 1,837 bonds/s, 8 readers + adversary 6.5 req/s, p99 1.37 s, **0 errors**. These reproduce the committed BENCHMARKS.md within noise.
- `make adversary` against the container: **16/16** checks ok (ineligible prints change nothing, duplicates idempotent, out-of-order 409, burst moves band and tracker, API stays up).
- I1–I22: every invariant has named tests (`tests/invariants/*`, `unit/test_conformal.py` I8/I9/I12/I15, `unit/test_engine.py` I9/I10/I15/I20/I22, `unit/test_curve.py` I4, `unit/test_market_schema.py` I16, `integration/test_api_live.py` I14/I17/I18/I21); all green in CI.

## 2 Docker (M-1)
CI 141 s < 180 ✓. Here, fully cold (`--no-cache`, builder pruned): build 186 s + pipeline 19 s = **205 s**, dominated by npm/uv downloads. PDF timing passes on CI; a slow judge network is the remaining risk (README already gives the `docker run` fallback). Serving: `/v1/health` 200, all 5 routes and a deep link 200, `/v1/nope` 404 JSON.

## 3 Website (live on the container, 1366×768; Bond and Home also 1920×1080)
Every number checked equals the API response:
- **Home:** 90.2% of 4,614 (`overall` 0.90225), 3 of 3 DM incl. AMFI p < 0.001, crisis 148 / 94 / ≈10; heatmap and 13 of 1,401 traded.
- **Bond:** waterfall sums (251 − 65 + 63 = 249). Quote checker, price mode: rich 20 bp, inside, cheap 41 bp; YTM mode the same verdicts; "Enter a positive quote." Search via "/", deep link, unknown ISIN, never-traded bond and "Page not found" all OK. `no_band` cannot be shown live: no bond is insufficient at α 0.1; fixture tests cover it.
- **Calibration:** KPIs, CI 89.3–91.1, MAE 28.1 / 28.7 / 46.4 / 48.0, Kupiec 0.6086, Christoffersen 0.9876, DM p-values; slider preview 95% → 94.8% / 192 bp with the hash unchanged.
- **Live config:** apply 95% in 537 ms (7ae1aa7ec192 → 807636005f95); Home, Bond (91.67–99.56), Calibration and Crisis all updated; rollback restored the hash (history initial/apply/rollback). Cold field returns 409 with its `make run` command; invalid α and unknown key return 422.
- **Crisis:** play, 4×, scrubber, end state 43 / ≈3.2 / 160, floors 80.0% vs 78.0% at 95%. The pane was hidden, so fps was not measurable (Codex measured 60.3).
- **Batch:** bad rows flagged by line; CSV upload; NAV ₹0.57 Cr, range ₹0.55–0.59 Cr, unknown ISIN left out; Export CSV content matches; stale → Revalue → 95% interval.
- **Tour:** 1→9, rich quote 3 bp, apply at step 5, Finish → "Undo the 95% change" restores the hash; `?tour=5` restores; Esc clears it.
- Console: no errors except the expected 404s for the unknown ISIN.

## 4 PDF compliance
M-1 ✓ (CI 141 s; risk noted). M-2 ✓ (lock check, digests, `npm ci`). M-3 ✓ (22 invariants). M-4 ✓ (OOS, stress, live adversary; no lookup tables in the model). M-5: tags are in place; `git diff v1.0-freeze submission` = README, SUBMISSION, DEFENSE_PACK only ✓. M-6 ✓ (root files). M-7 ✓: header + 8 sections in order, **798 words** (2 to spare), §8 has real bugs (A-1, A-10, A-12, A-17). T→U diff is the one SUBMISSION line ✓. SUBMISSION numbers match the container run (0.902, 0.58/0.74, 148/94).

## 5 Problem 2 ("price non-actively traded fixed-income instruments, outputting point estimates accompanied by rigorous, mathematically sound confidence metrics")
- **Point estimate:** clean price, yield and spread per bond (`/bonds/{isin}/valuation`; Bond page) ✓
- **Confidence metrics:** split-conformal CQR interval per rating × staleness cell, coverage 0.902 at 90% with Clopper–Pearson CI, Kupiec/Christoffersen pass, per-cell table 0 of 16 failing, nesting I9 ✓
- **Backtested against later trades:** walk-forward against the next eligible trade, DM beats B0/B1/B2 ✓
- **Calibration per liquidity bucket:** Mondrian staleness cells ✓
- **Stress/crisis:** IL&FS replay, 10× stress ✓. Shown honestly: the tracker raises the floor (0.74 vs 0.58) but does not recover faster (148 vs 94).
- **Live constraints:** hot/warm/cold config with preview/apply/rollback ✓
- **Gap:** data is synthetic only (stated; `DATA_DIR` accepts real files).

## Blocking (owner, before handing in the SHA)
1. **The GitHub repo is PRIVATE** (`gh repo view` → `"visibility":"PRIVATE"`). The PDF needs it public or readable by the reviewer handles. Make it public, or confirm the coordinator's handles have access.
2. **`web` is not fully merged** (CLAUDE §0.1.9 check 1 fails): `origin/web` 6a5d8b7 contains 167ff4f + 6a5d8b7 (web-c13, audited PASS), which are not in `main`/`submission`. The submitted UI therefore lacks: the no-shock empty state (with judge `DATA_DIR` data lacking the 2018 shock, `/crisis` and the Home tile show an error panel), the synthetic-data note on Home, the tile wording that separates quantile adaptation from coverage recovery, `crisis.recovery_tol` read from config, and Batch staleness on focus. Choose one: (a) merge `web` → `main`, wait for green CI, then cut new freeze/submission tags (new names; never move pushed tags) and update the SUBMISSION hash; or (b) keep `submission` and record that `web` after web-c12 is intentionally unmerged. (a) is recommended: the deadline is Sun 17:00 and the change is `src/web` only.

## Non-blocking
- Home crisis tile on 63f9c1e: "148 trades · Recovery after the shock. Fixed range: 94 trades" puts the tracker's quantile-adaptation count next to the fixed range's coverage-recovery count as if they were one measure (fixed in web-c13).
- Crisis end frame: the headline says "recovers to within 2 percentage points" while the tile shows 88.0% at a 95% target (later rolling coverage dipped again). Consider "returned to within 2 pp on <date>".
- Status bar after a rollback reads "7ae1aa7ec192 (applied 807636005f95)"; its accessible name is "Config (applied )".
- `?tour=5` restores the step but does not reopen the drawer.
- Tiers skew to Challenge (Auto ≈ 1.1%; 11 of 12 sample bonds Challenge); have the defense answer ready.
- SUBMISSION says "1,877 bonds" while Home says "of 1,401 bonds" (outstanding at 31 Dec 2019). Both are right, but a judge may ask.
- Local `main` has the unpushed docs commit bd42b33 (web-c13 audit). It is not needed for submission.

## Numbers for SUBMISSION (all already match)
Coverage 0.902 (CI 0.893–0.911) on 4,614; MAE 28.1 vs 28.7/46.4/48.0; floors 0.58/0.74; recovery 148 (tracker quantile) vs 94 (static coverage); CI run 141 s; pipeline ≈15 s; bench p99 ≈193 ms, batch ≈1,500–1,800 bonds/s, load 0 errors.

Verdict: the code, tests, site and PDF mandates pass. Two owner items (repo visibility, unmerged web-c13) block a clean hand-in.

---

# CP3 final audit (Opus) · 4 Dec 2026, on `main` aebe494 plus the fixes below

Evidence is from runs made during this audit on the owner's machine (i7-13650HX, Windows 11, Docker 29.9) and from GitHub Actions run 47393140458 (`ubuntu-latest`, commit df2d650).

## B1 PDF mandates
| Item | Verdict | Evidence |
|---|---|---|
| One command < 180 s | PASS (CI), risk noted | CI `run-budget`: cold build + pipeline **139 s** (pipeline 32.5 s), container serves `/`, `/crisis`, `/v1/health`, `/v1/model/info`. Here: 228 s with a first image pull (M11). Margin is 41 s; a slow network on the judge machine is the main risk. Guided tour click-through not re-run in this audit (M12 container served UI). |
| Raw docker fallback | PASS | Same commands as CI `run-budget`; README documents them. |
| Pinning | PASS (one note) | `uv lock --check` clean; all deps `==`; node, python and uv images by `@sha256`; `package-lock.json` + `npm ci`. Note: `apt-get install libgomp1` is not version-pinned (non-blocking). Manifest-metrics comparison is degenerate because the manifest has no metrics; I13 (byte-identical artifacts) covers reproducibility. |
| Invariant tests I1–I22 | PASS | Each has a named `test_I<n>_*`; `make test`: **419 passed, 5 deselected, 349 s, coverage 96.8%**. CI python job green on df2d650. |
| No hardcoding / OOS / stress / live / adversary / load / DATA_DIR | PASS after fix | Literal grep of `src/valuation`: only HTTP codes, validator bounds, 0/0.5/1 maths, unit constants; no price or spread lookup tables. OOS, live-feed, adversarial-feed tests pass in the suite; stress 89 s (benchmarks.json); load 0 errors. **`DATA_DIR=path make run` was broken (FIX 2)**; now verified: a hand-trimmed folder (11,117 trades, path with a space) is the data the container loads. |
| Layout | PASS | Root has README.md, SUBMISSION.md, Dockerfile, src/, tests/; all code under `src/`. |
| Freeze plan | OPEN (owner) | No `v1.0-freeze`, `submission-content`, `submission` tags yet (not created by this audit, as instructed). |
| Repo public | **FAIL (owner)** | `gh repo view` → `"visibility":"PRIVATE"`. Must be public (or reviewer access granted) by Sun 14:00. |
| Repo shape | PASS | Name `yubi-challenge-drishti`; remote branches only `main`, `web`; `git merge-base --is-ancestor origin/web origin/main` succeeds; tags m0…m12 and web-c0…web-c11 present; no tracked artifacts/, data/generated, node_modules, dist, .env (only `.env.example`). |

## B2 SUBMISSION.md
| Item | Verdict | Evidence |
|---|---|---|
| ≤ 800 words | PASS now, **at risk** | `wc -w` 785 with name, roll and hash blank. The header fill must add ≤ 15 words; trim §5/§7 if the hash line uses the long "(the following commit … adds only this line)" form. |
| Header | OPEN (owner) | Name, "VIT \| roll", hash blank. |
| Sections 1–8 in order | PASS | Titles and order match the template. |
| §6 numbers trace to artifacts | PASS | coverage 0.902 (4161/4614, CP 0.893–0.910), 0.797/0.948, Kupiec p 0.68, Christoffersen cc p 0.50, static 0.873, MAE 28.0/28.7/46.4/48.0, DM p 0.010 / <1e-38 ×2, crisis 0.60/0.76, latency/α/batch/load from `artifacts/benchmarks.json`, solver 588× (`bench_pricing.json`), stress 13,915 bonds 89 s 0.915. "Pipeline ≈17 s in the container": measured 13.6–17.3 s here, 32.5 s on CI. |
| §4 runtime primitives vs workload, §5 latency bound, §6 cold-run time, §7 10× timings | Weak (non-blocking) | §5 does not state the latency guard (p99 < 500 ms) as an invariant; §6 omits the 139 s cold run; §7 names bottlenecks but not their stage seconds. Owner may add if words allow. |
| §8 | PASS | Tools named; A-1, A-10, A-12, A-17 real; count updated to eighteen (A-18 below). |

## B3 Correctness
| Item | Verdict | Evidence |
|---|---|---|
| §3 fidelity (CP1/CP2 closed) | PASS | B-1, B-2 RESOLVED with owner approval; A-1…A-17 fixed with guards. |
| Coverage within CP bounds | PASS | `calibration.json`: 0 of 16 cells and 0 of 8 unions under target on the shipped band; static band failures reported honestly (11) in BENCHMARKS and FAILURE_MODES. |
| Insufficient evidence | PASS | I15 tests. |
| Errors `{code,message,detail}` | PASS | `routes.py` handlers for 404/409/422/500/503; contract tests. |

## B4 Engineering
| Item | Verdict | Evidence |
|---|---|---|
| CI green | PASS | Run 47393140458 all jobs green; the run for aebe494 was in progress at audit time — owner to confirm green on the frozen SHA. |
| Lint / types / OpenAPI | PASS | `make lint`: ruff clean, mypy strict 34 files clean; `make openapi` leaves `contracts/openapi.yaml` unchanged. |
| Architecture test | PASS | In suite. |
| Observability | PASS | JSON `stage`/`pipeline_done` lines with config_hash seen in every container run. |
| ADRs, FAILURE_MODES, CONSTRAINT_PLAYBOOK | PASS after doc fix | 6 ADRs. ADR 0001 said the curve RMSE is in the manifest; it is in the `curves` stage log (fixed). |
| I13 reproducibility | PASS | In suite. |

## B5 Quant
PASS. Benchmarks with environment in BENCHMARKS.md; DM vs B0/B1/B2, Kupiec, Christoffersen, CP present; crisis numbers from `crisis.json` (0.60 / 0.76, recovery 178 observed vs 11 predicted, static 94) and stated honestly.

## B6 Live defense
| Item | Verdict | Evidence |
|---|---|---|
| Playbook change 3 "make the crisis worse" | **was FAIL, fixed (FIX 1)** | Container user could not create `/app/data/generated`. After the fix: `make run YUBI__data__source=synthetic YUBI__scenarios__ilfs__nbfc_mult=3.0 YUBI__scenarios__ilfs__ramp_days=20 YUBI__runtime__serve=false` → pipeline 17.3 s. |
| Changes 1, 2, 5 (hot, panel) | Not re-timed in this audit | Classes verified from config (`alpha`, `tracker.*`, `tiers.*` hot; `min_lot_cr`, `rating_buckets` cold). |
| Change 4 lot size | PASS by mechanism | Same `make run YUBI__...` path as change 3. |
| Rehearsal | OPEN (owner) | M11 notes "demo rehearsals not run". |

## Judged items
- (a) **manifest.json** has only as_of, config_hash, pipeline_seconds, seed. Non-blocking: data SHA-256, library versions and metrics are served by `/v1/model/info` from the snapshot; no doc claims they are in the file (ADR 0001 wording fixed). Not a PDF requirement.
- (b) **config history in memory only.** Non-blocking: §3.12 deviation, already stated in FAILURE_MODES; preview/apply/rollback/history work and I18 passes.
- (c) **latency / α-apply vs self-set targets** (p99 195 ms vs the 50 ms example; α apply 783 ms vs < 1 s; live ingest 2–3 s). Non-blocking: not PDF mandates; measured and stated honestly; CI guard is 500 ms.
- (d) **M-1 risk.** CI cold build + run 139 s < 180 s (confirmed, not "never run"). Risk: first image pull on a slow network (228 s seen here). Owner: confirm `run-budget` green on the freeze SHA and keep the CI number in README/DEFENSE_PACK (done).
- (e) SUBMISSION numbers all trace (above). DEFENSE_PACK solver row (0.044 s vs 26.2 s) did not match any artifact → 0.047 vs 27.4 s, 590×; its "228 s" row now also gives CI 139 s. README now states the CI time and how to mount own data without `make`.
- (f) Literals: clean (see B1).
- (g) Pinning: PASS (apt package version unpinned, note).
- (h) Repo shape: PASS except visibility (PRIVATE).

## Fixes made
1. `Dockerfile`: create `/app/data/generated` owned by the app user (synthetic mode in the container).
2. `Makefile run`: mount `DATA_DIR` read-only at `/app/judge-data`; `MSYS_NO_PATHCONV=1` and `pwd -W` so it also works from Git Bash.
3. CI `run-budget`: new step running `make run DATA_DIR=data/sample` and a 30-issuer synthetic container run.
4. Docs: README, DEFENSE_PACK, ADR 0001, SUBMISSION §8 count, AI_AUDIT_LOG A-18.

## Verdict
Engineering and correctness: safe to freeze after the fixes above. Not yet submittable.

NOT SAFE — needs owner:
- Make the repo public (`gh repo edit manoj291205/yubi-challenge-drishti --visibility public --accept-visibility-change-consequences`) or grant reviewer access.
- Confirm CI green (incl. the new step) on the pushed fix commit, then tag `v1.0-freeze` on it.
- Fill SUBMISSION header (name, VIT | roll, hash) within 800 words; T/U commits and tags per CLAUDE.md §6.2.
- Rehearse the demo and the five live changes on the frozen commit.
