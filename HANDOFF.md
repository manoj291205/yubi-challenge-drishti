# HANDOFF: one-page context for any fresh session

**Name:** **Drishti** ("vision"); GitHub repo `manoj291205/yubi-challenge-drishti` (public). The Python package stays `src/valuation/`.

**What:** Yubi Engineering Campus Challenge, Problem 2, "Illiquid Asset Valuation & Uncertainty Calibration". It is a Python engine that prices rarely traded Indian corporate bonds and returns a point price plus a calibrated, backtested interval, with a React web app (5 pages + Live config slide-in panel + guided tour; UI is the main selling point, see AGENTS.md §4).

**Deadline:** Sun 6 Dec 2026, **17:00 IST**. A commit after it means disqualification. Target 14:00. **Code freeze 11:00.** No pushes after 16:30.

**Pitch:** "An India-calibrated illiquid-bond pricer that beats the AMFI valuation waterfall and, unlike every vendor score, proves its error bars: backtested against the next real trade, calibrated per liquidity bucket, and self-correcting within a few trades of an IL&FS-style shock."

**Rubric:** Correctness & invariants 35 · Engineering rigor 25 · Performance & quant depth 20 · Live defense 20. Judges change constraints live.

**Mandates (instant fail):**
- one command, under 3 min, on sample data;
- strict pinning;
- invariant tests;
- no hardcoding or overfitting (out-of-sample, stress, live feed);
- freeze at the SHA;
- root layout `README.md SUBMISSION.md Dockerfile src/ tests/`;
- SUBMISSION ≤ 800 words, 8 sections, AI audit log with ≥ 1 real bug.

**Core method (CLAUDE.md §3 is authoritative):**
1. Pricing: Decimal pricer on SEBI Act/Act, with due vs payment dates (a redemption on a holiday is paid the previous working day).
2. Solver: vectorised safeguarded Newton for yield and z-spread.
3. Curve: separable Nelson–Siegel G-sec curve.
4. Point-in-time store: DuckDB, strict `<`, one row per bond per day.
5. Model: LightGBM quantile (10/50/90) predicts the residual to an anchor (last spread + sector×rating index move).
6. Conformal layer: fixed-band CQR, Mondrian rating × staleness, plus a per-cell quantile tracker.
7. Price map: endpoint mapping to price.
8. Tiers: Auto / Review / Challenge.
9. Backtest: walk-forward against the next eligible trade, with Kupiec, Christoffersen, Clopper–Pearson and Diebold–Mariano, vs baselines B0 last trade, B1 matrix roll and B2 AMFI waterfall. A "priced like" flag warns when a bond trades like a lower rating.
10. Crisis replay: split conformal vs the tracker.
11. Config: every tunable in `config/default.yaml`, with live preview / apply / rollback.

**Who:**
- Owner: decisions, merges, defense.
- Claude Sonnet: main coding on `main`.
- Opus subagents: CP1 after M4, CP2 after M7, CP3 final audit, blockers, math step audits.
- Haiku subagents: tests, mandates, docs.
- Codex: frontend only, `src/web/` + `.codex/` on branch `web` in worktree `D:\Yubi project\yubi-web`.

**Where things are:**
- Plan: `CLAUDE.md`.
- Status: `PROGRESS.md`.
- Codex rules: `AGENTS.md`.
- Switch messages: `.claude/SWITCH_GUIDE.md`.
- Blockers: `.claude/BLOCKERS.md`.
- Unresolved assumptions: `.claude/OPEN_QUESTIONS.md`.
- Audit: `.claude/AUDIT_CHECKLIST.md`.
- Contract: `contracts/openapi.yaml` + `contracts/FIXTURES.md`.
- AI bugs: `docs/AI_AUDIT_LOG.md` (Claude) and `.codex/AI_BUGS.md` (Codex).

**Integration points:**
- I0 Thu ~18:45: worktree created.
- I1 Fri 10:00: contract frozen.
- I2 Sat 15:30: live API.
- I3 Sat 19:00: merge `web` → `main`, Docker with frontend.
- I4 Sun 10:00: web freeze.

**Known AI bug (seed for §8):** a planning AI claimed FBIL fits the G-sec curve with Svensson. FBIL's own methodology uses a cubic spline (CCIL publishes NSS). It was caught by checking the primary source. We now fit separable NS/NSS and run a smoothing-spline robustness check.

**Environment notes (Thu 3 Dec):**
- Windows 11 host. Docker 29.9 and Node 22.22 are present; git identity is set globally.
- **`uv` and `make` were not installed.** M0 must install them, or the owner does it first. Python on the host is 3.14; uv provides 3.12.
- Linux CI is the source of truth.

**Resume rule:** read CLAUDE.md §8, check `git log`, and continue the first unchecked milestone in PROGRESS.md. Run the current stage back to back (CLAUDE.md §9.3); wait for the owner only at a stage gate.
