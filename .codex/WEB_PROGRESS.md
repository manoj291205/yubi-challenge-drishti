# Drishti frontend progress

## Web C8 — Final verification: DONE (pushed `web`, tag `web-c8`)

Built: no additional owner-requested changes; final scope, lint, typecheck, test, build, and forbidden-pattern verification.

Checks: lint ✓ · typecheck ✓ · 32 Vitest tests ✓ · build ✓ · `git diff --check` ✓ · forbidden patterns none · worktree clean. Build output: 129.63 KB gzip initial app chunk, 190.61 KB gzip lazy ECharts chunk.

Contract requests: none. `m2-contract`, `m8-api`, and `WEB_AUDIT.md` were not present during this session, so contract-backed fixture/live verification remains pending backend integration.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: none; `WEB_AUDIT.md` was absent.

Next: owner integration when `m2-contract`/`m8-api` and audit findings arrive.

## Web C7 — Guided tour and accessibility polish: DONE (pushed `web`, tag `web-c7`)

Built: 10-step URL-backed guided tour aligned to Home, Bond, Calibration, Crisis and Live Config anchors; target highlighting/scrolling with reduced-motion handling; dialog Escape handling; and explicit tour anchors on shell panels.

Checks: lint, typecheck, 32 Vitest tests, and Vite build all pass. Initial app chunk is 129.63 KB gzip; ECharts remains lazy-loaded at 190.61 KB gzip.

Contract requests: none. Live fixture data remains blocked on the missing backend tags; no numbers were fabricated.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.

Next: C8 — final verification and owner-requested fixes only; starting now.

## Web C6 — API mode/status plumbing: DONE (pushed `web`, tag `web-c6`)

Built: status bar now reflects the configured fixtures/live mode and shared response metadata (`config_hash`, `as_of`, `pipeline_seconds`); the API hook updates metadata on successful responses.

Checks: lint, typecheck, 32 Vitest tests, and Vite build all pass.

Contract requests: none. `m8-api` is not present, so live endpoint verification could not be claimed; fixture mode remains the honest default.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.

Next: C7 — guided tour and final accessibility/performance polish, starting now.

## Web C5 — Config and quote foundations: DONE (pushed `web`, tag `web-c5`)

Built: Live Config slide-in content with judge preset and alpha input, explicit unavailable/apply-disabled state, Quote Checker price/yield controls, rich/cheap/inside/no-band verdict logic, and Bond integration.

Checks: lint, typecheck, 32 Vitest tests, and Vite build all pass. No dependency changes.

Contract requests: none. `m2-contract` and `m8-api` are absent, so config mutations and quote responses remain safely unavailable.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.

Next: C6 — live API integration when `m8-api` appears; until then, harden states and accessibility.

## Web C4 — Crisis Replay interaction shell: DONE (pushed `web`, tag `web-c4`)

Built: typed replay state machine, play/pause/reset, 1×/2×/4× controls, scrubber, completion caption, coverage chart integration, and honest no-data state.

Checks: lint, typecheck, 29 Vitest tests, and Vite build all pass. The ECharts runtime remains lazy-loaded.

Contract requests: none. `m2-contract` is still absent; replay frames are supplied only through typed props.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.

Next: C5 — Live config and quote-checker foundations, starting now.

## Web C3 — Calibration and batch foundation: DONE (pushed `web`, tag `web-c3`)

Built: client-side batch CSV parser with optional header support, 5,000-row guard, normalized ISINs, line-specific validation errors, Batch workspace, and explicit Calibration/Bond/Batch unavailable states.

Checks: lint, typecheck, 27 Vitest tests, and Vite build all pass. Build output is 126.55 KB gzip for the initial app chunk and 190.61 KB gzip for the lazy ECharts chunk.

Contract requests: none. `m2-contract` is still absent; no sample holdings or valuation metrics were fabricated.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.

Next: C4 — Crisis Replay interaction shell, starting now.

## Web C2 — Bond valuation foundation: DONE (pushed `web`, tag `web-c2`)

Built: contract-independent API client boundary with fixture/live modes, structured API errors, metadata-aware `useApi`, shared decimal-safe display formatters, interval strip, priced-like badge, reusable empty/error states, and tests for the no-contract state.

Checks: lint, typecheck, 23 Vitest tests, and Vite build all pass. Largest lazy ECharts chunk is 190.61 KB gzip; initial app chunk is 125.47 KB gzip.

Contract requests: none. `m2-contract` is not present; fixture loaders remain explicit and empty, so no response data is invented.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.

Next: C3 — Calibration Lab and Batch Valuation, starting now.

## Web C1 — Component kit: DONE (pushed `web`, tag `web-c1`)

Built: typed local-prop valuation components, lazy ECharts wrapper, empty and insufficient-data states, route-backed component preview, and guided-tour controls.

Checks: lint, typecheck, 16 Vitest tests, and Vite build all pass. The production build reports the expected lazy ECharts chunk; no new dependencies were added.

Contract requests: none. The backend contract and fixtures are not present yet, so the UI keeps explicit disconnected states and does not fabricate metrics.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.

## Web C0 — Shell: DONE (pushed `web`, tag `web-c0`)

Built: Vite scaffold, pinned toolchain, Drishti shell, five URL-backed workspaces, collapsible sidebar, keyboard ISIN search, URL-backed as-of date, Live config drawer shell, status bar, routing, and project tokens.

Checks: lint, typecheck, 16 Vitest tests, and Vite build all pass.

Contract requests: none.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.

Next: C2 — Bond Valuation and Home market card, starting now when the contract/fixtures integration point appears.
