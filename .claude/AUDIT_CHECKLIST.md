# Audit checklist

Check every item against **real output**: test runs, artifacts, `git log`, a fresh clone. Never check against claims in PROGRESS.md.

## Part A — Per-step audit (each milestone; `step-auditor`)
- [ ] A1 The diff implements only this milestone's tasks; nothing speculative.
- [ ] A2 Formulas and defaults match CLAUDE.md §3 (cite the section per function), and the module's structure matches its `docs/PSEUDOCODE.md` section (same functions, order of operations and edge cases); any deviation is justified in the commit message. Every ⚠ DECISION it relies on is approved in PSEUDOCODE §Z.
- [ ] A3 Tests: unit + edge case + named invariant(s) for this milestone exist, pass, and would fail on a plausible bug (no tautologies).
- [ ] A4 No look-ahead: no data dated ≥ the valuation/target date; `truth.parquet` is used only by generator tests.
- [ ] A5 No hardcoded tunables in `src/valuation/`; every new tunable is in `config/default.yaml` and its Pydantic model with validation.
- [ ] A6 New deps are pinned `==` and in `uv.lock`; no unpinned image.
- [ ] A7 No dead code, placeholders, commented-out code, redundant comments or unused params.
- [ ] A8 Inputs are validated; failures are loud and specific; no bare `except`.
- [ ] A9 `make run` (or `make pipeline` before M10) still passes; seconds recorded.
- [ ] A10 Any AI-introduced bug found is logged in `docs/AI_AUDIT_LOG.md`.
- [ ] A11 The rubric pillar and its evidence are stated in the §7 report.
- [ ] A12 Layers and purity (CLAUDE.md §4):
  - `tests/unit/test_architecture.py` covers every new module and passes;
  - no core function does I/O, reads the clock, keeps module-level mutable state or logs;
  - randomness comes only from an explicit seeded generator argument.
- [ ] A13 Logging: new runtime events (stages, config changes, ingests, errors) emit one JSON log line with `event` + `config_hash`; no `print`; no secret or full data row in any log; errors are logged once at the boundary.

- [ ] A14 Looks hand-written (CLAUDE.md §0.2): domain names, no step-narrating comments, no emoji, no blanket try/except, no pass-through layers, consistent style, real commit messages. The diff touches no `src/web/**` or `.codex/**`.

## Part B — Final audit (CP3, Sun 10:00; `opus-checkpoint` → `.claude/AUDIT_REPORT.md`)

### B1 PDF mandates (instant-fail items)
- [ ] One command: a fresh clone into a temp dir, then `make run`. Cold build + pipeline < 180 s, server at `:8000`, all 5 pages and the Live config panel load, and the guided tour runs. Record the seconds and the machine.
- [ ] The raw fallback `docker build -t yubi-p2 . && docker run --rm -p 8000:8000 yubi-p2` works.
- [ ] Pinning:
  - `uv lock --check`;
  - all `==`;
  - images pinned by `@sha256`;
  - `npm ci` with exact versions;
  - two builds of the same commit produce identical `artifacts/manifest.json` metrics.
- [ ] Invariant tests: I1–I22 each exist by name and pass in CI on the frozen commit.
- [ ] No hardcoding or overfitting:
  - the hardcoding grep is clean;
  - the OOS test passes (different seed + scenario, no retune);
  - `make stress` passes;
  - `POST /v1/trades` live feed test passes;
  - `make adversary` against the running Docker build: junk prints move no band, duplicates are idempotent, out-of-order returns 409, zero 5xx;
  - the dynamic-load benchmark shows zero errors;
  - the `DATA_DIR` path with a hand-made dataset works.
- [ ] Layout: root has `README.md`, `SUBMISSION.md`, `Dockerfile`, `src/`, `tests/`; all code is under `src/`.
- [ ] Freeze plan ready:
  - the `v1.0-freeze` tag is on the audited commit;
  - only docs change after it;
  - `git diff v1.0-freeze submission --stat` touches only SUBMISSION.md, README.md and `docs/`;
  - `git diff submission-content submission --stat` is the single hash line;
  - everything is pushed before 16:30.
- [ ] The repo is public (`gh repo view --json visibility`), or reviewer handles have been granted access.
- [ ] Final repo shape (CLAUDE.md §0.1 rule 9):
  - the repo is `yubi-challenge-drishti` (matches the PDF schema root `yubi-challenge-…`);
  - `web` is fully merged (`git merge-base --is-ancestor origin/web origin/main`);
  - the only remote branches are `main` and `web`;
  - the `submission` SHA is on `main` and contains `src/web/`.

### B2 SUBMISSION.md template
- [ ] ≤ 800 words (`docs-checker`).
- [ ] The header has the problem number & title, full name, "VIT | roll", repo URL, and a 7–40 character SHA.
- [ ] Sections 1–8 are in the exact order and titles.
- [ ] §2 has a step-by-step user flow and the decision trade-offs.
- [ ] §3 describes the 5 pages, the Live config panel and the guided demo tour.
- [ ] §1 states our understanding of the problem.
- [ ] §4 has the mathematical/domain formulation and justifies the data structures, algorithms, **runtime primitives** (vectorised NumPy, immutable snapshot + lock, DuckDB in-process) and ML frameworks against the **workload performance profile**.
- [ ] §5 lists the guaranteed invariants, including a **latency bound**, the **financial-math conventions** (Act/Act-SEBI, due-date pricing, Decimal) and **risk ceilings** (tiers, insufficient evidence). It also lists the edge cases (`tests/edge_cases/`) and adversarial scenarios (adversary agent, stress, OOS) tested.
- [ ] §6 has real numbers:
  - latency p50/p95/p99 (single and under dynamic load);
  - throughput and the **vectorised speedup ×**;
  - **calibration curves** (reliability) + coverage;
  - the DM result.

  It states every environment parameter and the baseline data assumptions, and each number traces to an artifact.
- [ ] §7 names explicit trade-offs, e.g. Decimal exactness vs float speed, Python flexibility vs compiled speed, in-process DuckDB vs a server, snapshot memory vs lock-free reads. It also gives the **exact** 10× bottlenecks (from `make stress` timings) with a remediation architecture.
- [ ] §8 names all AI tools (Claude Code with Opus/Sonnet/Haiku, Codex) and ≥ 1 real bug with diagnosis and fix. The FBIL/Svensson entry plus at least one code bug caught in tests.
- [ ] Cut items are stated as limitations; open assumptions (OQ list) are stated.

### B3 Correctness & invariants (35%)
- [ ] CLAUDE.md §3 fidelity, line by line for pricing, curve, PIT, conformal and stats (CP1/CP2 findings closed).
- [ ] Per-cell and union coverage within the Clopper–Pearson bounds, or the failures are reported honestly.
- [ ] Insufficient-evidence path works; no band is ever fabricated.
- [ ] Error handling: bad CSV, unknown ISIN, invalid config → 4xx with `{code,message,detail}`; no 500s under the fuzz test.

### B4 Engineering rigor (25%)
- [ ] CI green on the frozen commit (lint, mypy strict, tests, coverage ≥ 85%, openapi diff, web checks, docker, time-run).
- [ ] Modules are small and single-purpose; no circular imports; the four-layer rule holds (architecture test green); README architecture flow and its layer diagram match the code.
- [ ] Observability: a `make run` log shows the per-stage timings and request lines with request IDs; a config apply/rollback shows old→new hash in the log.
- [ ] ADRs (≥ 3), FAILURE_MODES.md and CONSTRAINT_PLAYBOOK.md exist and match the code.
- [ ] Reproducibility: same seed gives byte-identical artifacts (I13).

### B5 Performance & quant depth (20%)
- [ ] Benchmarks: p50/p95/p99 single valuation and under dynamic load, batch bonds/s, vectorised speedup ×, α-switch latency, stress run time, each with the environment stated.
- [ ] Backtest vs B0 (last trade), B1 (matrix roll) and B2 (AMFI waterfall) with Diebold–Mariano (or cut and stated); Kupiec + Christoffersen + CP present.
- [ ] Crisis replay numbers (min rolling coverage, observed vs predicted recovery) come from the run.

### B6 Live defense (20%)
- [ ] Each of the 5 playbook changes in `docs/DEFENSE_PACK.md` was run on the frozen commit; record the time it took and the result.
- [ ] Config preview / apply / rollback restores the exact hash; a cold change returns 409 with the command.
- [ ] Demo flow rehearsed; screenshots/backup in place in case the live demo fails.

### B7 Verdict
Write `.claude/AUDIT_REPORT.md`: PASS/FAIL per item, evidence, and fixes made. End with `Checkpoint done — safe to continue.` or `NOT SAFE — needs owner:`.

## Part C — Codex milestone audit (every `web-cN`; `web-auditor`, Opus)
- [ ] C1 Scope: `git diff --name-only main...web-cN` lists only `src/web/**` and `.codex/**`; AGENTS.md, CLAUDE.md, `.claude/`, `docs/`, `contracts/` untouched.
- [ ] C2 Checks: `npm ci`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` all pass; initial JS gzip size recorded (< ~400 KB from C7).
- [ ] C3 Pins: exact versions, `package-lock.json` committed, no new dependency without the owner's OK.
- [ ] C4 No `any`, `@ts-ignore`, `eslint-disable`, `console.log`; strict TS flags on.
- [ ] C5 Follows `docs/PSEUDOCODE.md` §W/§W2: formatting only in `lib/format.ts`, DM and rich/cheap rules (W2.5), config-hash refetch, tour anchors.
- [ ] C6 Every number comes from the contract or fixtures; generated types untouched; contract gaps logged in `.codex/CONTRACT_REQUESTS.md`, not invented.
- [ ] C7 Loading, error, empty and insufficient states exist for every panel built in this milestone, with tests.
- [ ] C8 Matches the approved mockup (compare `.codex/screenshots/` with `docs/design/`): layout, hierarchy, copy, tokens only; tiers icon + word + colour, never coral.
- [ ] C9 Looks hand-written: domain names, no narrating comments, no dead props or pass-through components, no default shadcn look, no lorem or stock art.
- [ ] C10 Every claim in Codex's rules checklist is true in the code.
