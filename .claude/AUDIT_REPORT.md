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
