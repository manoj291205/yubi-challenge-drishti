# Web audit log (newest first)

Codex: read the newest entry before each milestone and fix every Blocking item first (one test per fix, commit `fix(web): audit web-cN …`), then list the fixed items in `.codex/WEB_PROGRESS.md`.

## Web audit web-c16: PASS
Audited 2026-12-05 IST · tag `web-c16` = d0d10cc (= origin/web), contains origin/main cbd2664 · `web-c15..web-c16` = one commit, d0d10cc · scope OK: `origin/main...web-c16` lists only `src/web/**` and `.codex/**`; `package.json` and the lockfile unchanged.
Checks (clean clone of the tag): `npm ci` ✓ / lint ✓ / typecheck ✓ / test ✓ (126 passed, 17 files) / build ✓ / initial JS 164.80 KB gzip (ECharts lazy chunk 190.61 KB). No `any`, `@ts-ignore`, `eslint-disable` or `console` in the diff; no test deleted or weakened.

web-c15 Blocking 1, fixed (`Charts.tsx` `TradeHistoryChart`):
- `tradesByDay` is built from `history.trades.filter(({ eligible }) => eligible)`, so the picker dates (`comparable`), the shared `spreadAxis` and the caught/missed counts all use eligible prints only.
- Ineligible prints stay on the timeline as hollow `diamond` symbols (eligible = `circle`); a caption appears only when any exist: "Hollow diamonds on the timeline are ineligible prints and are excluded from coverage."
- Empty case reads "No eligible trade dates have a matching spread interval."
- W-43 regression (`RangeLens.test.tsx`): mixed day 13 May → label matches "13 May 2019 … 1 caught, 0 missed" with exactly 1 trade dot; the ineligible-only 14 May date has no picker option; the ineligible 300 bp outlier leaves the lens at full axis span (`right − left = 236` = width − 2×padding, which would shrink if 300 were on the axis); scatter symbols asserted circle/diamond/diamond. W-43 logged in `.codex/AI_BUGS.md`.

Non-blocking items from c15:
- Fan fit: `styles.css` (1366 media block) sets `.fan-lenses { gap: 0 }` and `.fan-lens svg { height: var(--space-2) }`; `c16-bond-1366x768.png` shows Today, +5 d, +20 d and +60 d with all labels above the status bar. ✓
- Batch NAV: new `unit="inr-crore"` reuses `rupees(…, "crore")`; screenshot shows ₹1.10 Cr – ₹1.25 Cr beside ₹1.17 Cr; `C3Pages.test.tsx` asserts "₹3.01 Cr to ₹3.08 Cr" for the fixture. ✓
Screenshots opened: c16-bond (1366, 1920), c16-bond-history (1366), c16-batch (1366).

Part C: C1 ✓ scope · C2 ✓ checks · C3 ✓ pins · C4 ✓ strict · C5 ✓ formatter reuse, W2.5 unchanged · C6 ✓ coverage marks from eligible trades and recorded bands only · C7 ✓ empty eligible-date state · C8 ✓ both sizes, fan fits at 1366 · C9 ✓ one eligible-trade map drives dates, scale and counts · C10 ✓ Codex's checklist claims verified true.
Blocking: none.
Non-blocking:
- At 1366×768 the history lens itself is below the fold (the fan now fits); acceptable, it is reached by scrolling and the tour anchors are unchanged.
- The crore labels on a ₹1.17 Cr portfolio round both edges to 2 dp (₹1.10 / ₹1.25 Cr); fine for display, full rupees remain in the row lenses and the CSV export.
Owner: PASS. `web` may be merged into `main` when the owner says so; that merge changes code, so the freeze and submission tags must be redone after it (`submission-v2` stays valid until then).
AI bugs Codex should log: none new.

## Web audit web-c15: FAIL (one blocking item, small fix)
Audited 2026-12-05 22:5x IST · tag `web-c15` = 2dc6e46 (= origin/web), contains origin/main cbd2664 · scope OK: `origin/main...web-c15` lists only `src/web/**` and `.codex/**` (30 files); no change to `package.json`, the lockfile, `contracts/` or generated types.
Checks (clean clone of the tag): `npm ci` ✓ / lint ✓ / typecheck ✓ / test ✓ (125 passed, 17 files) / build ✓ / initial JS 164.72 KB gzip (ECharts lazy chunk 190.61 KB). No `any`, `@ts-ignore`, `eslint-disable` or `console` in the diff. Changed tests replace interval-strip assertions with lens assertions of equal or greater strength (quote side, inside position, 4 fan lenses with the null one dashed); none deleted or skipped.

RangeLens vs the contract (`RangeLens.tsx`, placements in `Valuation.tsx`, `Charts.tsx`, `Bond.tsx`, `Batch.tsx`, `Crisis.tsx`):
- Bond hero: edges = `band.clean_price`, pupil = `point.clean_price` on one exact-decimal axis (`lensAxis`, BigInt, so no float drift; test at 1e17 scale). Quote marks the same hero lens: rich right of the high-price edge, cheap left of the low edge, inside at `1 − band_position` (0 = low spread = high price) — matches W2.5 and the three fixture tests. Null band: no opening, dashed pupil, "No interval: not enough comparable trades." ✓
- Fan: one clean-price axis over every horizon band + today's point; caption labels the pupil as today's fair price held as reference; null horizon → dashed pupil + note (test asserts `[true,true,false,true]`). ✓
- History: recorded `lower_bp/upper_bp/median_bp` on a shared spread axis, caught = filled / missed = hollow. ✗ see Blocking 1.
- Batch: rows use `value_inr` and `value_band_inr` on one shared INR axis; NAV uses `range_inr` with `value_inr` as the pupil on its own axis. ✓
- Crisis: tracker and split widths from the frame on one bp axis anchored at 0, no pupil (`circle` absent, tested), follows `current` (scrubber/playback). ✓
- Reduced motion: `@media (prefers-reduced-motion: reduce) { .range-lens__opening--animate { animation: none } }` (`styles.css:416`). ✓
- Screenshots c15-bond, c15-batch, c15-crisis-shock (1366×768) opened: lens readable, tier word + icon kept, quote ◇ to the right for rich.

Part C:
C1 ✓ scope · C2 ✓ checks · C3 ✓ pins unchanged · C4 ✓ strict, no suppressions · C5 ✓ formatters in `lib/format.ts`, W2.5 direction, hash-keyed queries · C6 ✗ history caught/missed counts include ineligible prints (Blocking 1) · C7 ✓ null band, partial fan, missing history, no-band quote covered · C8 ✓ matches the approved variants in `.codex/CONTRACT_REQUESTS.md` · C9 ✓ one renderer and one scale; IntervalStrip removed with its uses · C10 ✗ Codex's C6 ✓ is not true in the code (follows from Blocking 1).

Blocking:
1. `src/web/src/components/Charts.tsx` `TradeHistoryChart`: `tradesByDay` collects every trade, so ineligible prints (small lots / inter-scheme, `eligible: false`) are drawn and counted as "caught"/"missed" against the band, and feed the aria-label counts. Coverage is defined on eligible trades only (CLAUDE.md §3.6, §3.13), so this misstates coverage; in `bond_history.json` 6 ineligible prints fall on band dates and are all counted as caught. Fix: build `tradesByDay` (and the `comparable` dates and `spreadAxis`) from `history.trades.filter((t) => t.eligible)`; if you show ineligible prints at all, draw them as a third neutral mark that is never counted, and say so in the caption. Add a test with one eligible and one ineligible print on the same band date asserting the label reads "1 caught, 0 missed" (or the matching count) and the ineligible one is not a caught/missed dot.

Non-blocking:
- Bond at 1366×768: the +60 d fan lens and the history lens fall below the fold (c15-bond-1366x768). Consider tightening the fan rows so all four horizons fit.
- Batch NAV lens labels full rupees (₹1,10,07,660 – ₹1,25,09,023) beside a crore KPI (₹1.17 Cr); show the range in crore to match.
- Crisis at a mid-replay frame reads "returned to within 2 pp … on 05 Oct 2018" next to "below the recovery threshold" (pre-existing from c14); fine at the end state, slightly confusing mid-replay.

Owner: FAIL, so do not merge `web-c15`. After Codex fixes Blocking 1 and tags the fix, re-audit; `submission-v2` stays valid until then.
AI bugs Codex should log: W-43 — history lens counted ineligible prints against the coverage band.

## Web audit web-c14: PASS
Audited 2026-12-05 · tag `web-c14` = 52e1871, one commit on top of origin/main b5a5a51 · scope OK: `origin/main...web-c14` lists only `src/web/**` and `.codex/**`.
Checks (clean clone): `npm ci` ✓ / lint ✓ / typecheck ✓ / test ✓ (117 passed, 16 files) / build ✓ / initial JS 162.5 KB gzip (ECharts lazy chunk 190.2 KB). No `any`, `@ts-ignore`, `eslint-disable` or `console`; `package.json` and the lockfile unchanged; no test deleted or skipped.
The three items from the 5 Dec pre-submission audit (`.claude/AUDIT_REPORT.md`) are each fixed in code and tested:
1. Crisis end state (`Crisis.tsx:58-68,126-128`): the headline is "Drishti returned to within {tol} of target on {date}", using the recovery frame's date; when the current frame is below the floor, a caption says "Rolling coverage is now x%, below the y% recovery threshold." Tests cover within/below at 2 pp and 3 pp, and the no-recovery case.
2. Status bar (`App.tsx:24-35`, `store.ts`): the store keeps `configChange {action, hash, previousHash}`; after a rollback it reads "Config <hash> (rolled back from <old>)", and the group has a full accessible name. Rollback passes `"rollback"` (`hooks.ts:51`). Test asserts the text and the copy button.
3. `?tour=5` (`App.tsx:58-90`): from any path, it moves to the step's path, opens Live config with the 95% preset pressed and Apply enabled; when 95% is already active it says so. Three tests, including one where the manual drawer was already open.
Blocking: none.
Non-blocking: when the current frame is below the floor, the Crisis caption repeats the header note in shorter form; harmless.
Owner: PASS, so `web` may be merged into `main` (owner-approved for the v1.1 freeze).
AI bugs Codex should log: none new.

## Web audit web-c13: PASS
Audited 2026-12-05 · tag `web-c13` = 6a5d8b7 · scope OK: `origin/main...web-c13` (origin/main 63f9c1e) lists only `src/web/**` and `.codex/**`; `contracts/`, `src/valuation` and `Dockerfile` on `web-c13` equal origin/main; `git merge-tree origin/main web-c13` is clean. `web-c12..web-c13` = 167ff4f (c12 disclosures and result freshness) + 6a5d8b7 (missing-shock empty state) touching `src/web/src/{App.tsx,App.test.tsx,api/hooks.ts,lib/format.ts,pages/{Batch,Crisis,Home}.tsx,pages/crisisReplayState.ts,pages/{C2States,C3Pages,Crisis}.test.tsx,styles.css}` and `.codex/` (progress, AI bugs, capture script, Home and Crisis screenshots); the docs paths in that range come from merging main.
Checks (clean full-tree `git archive web-c13` export): `npm ci` ✓ / lint ✓ / typecheck ✓ / test ✓ (112 passed, 16 files) / build ✓ / initial JS 162.59 KB gzip (ECharts lazy chunk 190.61 KB). No added `any`, `@ts-ignore`, `eslint-disable` or `console` in the diff; `package.json` and the lockfile unchanged; no test deleted or skipped (one Home test was split into two narrower ones).
Owner asks, each verified in code and by mutation in the clean export (export restored and checksum-matched afterwards):
1. No-shock 404: `crisisReplayState.ts` treats only `ApiError` with status 404 and code `not_found` as "No shock in this data…set scenarios.ilfs.start_date…"; Crisis renders `EmptyState`, the Home tile passes `error=null` so FixturePanel shows no alert or Retry. Tests: Crisis "shows a neutral empty state when the live replay returns a not_found 404"; C2States "shows an empty crisis tile only for a not_found 404" (also checks 500, `unknown_route` 404 and a network TypeError keep the alert and Retry). Mutations: `isMissingCrisisReplay → false` fails both; dropping the `code` check fails the Home test; Crisis.tsx at c12 fails the Crisis test.
2. Synthetic-data note under the hero lead (`Home.tsx:52`). Test "discloses the synthetic data…near the hero"; deleting the line fails it.
3. Coverage floor vs trade count: `rollingCoverageFloor(tracker_min_coverage, split_min_coverage)` (`format.ts`) from the live response; tile says "Trades for the tracker quantile to reach the post-shock level."; Crisis phases carry both sentences. Home.tsx at c12 fails "distinguishes the rolling coverage floors…on Home"; Crisis.tsx at c12 fails 5 Crisis tests.
4. Empty search status: `App.tsx:264` renders the status only for a non-empty trimmed term. App.tsx at c12 fails "announces no matches only for a non-empty search".
5. Tolerance 0.03 tests: hardcoding 0.02 in `GuidedTour.tsx` fails "uses the live recovery tolerance in the coverage-race tour step"; hardcoding "2 pp" in the Crisis KPI fails "states that the tracker stayed within the configured tolerance in its KPI".
6. Batch staleness: `useBatchConfig` refetches `/config` (no-store) on mount, on focus and every 5 s while a result is shown; `Batch.tsx` compares with that hash. Batch.tsx at c12, or `refetchOnWindowFocus: false`, fails "rechecks the config on focus and marks a batch stale after an external change".
Screenshots: `home-1366x768.png` (synthetic note, 178 trades, floor 76.0% vs 60.0%) and `crisis.png` (end state, both phase sentences) opened and match.
Live, sample data (port 8031, config 21727fd44c21): `/v1/crisis/replay` summary observed 178, predicted 11.01, split 94, floors 0.76 / 0.60, `crisis.recovery_tol` 0.02. Home tile and Crisis end state (played to 31 Dec 2019) show 178 / ≈11 / 94 / 76.0% vs 60.0% / "within 2 pp"; no console errors. Live, no-shock data (scratch `ext`, port 8032, as of 2023-12-26): replay returns 404 `not_found`; `/crisis` and the Home tile show the neutral text with 0 `role=alert` and 0 Retry buttons; Calibration, Batch and Bond load without alerts. Both servers stopped; `make pipeline` restored `artifacts/`.
Blocking: none.
Non-blocking:
- The 5 s poll path of `useBatchConfig` is untested (only focus is); a regression in `refetchInterval` alone would pass.
- On no-shock data Chrome logs its own "Failed to load resource: 404" for the expected replay request; this is the browser's network line, not an app error.
- The Home C2States 404 test mocks the hooks; only the Crisis page test goes through `fetch` and `ApiError` parsing.
Owner: the latest entry is PASS, so `web` may be merged into `main` only when the owner says so.
AI bugs Codex should log: none new.

## Web audit web-c12: PASS
Audited 2026-12-05 · tag `web-c12` = 79a9b8e · scope OK: `origin/main...web-c12` (origin/main 1f6188d) lists only `src/web/**` and `.codex/**`; `contracts/`, `src/valuation` and `Dockerfile` on `web-c12` equal origin/main; `git merge-tree origin/main web-c12` is clean. `web-c11..web-c12` touches `src/web/src/{App.tsx,App.test.tsx,pages/Home.tsx,pages/C2States.test.tsx,styles.css}` and `.codex/` (progress, AI bugs, capture script, 9 Home screenshots); the other paths in that range come from merging main. The worktree is clean.
Checks (clean `git archive web-c12` export): `npm ci` ✓ / lint ✓ / typecheck ✓ / test ✓ (104 passed, 16 files) / build ✓ / initial JS 162.24 KB gzip (ECharts lazy chunk 190.61 KB). No `any`, `@ts-ignore`, `eslint-disable` or `console` in the diff; `package.json` and the lockfile unchanged; no test deleted or skipped.
What C12 fixed (owner request):
1. Logo mark: `App.tsx:21` renders lucide `Eye` (was `Activity`). Test "uses the eye mark in the Drishti home link" (`svg.lucide-eye`, size 16). Mutation checked: restoring `Activity` fails it.
2. Home order: `Home.tsx` drops the `.home-left` wrapper, so hero, "Confidence metrics, proven by backtest", "How it works" and "Market today" are consecutive sibling sections; `.home-grid` is one column and the narrow-width `.market-card { order: -1 }` rule is gone. Test "lays out hero, confidence metrics, method and market as consecutive sections". Mutation checked: restoring the web-c11 `Home.tsx` fails it. `home-1366x768.png` and `home-1920x1080.png` opened: eye mark in the top bar, order hero → metrics → How it works → Market today.
Live (backend port 8014, web-c12 dist, config 1d56a32fdea0): section tops (px, page coordinates) hero / metrics / how / market = 83 / 328 / 584 / 705 at 1000 px wide, 83 / 329 / 584 / 705 at 1366, 83 / 359 / 633 / 736 at 1920; hero above Market today at every width; `a.logo svg.lucide-eye` present. Bond, Calibration, Crisis and Batch load with no error panel and no console errors. Server stopped.
Blocking: none.
Non-blocking:
- The order test checks DOM order only; jsdom does not apply CSS, so a future `order`/grid-area rule could reorder Home visually without failing it (the capture script and this live check cover that).
- Still open from c9–c11: tour copy with a non-default tolerance untested; Batch staleness after out-of-app config changes; the Drishti "Stayed within" KPI has no direct test; the empty `role="status"` search node (`App.tsx`).
Owner: the latest entry is PASS, so `web` may be merged into `main` only when the owner says so.
AI bugs Codex should log: none new.

## Web audit web-c11: PASS
Audited 2026-12-04 · tag `web-c11` = 3c755ed · scope OK: `origin/main...web-c11` (origin/main a0bae9e) lists only `src/web/**` and `.codex/**`; `contracts/`, `src/valuation` and `Dockerfile` on `web-c11` equal origin/main; `git merge-tree origin/main web-c11` is clean. `web-c10..web-c11` touches `src/web/src/{components/Charts.tsx,components/components.test.tsx,lib/format.test.ts,pages/Crisis.tsx,pages/Crisis.test.tsx,styles.css}` and `.codex/` (progress, AI bugs, capture script, `crisis.png`); the `.claude/WEB_AUDIT.md` line in that range comes from the 94e8ff6 merge of main. The worktree is clean.
Checks (clean `git archive web-c11` export): `npm ci` ✓ / lint ✓ / typecheck ✓ / test ✓ (102 passed, 16 files) / build ✓ / initial JS 162.34 KB gzip (ECharts lazy chunk 190.61 KB). No `any`, `@ts-ignore`, `eslint-disable` or `console` in the diff; `package.json` and the lockfile unchanged; no test deleted or skipped. Part C1–C10 ✓.
What C11 fixed (the c10 non-blocking items):
1. Crisis caption: `Crisis.tsx:64` always reads "Drishti returned to within {tol} of the target in the replay." in the recovery phase; the "after 178 trades" wording is gone. `recovery_trades_observed` now sits in its own "Tracker quantile adaptation · To post-shock level" group (`Crisis.tsx:150`), separate from "Within 2 pp of 90.0% after · Fixed range". Test "separates coverage recovery from the tracker quantile adaptation count". Mutation checked: restoring the old "after N trades" branch fails it.
2. Range-width labels: the chart's width end labels are off (`Charts.tsx:187`, `show: grid === 0 && …`); both widths now show as separate HTML labels in `.range-width-heading`. `crisis.png` (1366×768) opened: "Drishti 137 bp" and "Fixed range 128 bp" are side by side, readable, no overlap; the capture script also asserts the label boxes do not intersect. Test "displays both range widths in separate labels even when their values coincide" (137/137 bp, end labels `show: false`). Mutation checked: restoring `show: current?.[key] != null` fails it.
3. `CountedPrice` guard (`Valuation.tsx:48`) now has a test ("renders an unsafe paise amount directly in the visible price", 123456789123456789.41). Mutation checked: `Number.isFinite(target)` fails it.
4. Singular `percentagePoints(0.01, "long")` → "1 percentage point" is tested. Mutation checked: dropping the singular branch fails it.
Live (backend port 8013, web-c11 dist, config a9c75069f1c5): `/v1/crisis/replay` split min 0.60, tracker min 0.76, observed 178, predicted 11.01, split observed 94, last point tracker 0.86 / split 0.76, widths 137.4 / 127.9 bp. Crisis at the last frame (342/342): heading "Drishti recovers to within 2 percentage points of the target.", caption "Drishti returned to within 2 percentage points of the target in the replay.", 86.0% / 76.0%, "To post-shock level 178 trades", "≈ 11 trades", "Fixed range 94 trades", "Drishti 137 bp · Fixed range 128 bp". No console errors. Server stopped.
Blocking: none.
Non-blocking:
- Still open from c9/c10 (not in C11 scope): the tour copy has no test with a non-default tolerance; Batch staleness only after the next request for out-of-app config changes.
- The Drishti KPI says "Stayed within … of target" only when the tracker never dipped; it has no direct test (the Crisis tests cover the same `stayedWithinFloor` path through the recovery row only).
- Pre-existing, not from C11: the header search keeps a `role="status"` "No bonds match “”." node in the DOM on the Crisis page with an empty query (`App.tsx:264`); check it is not announced when the search list is closed.
Owner: the latest entry is PASS, so `web` may be merged into `main` only when the owner says so.
AI bugs Codex should log: none new.

## Web audit web-c10: PASS
Audited 2026-12-04 · tag `web-c10` = 7c5fb82 · scope OK: `origin/main...web-c10` (origin/main b3f8483) lists only `src/web/**` and `.codex/**`; `contracts/`, `src/valuation` and `Dockerfile` on `web-c10` equal origin/main. The merge 33b7b45 (origin/main into web) brought in docs only; `git merge-tree origin/main web-c10` is clean. `web-c9..web-c10` touches `src/web/src/{components/QuoteVerdict.tsx,components/QuoteVerdict.test.tsx,components/Valuation.tsx,lib/format.ts,pages/Bond.tsx,pages/C2States.test.tsx}` and `.codex/` (progress, AI bugs, capture script, 6 screenshots). The worktree is now clean.
Checks (clean `git archive web-c10` export): `npm ci` ✓ / lint ✓ / typecheck ✓ / test ✓ (98 passed, 16 files) / build ✓ / initial JS 162.19 KB gzip (ECharts lazy chunk 190.61 KB). No `any`, `@ts-ignore`, `eslint-disable` or `console` in the diff; `package.json`, the lockfile, `types.gen.ts` and `contracts/` unchanged; no test deleted or skipped. Part C1–C10 ✓ (C8: the six README captures exist under `.codex/screenshots/` at 1366×768, `crisis.png` and `bond.png` opened and are real live pages, not blank).
What C10 fixed (two of the c8/c9 non-blocking items):
1. `price()` NaN risk: `format.ts` adds `offsetPrice(value, paise)` on BigInt paise; `price()` reuses it. `Bond.tsx` builds the rich tour quote as `offsetPrice(upper, 10n)` and sends an ungrouped decimal string; manual submits pass the typed string through when it is a plain decimal. Test `C2States` "submits a large guided quote as an exact, ungrouped decimal" (band edge 123456789123456789.42 → 123456789123456789.52, tour and resubmit). Mutation checked: reverting to `Number(upper) + 0.1` fails it, and reverting the manual path to `String(value)` fails it.
2. Rich chip sign: `QuoteVerdict.tsx:29` shows the unsigned gap for `rich`, same as the sentence. Test with `gap_bp −2.71` expects "3 bp" in both and no "−3 bp"; reverting fails it.
3. `CountedPrice` (`Valuation.tsx:48`) now animates only when the value in paise is a safe integer, else shows the exact string. No test fails without it (reverting to `Number.isFinite` keeps 98/98 green, because the sr-only exact span still matches `getByText`).
Live (backend port 8012, web-c10 dist, config f46b6c98c78e): `/v1/crisis/replay` split min 0.60, tracker min 0.76, observed 178, predicted 11.01, split observed 94; Crisis at the last frame shows 76.0% / 60.0%, "178 trades", "≈ 11 trades", "94 trades". Bond INE901NE0703 band 92.2567–98.1106; "Check a rich quote" fills 98.21 → "↑ Rich · 3 bp", "This quote is 3 bp rich"; `POST /v1/quotes/check {clean_price "98.21"}` → rich, gap −2.67 bp. No console errors. Server stopped.
Blocking: none.
Non-blocking:
- Still open from c9 (not in C10 scope): the Crisis caption "recovered to within 2 percentage points … after 178 trades" uses `recovery_trades_observed` (quantile adaptation count; backend), while the chart recovers much sooner; the tour copy still has no test with a non-default tolerance; singular `percentagePoints()` untested; Batch staleness only after the next request for out-of-app config changes.
- `CountedPrice` safe-integer guard has no failing test (see 3).
- `crisis.png` (README capture): the "Range width" end labels overlap ("Drishti 137 bp" over "Fixed range 128 bp"); Codex notes it. Cosmetic, but it is in the README.
Owner: the latest entry is PASS, so `web` may be merged into `main` only when the owner says so.
AI bugs Codex should log: none new (W-29, W-30 logged).

## Web audit web-c9: PASS
Audited 2026-12-04 · tag `web-c9` = 6bd5ab3 · scope OK: `origin/main...web-c9` (origin/main 6b9d68b) lists only `src/web/**` and `.codex/**`; `web-c8..web-c9` touches only `src/web/src/{api/hooks.ts,lib/format.ts,pages/Crisis.tsx,pages/Crisis.test.tsx,shell/GuidedTour.tsx}` and `.codex/`. `git merge-tree origin/main web-c9` is clean.
Checks (run on a clean `git archive web-c9` export, because the `yubi-web` worktree had uncommitted edits to `C2States.test.tsx` and `QuoteVerdict.test.tsx` that break `tsc`; these are not in the tag): `npm ci` ✓ / lint ✓ / typecheck ✓ / test ✓ (96 passed, 16 files) / build ✓ / initial JS 162.1 KB gzip (ECharts lazy chunk 190.6 KB). No `any`, `@ts-ignore`, `eslint-disable` or `console` in the diff; `package.json`, the lockfile, `types.gen.ts` and `contracts/` unchanged; no test deleted or skipped. Three existing Crisis tests now also stub `/v1/config` (needed, not loosened). Part C1–C10 ✓.
What C9 fixed (the c8 non-blocking hardcoded tolerance):
1. `useCrisisRecoveryTolerance` (`hooks.ts:67`) reads `crisis.recovery_tol` from `/config` via the hash-keyed query; fixtures fall back to 0.02 (the frozen config fixture lacks the field); live without a valid value returns `null`, and Crisis then shows "Recovery after the shock" and the recorded summary without frame timing.
2. `Crisis.tsx:47` floor = `target − recovery_tol`: dip `< floor`, recover `>= floor`, the same rule as `crisis.py` `trades_to_recover` (floor `target − s.crisis.recovery_tol`). Heading, captions and "Stayed within … of target" use `percentagePoints()` (`format.ts`). Test: target 0.95, tol 0.03, tracker 0.94/0.91/0.92 recovers at frame 2 with "3 pp" / "3 percentage points"; forcing the floor back to `target − 0.02` fails it (mutation checked).
3. `GuidedTour.tsx:22,77` appends the recovery sentence with the live tolerance on the `crisis-race` step only.
4. Replay query now `retain=false` (`Crisis.tsx:184`), so a config change shows loading instead of the old replay under the new tolerance.
Live (backend port 8011, web-c9 dist): `recovery_tol` 0.02, target 0.90; `/v1/crisis/replay` tracker dips frame 41 (2018-10-04) → recovers 42 (2018-10-05), fixed range 41 → 66. UI matched: "counting…" at 41, "178 trades" + "recovers to within 2 percentage points" at 42, fixed "94 trades" from 66. After `POST /config/apply {"crisis.recovery_tol":0.05}` and reload: heading "Within 5 pp of 90.0% after", tracker 43 → 44, fixed 46 / "160 trades", matching the series. Rolled back; no console errors.
Blocking: none.
Non-blocking:
- Backend (still open from c8): `recovery_trades_observed` is the quantile-adaptation count, not `trades_to_recover`; it stays 178 at both 2 pp and 5 pp, while the caption says "recovered to within 5 percentage points … after 178 trades" and the chart recovers one day after the dip. Fix `crisis.py` or reword the caption/ADR 0003.
- The tour copy change has no test: hardcoding "2 percentage points" back into `GuidedTour.tsx` leaves all 96 tests green. Add one tour test with a non-default tolerance.
- `percentagePoints()` singular ("1 percentage point") is untested.
- c8 items not in scope and still open: Batch stale only after the next request for out-of-app config changes; `Bond.tsx` rich example `price()`→`Number` grouping; "−3 bp" chip next to "3 bp rich".
Owner: the latest entry is PASS, so `web` may be merged into `main` only when the owner says so. The uncommitted test edits in the `yubi-web` worktree fail `tsc`; they must be fixed or discarded before any later tag.
AI bugs Codex should log: none new (W-28 logged).

## Web audit web-c8: PASS
Audited 2026-12-04 · tag `web-c8` = 36f0e00 · scope OK: `origin/main...web-c8` lists only `src/web/**` and `.codex/**`, and 36f0e00 itself touches only those paths (the other `web-c7..web-c8` paths come from merging main at 4bf61b1). `git merge-tree` against local main 9bc0f2b is clean.
Checks: `npm ci` ✓ / lint ✓ / typecheck ✓ / test ✓ (95 passed, 16 files) / build ✓ / initial JS 161.9 KB gzip (ECharts lazy chunk 190.6 KB). No `any`, `@ts-ignore`, `eslint-disable` or `console`; `package.json`, the lockfile, `types.gen.ts` and `contracts/` are unchanged; no test deleted, skipped or loosened.
Docker smoke: the image built from `web-c8` alone (Dockerfile from M10) builds in 198 s but the cold `docker run -e YUBI__runtime__serve=false` crashes with `OSError: libgomp.so.1` (LightGBM). This is backend, not web; it is fixed on main by 9bc0f2b "fix(docker): install libgomp1" (local, not yet pushed). On `web-c8` merged with main plus that fix: build 139 s + cold pipeline 21 s = 160 s (< 180 s). With the server running, `/`, `/bond`, `/calibration`, `/crisis`, `/batch` and a deep link return the index, and all 14 `/v1` calls in the smoke script returned 200.
The seven C8 fixes (all verified in code, each with a test that fails without it):
1. "an" before AA/A/A+ (`QuoteVerdict.tsx:19`; `QuoteVerdict.test.tsx` covers AA, A, A+, BBB).
2. Rich tour quote: live band edge + ₹0.10 (`Bond.tsx:23-24`). Live: INE901NE0703 band 92.40–98.24, "Check a rich quote" posts 98.34 → "↑ Rich", "This quote is 3 bp rich: you would overpay." (API gap −2.71 bp); no console errors.
3. Calibration MAE/RMSE always one decimal (`decimal(v, 1, 1)`); live "28.1 bp" vs "last trade 28.7 bp".
4. Null fan horizons keep their x position with `null` data and a "+20 d: no band" caption (`Bond.tsx:126-131,162-164`; test asserts the null slot).
5. 200 ms chart transitions, off for Crisis playback and reduced motion (`Charts.tsx:37-47`); count-up price with an sr-only exact value (`Valuation.tsx:45-60`). The chart flags are tested; the count-up has no test (non-blocking).
6. Crisis recovery at target − 2 pp: dip below `target − 0.02`, recover at `>= target − 0.02` (`Crisis.tsx:13-21,43-44`), the same rule as `crisis.py` `trades_to_recover` and PSEUDOCODE §514. Test: target 0.95, tracker 0.94/0.92/0.93 recovers at frame 2, before the full target. Live at α 0.1 the UI floor rule dips 2018-10-08 and recovers 2018-10-19; at α 0.05, 2018-10-04 → 2018-10-05.
7. Batch after a config change: the result is stale when its `meta.config_hash` ≠ the store hash; the heading, the "Previous value range" column and a "Revalue holdings" action follow (`Batch.tsx:40-50,67,143-147`). Live: valued at 95% (hash 807636005f95, ₹1.07–1.29 Cr); after rollback to 7ae1aa7ec192 the page showed "This batch result is stale…"; Revalue re-sent the holdings at α 0.1 → "90% interval", ₹1.10–1.25 Cr, stale notice gone. `/config/history`: initial, apply, rollback.
Blocking: none.
Non-blocking:
- Backend (Claude, owner's call): `crisis.py:86,110` returns `recovery_trades_observed` = trades until the tracker's rolling q reaches Δq (`adaptation`), not trades until tracker rolling coverage is back within 2 pp, which is what PSEUDOCODE §514, CLAUDE.md §3.13 and ADR 0003 describe and what the new web copy says ("recovered to within 2 percentage points of the target after 148 trades"). Make `crisis.py` use `trades_to_recover(track_roll, shock, floor)` for the tracker, or reword ADR 0003 and the web caption to "quantile adapted after N trades". Numbers moved since c7 (M11): α 0.1 tracker min 74%, observed 148, predicted ≈ 10, fixed range 94.
- `Crisis.tsx:13` hardcodes `recoveryTolerance = 0.02`, but live `/config` serves `crisis.recovery_tol` (warm, 0.02). Read it from `/config` as Calibration does for `eval.alphas`, so a live change keeps the "2 pp" copy and the floor in step.
- A config change made outside the app (another tab, the API) marks the Batch result stale only after the app's next request (e.g. opening Live config); in-app apply/rollback is immediate. Leaving the Batch page drops the result.
- `Bond.tsx:51` `price(String(richExample))` then `Number(...)`: if `price()` adds en-IN grouping (≥ ₹1,000) this becomes NaN; bond prices are per 100, so not reachable today.
- The rich verdict chip shows "−3 bp" next to "3 bp rich"; the sign follows `gap_bp` (pre-existing).
Owner: the latest entry is PASS, so `web` may be merged into `main` (I4, web freeze Sun 10:00). Push 9bc0f2b (libgomp1) first; without it `make run` fails on a cold machine.
AI bugs Codex should log: none new (W-22…W-27 logged).

## Web audit web-c7: PASS
Audited 2026-12-04 · tag `web-c7` = f3b3928 · scope OK: `origin/main...web-c7` (main = 47b21f7 on the remote; local main 34662c3) lists only `src/web/**` and `.codex/**`; `contracts/` on `web-c7` equals `origin/main`. `web-c7` sits on `a19e1fe` and does not contain the M10 commit 47b21f7, but `git merge-tree origin/main web-c7` is clean (no conflicts).
Checks: `npm ci` ✓ / lint ✓ / typecheck ✓ / test ✓ (87 passed, 16 files) / build ✓ / initial JS 159.1 KB gzip (ECharts lazy chunk 190.6 KB; total 349.7 KB, under the ~400 KB budget). Pages are not split into their own chunks; only ECharts is lazy, which is what AGENTS C7 asks for.
C7 goals: Home has the three proof tiles bound to `/calibration/summary` and `/crisis/replay` (coverage + n, DM "x of y" counted from `tests` with the AMFI p-value, observed/fixed-range/predicted recovery), the Start-tour button and the Market today card. The 9-step tour follows the owner-approved Figma sequence (`docs/design/FIGMA.md` §5), not the older 10-step PSEUDOCODE W2.6; that closes the "tour steps differ" item. The step is in `?tour=n`; step 5 opens the drawer on the 95% preset and Apply moves to step 6; finishing offers "Undo the 95% change", which rolls back. Grep of `src/web/src` (tests and fixtures excluded) finds no hardcoded results; the only "95%" strings are the preset label, the undo label and the Clopper–Pearson CI label. New tests cover the tour URL restore at step 5, the Home tile copy, the Crisis recap, the string cold-command and the Batch ISIN. 12 screenshots (`c7-*` at 1366×768 and 1920×1080) are in `.codex/screenshots/`. Lighthouse figures (a11y 100 on all routes) are Codex-reported; not re-run here.
Live run: backend (local main 34662c3, pipeline 13.8 s) on :8001 serving `yubi-web/src/web/dist`. Home tiles matched the API exactly: 90.2% of 4,614 (`overall.coverage` 0.90182, n 4,614), 3 of 3 DM incl. AMFI p < 0.001 (B2 p 2e-39), crisis 178 trades / fixed range 94 / predicted 11 (summary 178 / 94 / 11.01). Ran the whole tour: Bond INE901NE0703 ₹95.73 (90% 92.26–98.11); "Check the fair price" → POST `/quotes/check` 200, inside, 0 bp; Calibration 90.2% / 4,614; drawer preview 90.2% → 94.8%, width 142 → 191 bp; Apply changed the hash 2810c0142d67 → 05c14f564feb and the KPIs showed 95.0% / 94.8%; Crisis at α 0.05 showed 43 trades / ≈ 4.1 / fixed range 160, equal to `/crisis/replay` at that hash; Batch auto-valued 12 bonds (₹1.17 Cr, range ₹1.07–1.29 Cr, issuer + ISIN per row); Finish → Undo restored 2810c0142d67 (`/config/history`: initial, apply, rollback). All 28 `/v1` calls returned 200; no console errors. Server stopped afterwards; the server on :8000 was not touched.
Blocking: none.
web-c6 non-blocking items: cold-command quoting fixed (strings unquoted when safe, otherwise quoted for Make's recipe shell; matches `Makefile` `run` forwarding `-e $(v)=$($(v))`; test with `backtest.start` and a path with a space). "Trades since shock" tile removed (test). Batch rows show issuer + ISIN. Home crisis tile now gives the fixed-range count. Tour steps: closed (see above). Still open: Calibration MAE mixed precision ("28 bp" vs "last trade 28.7 bp"; `decimal()` drops the trailing zero, so pass `minimumFractionDigits`); fan horizons with a null band are still dropped silently (`Bond.tsx:124-125`); `Charts.tsx:41` still forces `animation: false` and numbers do not count up; recovery is still detected at `>= target`, not within 2 pp (`Crisis.tsx:18`), so the step-7 headline "Drishti returns to the promised coverage." appears in Dec 2018 at α 0.05.
Non-blocking (C8, owner's call):
- `QuoteVerdict.tsx:33` "This quote prices a AA bond like A." needs "an" before AA/A/A+ grades (seen live).
- The tour quote step checks the bond's own fair price, so the live demo always shows "inside, 0 bp"; W2.6/FIGMA wanted a rich/cheap example. Consider checking a price just outside the band edge (derived from the live band, not a constant).
- Tour captions are generic ("Compare promised coverage with observed trades."); the Figma caption ideas used numbers ("90% promised, 90.4% delivered on 18,240 trades"). The numbers are in the highlighted panels, so this is cosmetic; if changed, read them from the same responses.
- Story for the owner (backend data, not a web bug): at α 0.1 the tracker recovers in 178 trades against the fixed range's 94 and the predicted 11; at α 0.05 it is 43 vs 160. Home shows this honestly; DEFENSE_PACK should have the answer ready.
- After a rollback the Batch result keeps its submitted "95% interval" label (correct for that result) with no prompt to re-value.
Owner: the latest entry is PASS, so `web` may be merged into `main` (I4).
AI bugs Codex should log: none new (W-18…W-21 already logged).

## Web audit web-c6: PASS
Audited 2026-12-04 · tag `web-c6` = a145fa4 · scope OK: `origin/main...web-c6` (main = 955d36e) lists only `src/web/**` and `.codex/**`; `contracts/` on `web-c6` equals `main`. (`web-c5..web-c6` also shows `tests/**` and backend files, but those come from merging `main` in 4a571db/94c7573 and are not Codex edits.)
Checks: lint ✓ / typecheck ✓ / test ✓ (83 passed, 16 files) / build ✓ / initial JS 158.2 KB gzip (ECharts lazy chunk 190.6 KB). The live build emits only `index` + `chartRuntime` chunks; no fixture ISIN is in `dist/assets`.
C6 live mode: `client.ts` `mode()` is live by default and fixtures only when `VITE_API_MODE=fixtures` or under Vitest; `loadFixtures()` is compiled out of live builds. Every call goes through `get/post` to relative `/v1/...` contract paths. Ran the real backend (main 955d36e, pipeline 13.7 s) on :8001 serving `src/web/dist`: `/`, `/bond`, `/calibration`, `/crisis`, `/batch` and a deep link return the HTML; a missing asset and `/v1/nope` return JSON 404; `tests/integration/test_web_hosting.py` 9 passed. In the browser, every page's `/v1` calls returned 200 with no console errors: Home (90.2% coverage, 3 of 3 DM, heatmap 31 Dec 2019, 13 of 1,401 traded), Bond (INE901NE0703 ₹95.73, 90% 92.26–98.11), quote check (96.00 → inside; YTM mode works), Calibration (4,614 trades; slider 80/90/95 from live `eval.alphas`), Crisis (split min 60.0%, tracker min 76.0%; observed 178, predicted ≈11, fixed range 94), Batch (12 bonds, ₹1.17 Cr, range ₹1.10–1.25 Cr, 0.06 s). Live config: 95% preview → apply changed the hash 29e091620a18 → d5c7a0f824f1, then Calibration showed 95.0%/94.8% and Bond "95% interval 91.73 – 99.37"; rollback restored 29e091620a18 and the 90% band. 20 concurrent valuation reads at α 0.1/0.05 all returned 200 (the CONTRACT_REQUESTS 500 did not reproduce on 955d36e). Mismatches are logged in `.codex/CONTRACT_REQUESTS.md` (C6 section) rather than patched around.
Blocking: none.
Non-blocking (fix at C7 unless noted):
- `src/components/ConfigPanel.tsx:71-76` `overrideCommand` JSON-encodes string values, so string fields get `YUBI__backtest__start='"2018-08-01"'` (literal quotes reach the env var and fail validation). Emit strings unquoted (shell-quote only if needed); test with a string field.
- Backend (Claude, not Codex): the cold commands do not work end to end. `Makefile:7` `run` does `docker run` without forwarding `YUBI__*`, so `make run YUBI__x=…` changes nothing; `state.py:497-499` `_command` omits the `YUBI__data__source=synthetic` prerequisite for `scenarios.*`; and live `/config` exposes no `scenarios.*`/`market.*` fields, so the "make the crisis worse" (`nbfc_mult`) story cannot be shown in the drawer live. Also `eligibility.min_lot_cr` is served as cold, but §3.12 lists it as warm. Codex should add the missing-`scenarios.*` gap to CONTRACT_REQUESTS.
- `src/pages/Crisis.tsx:132-133` "Trades since shock" is still a permanent "—" placeholder (from c4/c5). Home's crisis tile shows "178 trades … Predicted: 11" without saying the fixed range was back after 94. That is accurate but invites a judge's question, so add the fixed-range count or put it in DEFENSE_PACK.
- Batch rows (`src/pages/Batch.tsx`, row header) show only the issuer id, so three ISS00001 rows can't be told apart; show the ISIN as well. After a config apply, an existing batch result keeps its submitted "90% interval" label (correct for that result), and nothing prompts the user to re-value.
- Calibration MAE copy mixes precision ("Error 28 vs 28.7 bp"); format both with the same `decimal`.
- Still open from c2/c5: fan horizons with a null band are dropped silently (`Bond.tsx`); `Chart` forces `animation: false`; tour steps differ from W2.6 (C7); recovery is detected at `>= target`, not within 2 pp.
Earlier items: web-c5 1–6 all fixed with tests. 1: `Crisis.tsx:104-108` gives the below/equal/above comparison, and the tracker that never dipped shows "Did not drop below target"; `Crisis.test.tsx:76-104`. 2: `Calibration.tsx:12,124-127` uses exactly `eval.alphas` (fixture default [0.2, 0.1, 0.05], live from `/config`); `CalibrationStops.test.tsx`; CONTRACT_REQUESTS entry logged and since served by the backend. 3: `Batch.tsx:46` "No coverage promise."; `C3Pages.test.tsx:122` asserts no "90%" at α 0.05. 4: per-field commands from `ConfigPanel.tsx:71-76,205`; `ConfigPanel.test.tsx:56-66`; CONTRACT_REQUESTS entry logged. 5: `store.ts:24` drops only `previousHash`; `store.test.ts`. 6: `App.test.tsx` covers Esc + focus return (Live config), "/" search + Esc, and `?tour=1` + Esc. The c5 non-blocking "Sample data" tag is now fixtures-only, and the Batch issuer lookup pages through `/bonds` (`getBondCatalog`).
Owner: the latest entry is PASS, so `web` may be merged into `main` at I3.
AI bugs Codex should log: none new (W-17 already logged).

## Web audit web-c5: FAIL
Audited 2026-12-04 · tag `web-c5` = f5cda35 · scope OK: `main...web-c5` lists only `src/web/**` and `.codex/**`; `contracts/` on `web` equals `main`; `types.gen.ts`, `package.json` and the lockfile are unchanged since c2.
Checks: lint ✓ / typecheck ✓ / test ✓ (69 passed, 13 files; stable over 3 runs) / build ✓ / initial JS 158.9 KB gzip (ECharts lazy chunk 190.6 KB)
Earlier items: web-c1 1–3 fixed (`intervalLabel` + 0.95 test, kit extracted with tests, TierBadge test asserts icon + word). web-c2 2, 3, 4, 6, 7, 8 fixed; 5 fixed at the cited lines; 1 fixed except the Esc test (now item 6). `4f867ea` is an ancestor of the moved `web-c2` (9372f0d), so it is covered.
Blocking (items 1–3 came in at c3/c4 and are still open here):
1. Crisis honesty (W2.4, from c4). `src/pages/Crisis.tsx:44-51,96-98` always says "The shock hits. Fixed-range coverage drops." and "Drishti returns to the promised coverage." When `summary.tracker_min_coverage <= summary.split_min_coverage`, say so plainly (e.g. "Drishti fell as far as the fixed range: {pct(tracker_min)} vs {pct(split_min)}."). When the tracker never dips (`findRecovery` returns −1), show "did not drop below target" instead of "counting…" forever. Add a test that renders a copy of `crisis_replay` with `tracker_min_coverage` ≥ `split_min_coverage` and asserts the honest caption.
2. `src/pages/Calibration.tsx:11` adds a 99% stop (0.01) that W2.4 does not list; the backend evaluates and nests only `eval.alphas` = [0.2, 0.1, 0.05]. Use exactly those three, and log a CONTRACT_REQUESTS entry asking for `eval.alphas` in `/config`. Test that the slider has 3 stops.
3. `src/pages/Batch.tsx:44` hardcodes "Not a 90% promise." (W2.5: labels follow store alpha). Say "No coverage promise." or use `pct(1 − submittedAlpha)`; test with alpha 0.05 that "90%" does not appear.
4. Cold commands (AGENTS §4.3, W). `src/components/ConfigPanel.tsx:14,183-187` hardcodes the fixture's `nbfc_mult=3.0` command and shows it only for that one field. Every locked field must show its own override command: derive it from the key with the `YUBI__section__key` syntax and the field's value, and log a CONTRACT_REQUESTS entry for an exact per-field `command`. Test that each cold row shows a command containing its key.
5. `src/state/store.ts:21-24`: once `previousHash` is set, `recordResponseMeta` drops every response whose hash differs, so in live mode a change made elsewhere (another tab, a rollback via API, a restart) never reaches the status bar or the hash-keyed queries (AGENTS §3). Drop only responses whose hash equals `state.previousHash`. Test that after an apply, a response carrying a third hash updates `meta.config_hash`.
6. No Vitest test covers Esc or focus return (W2.7; AGENTS §6; the rest of web-c2 item 1). Only the non-CI Chrome script `.codex/check-c2-browser.mjs` does, and the C5 ✓ "tests cover … keyboard dismissal" only matches the Toast test. Add `App` tests in fixtures mode: Live config button → Esc closes the drawer and focus returns to the button; "/" opens search → Esc closes it; `?tour=1` → Esc removes the `tour` param.
Non-blocking:
- After a rollback `alpha` becomes null, and `App.tsx:62-64` re-sets it only when the configured value changes (a rolled-back lot-size change leaves it null). Set alpha from each `/config` response.
- `Crisis.tsx:119-120` "Trades since shock" always shows "—", which is a placeholder; hide it until the contract has the count. Recovery is detected as `>= target`, but the backend counts recovery as within 2 pp (§3.13).
- The "Sample data" tags (Home, Bond, Calibration, Batch) show in live mode too. Batch issuer names come from unpaged `/bonds`, which is only the first page in live mode (C6).
- Still open from c2: fan horizons with a null band are dropped silently (`Bond.tsx:116`); trade history is hidden when the band is null (`Bond.tsx:150`); `Chart` forces `animation: false` and the price does not count up; `Home.tsx:51,54` interpolates raw numbers and its null crisis copy differs from W2.4 (C7).
- Tour (C7): steps differ from W2.6, and the `config` anchor sits inside the closed dialog.
- Owner to confirm two approvals recorded only by Codex: the disabled AA-only preset, and moving the pushed tag `web-c2` from b0138d3 to 9372f0d.
- Visual parity: `config-panel` and `crisis-shock` at 1366×768 closely match the mockups. Tiers use icon + word + colour, never coral.
AI bugs Codex should log: the unconditional crisis captions (item 1); the hardcoded "90%" NAV label (item 3); the hash guard that ignores newer config hashes (item 5).

## Web audit web-c4: FAIL
Tag `web-c4` = 85e654d · scope OK.
Checks: lint ✓ / typecheck ✓ / test ✓ (64 passed) / build ✓ / initial JS 154.8 KB gzip (ECharts lazy 190.6 KB)
Blocking: crisis captions are not honest when the tracker does no better (web-c5 item 1). Also fixes the c3 test timeout by mocking `chartRuntime` (W-9).
Non-blocking: the "Trades since shock" placeholder tile; recovery is detected at `>= target`, not within 2 pp; one chart instance with two grids, RAF clock, speed/scrubber/jump and reduced motion all match §W.
AI bugs Codex should log: none beyond web-c5.

## Web audit web-c3: FAIL
Tag `web-c3` = f049050 · scope OK.
Checks: lint ✓ / typecheck ✓ / test ✗ (62 passed, 1 failed: `C3Pages.test.tsx` "loads contract results…" times out at 5 000 ms on a clean clone, run alone or in parallel) / build ✓ / initial JS 152.4 KB gzip
Blocking: the red test makes the WEB_PROGRESS ✓ "63 Vitest tests" false (C10); it was fixed at c4 (W-9). Also the 99% slider stop (web-c5 item 2) and the hardcoded "90%" NAV label (web-c5 item 3).
Non-blocking: CoverageTable, TestCard (DM rule per W2.5) and Toast were added with tests, closing web-c1 item 2. The batch parser covers header, blank lines, line numbers and the 5 000-row limit.

## Web audit web-c2: FAIL
Audited 2026-12-04 · tag `web-c2` = b0138d3 (the later untagged commit 4f867ea was not audited) · scope OK: `main...web-c2` lists only `src/web/**` and `.codex/**`; generated `types.gen.ts` is identical to a fresh `openapi-typescript` run.
Checks: lint ✓ / typecheck ✓ / test ✓ (37 passed, 8 files) / build ✓ / initial JS 103.2 KB gzip (ECharts lazy chunk 190.6 KB)
Blocking:
1. No page-level tests. Nothing renders `Home` or `Bond`; the quote tests in `src/api/fixtures.test.ts` only check fixture lookups, and `PriceHero`/`QuoteChecker` tests cover components the app never uses. Removing the Bond quote UI, its marker or the insufficient state would fail no test, so the C2 claim "Tests cover all four quote verdicts" is false for the UI. Add W2.7 tests that render `Home` and `Bond` from fixtures: skeleton on first load; error panel + Retry on a failing request; the 404 EmptyState; insufficient fixture → "No interval" text, no band, Challenge tier; rich → marker on the right and "38 bp rich"; inside → marker inside; cheap → marker on the left; no_band → no marker; Esc closes the search dialog. The Testing Library/jsdom/axe devDependencies now uncommitted in the worktree are named in PSEUDOCODE W2.7; record that justification in WEB_PROGRESS (or the owner's OK) in the same commit.
2. Dead or duplicate code. Delete `src/hooks/useApi.ts` (replaced by `api/hooks.ts`), `src/components/QuoteChecker.tsx` and its tests (replaced by `BondQuote`; its `gap` is a price difference labelled "bp"), `src/components/ComponentPreview.tsx` (no route) and the unused `configOpen`/`setConfigOpen` in `src/state/store.ts`. In `src/pages/Bond.tsx:114-120`, render the kit `PriceHero` (fix it first, see web-c1 item 1) and drop the inline copy; in `FixturePanel.tsx:11-15` reuse `ErrorPanel`.
3. In `src/pages/Bond.tsx:3,25,41`, the quote checker imports `fixture`/`recordedQuote` directly, so live mode would still read fixtures. Add `post()` to `src/api/client.ts` (fixtures branch → `recordedQuote`), a `useQuoteCheck` hook in `src/api/hooks.ts`, and send a `QuoteCheckIn` body including the page's `date` and `alpha`. Add a test that live mode calls `fetch("/v1/quotes/check", POST)`.
4. Alpha is not wired (W2.0, W2.4, W2.5). `store.alpha` is never loaded from `/config`, and `Bond.tsx:86` omits `&alpha=`. Load `conformal.alpha` from `/config` into the store and add it to the valuation and quote requests. Test that changing store alpha changes the request path.
5. Numbers formatted outside `lib/format.ts` (W2.1, Part C5): `Charts.tsx:85` (raw heatmap spread, and change with an ASCII "-"; use `bp(change, true)` for the U+2212 minus), `Home.tsx:80` (`toLocaleString`), `App.tsx:26` (pipeline seconds), `Bond.tsx:109,117` (days text, interval level), `Valuation.tsx:64` (EvidenceList days; use `days()`), `Charts.tsx:35,56` (fan axis labels, waterfall tooltip). Add the missing formatters with unit tests.
6. Hardcoded fixture ISIN `INE9Q1A07NN2`: `Home.tsx:29` always falls back to it, and `Bond.tsx:10` (`featuredBond`) gates the sample quotes on it. Per W2.4, use `lastIsin`, then `top_movers[0]`; show the sample-quote buttons only when `mode() === "fixtures"`.
7. `src/App.tsx:30-63` packs the whole App component, and `TourOverlay`, into 1–2 000-character lines; `src/styles.css` is written the same way. Reformat to one statement or JSX element per line so the owner can read and explain it (AGENTS §6, "looks hand-written").
8. The C2 WEB_PROGRESS entry lacks the AGENTS §7 rules checklist (✓/✗ with file references) and the Part C C1–C10 self-audit. Paste both in the next entry.
Non-blocking:
- Tour (C7): `TourOverlay` captions differ from W2.6, the step is not in `?tour=n` (c0 had this), there are no anchors or highlighting, the kit `TourStep` is unused, and Home's "Start the tour" first jumps to /bond.
- Unknown routes no longer show "Page not found" (regression from c0). The status-bar hash has no copy-on-click.
- Polish: the price does not count up; `Chart` forces `animation: false`; the date picker shows 06/28/2019 instead of "28 Jun 2019"; contributions show raw feature ids ("log1p days since trade"); the curve legend icon for "20 days ago" is orange while the line is grey; the quote sentences omit the level ("versus the 90% interval"); the null crisis tile copy differs from W2.4.
- In `Bond.tsx:102`, fan horizons with a null band are dropped silently; W2.4 asks for a gap plus a note.
- In live mode the valuation query runs with `date=` empty until `/model/info` loads; wait for `asOf`.
- There is no `theme/tokens.ts` or `theme/echarts.ts`, and chart hex values are inline. Tailwind is imported but unused; shadcn is absent; `styles.css` styles pages not yet built.
- The production bundle includes every contract fixture and the fixture code; drop them from live builds at C6.
- The Calibration/Crisis/Batch/Config shells are placeholders (`BatchWorkspace` "Value holdings" has no handler; ConfigPanel Apply is never wired). They are fine untagged, but must not be called done.
- Visual parity with `02-bond.png`/`01-home.png` at 1366×768 is good; tiers use icon + word + colour, never coral.
AI bugs Codex should log: `QuoteChecker.tsx` showed a price difference as "bp" (wrong units); `PriceHero` prints `band.level` raw, so the contract's 0.9 renders as "0.9% interval" (see web-c1).

## Web audit web-c1: FAIL
Tag `web-c1` = 94c6a40, the **same commit as `web-c0`** (no separate C1 commit). The branch began as an orphan root, so `main...web-c1` has no merge base; the tree holds only `src/web/**` and `.codex/**` (scope OK).
Checks: lint ✓ / typecheck ✓ / test ✓ (16 passed) / build ✓ / initial JS 125.4 KB gzip (ECharts lazy 190.6 KB)
Blocking (still open at web-c2):
1. In `src/components/Valuation.tsx` `PriceHero`, the label renders `{band.level}% interval`, but the contract's `band.level` is 0.9. Take the contract `Band`, render `pct`/`Math.round(level*100)` through `lib/format.ts`, and test it with a fixture-shaped band (level 0.9 → "90% interval").
2. The W2.3 kit is incomplete. `TradeHistoryChart`, `CurveMini` and `ContributionList` exist only inline in `Bond.tsx`/`Home.tsx`; extract them as kit components with typed contract props and render tests, including null/empty variants. `CoverageTable`, `TestCard` and `Toast` must exist, with tests, before web-c3 is tagged.
3. The `TierBadge` test (`components.test.tsx:9-11`) only checks a CSS class. Assert the visible word and the presence of the icon for each tier, so removing either fails the test.
Non-blocking: kit props use ad-hoc local shapes, not the contract field names W2.3 lists (e.g. `FanChart {fan}`); `PricedLikeBadge`, `IntervalStrip`, `EmptyState` and `ErrorPanel` were added only at c2.
AI bugs Codex should log: the `PriceHero` level bug above.

## Web audit web-c0: PASS
Tag `web-c0` = 94c6a40 · scope OK (orphan root; only `src/web/**` and `.codex/**` in the tree).
Checks: lint ✓ / typecheck ✓ / test ✓ (16 passed) / build ✓ / initial JS 125.4 KB gzip (ECharts lazy 190.6 KB)
Blocking: none. Vite, exact pins, lockfile, the strict TS flags, the ESLint rules (`no-console`, `no-explicit-any`, `no-unused-vars`), the 5 routes, the config drawer shell, the status bar, the lazy ECharts wrapper and the four scripts are all present; no `any`/`ts-ignore`/`eslint-disable`/`console`; no invented numbers.
Non-blocking (superseded by c2): left sidebar (since replaced by the top bar after the 4 Dec owner decision); ink/muted tokens `#121926`/`#5b6475` instead of `#1C1917`/`#57534E` (fixed in c2); `clsx`, `tailwind-merge` and `lucide-react` are beyond the AGENTS §2 list (shadcn companions; `motion` is Framer Motion), so get the owner's OK on record; no Part C self-audit pasted.
AI bugs Codex should log: none.
