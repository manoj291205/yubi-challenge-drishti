# Drishti frontend progress

## Web C16 — Eligible historical coverage: DONE (pushed web, tag web-c16)

Fixed the single blocking web-c15 audit finding. The history lens now derives its comparable dates, shared spread scale and caught/missed counts from eligible trades. Ineligible prints remain visible as neutral hollow diamonds on the timeline. The caption names their exclusion from coverage.

The regression failed on web-c15 and now checks that a mixed day reads “1 caught, 0 missed”, the ineligible-only date is unavailable in the picker, and an ineligible outlier does not change the lens scale. It also checks the timeline symbols. The Batch NAV range uses crore like the NAV total. All four fan horizons fit above the status bar at 1366×768 on the live verification bond.

### Checks

`npm ci`, lint, typecheck, all 126 Vitest tests and production build passed. Initial JS is 164.80 KB gzip. Chromium and axe passed on Bond and Batch. Captured six `screenshots/c16-*.png` images covering Bond, the focused history and Batch at 1366×768 and 1920×1080.

Contract requests: none. AI bug logged: W-43.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Main-relative diff is limited to `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Clean install, lint, typecheck, tests, build and browser QA passed. |
| C3 Pins | ✓ | Package manifest and lockfile are unchanged. |
| C4 Strictness | ✓ | TypeScript and ESLint passed without suppressions. |
| C5 W/W2 | ✓ | History retains distinct eligible and ineligible timeline symbols. NAV formatting reuses `lib/format.ts`. |
| C6 Contract | ✓ | Coverage marks and the comparison scale use only contract trades marked eligible and their recorded bands. |
| C7 States | ✓ | No eligible matched date yields an empty lens message. Existing page state tests pass. |
| C8 Design | ✓ | Both desktop sizes were reviewed. The four fan rows fit at 1366×768 and the NAV labels match the KPI’s units. |
| C9 Maintainability | ✓ | One eligible-trade map drives dates, scale and counts. The existing lens renderer formats the NAV endpoints. |
| C10 Reporting | ✓ | Audit evidence, scope, tests and screenshots are recorded here. |

Audit fixes done: web-c15 Blocking 1 and the two requested presentation improvements. Next: await the web-c16 audit.

## Web C15 — RangeLens: DONE (pushed web, tag web-c15)

Merged `origin/main` at `cbd2664`. The newest audit, web-c14, passed with no blockers. The owner approved the four contract-backed variants.

- Bond shows the clean-price interval and fair price on the same SVG axis. The quote checker places its marker on that lens and keeps the verdict in the checker. A null band shows the dashed pupil and the insufficient-data message.
- The fan uses the recorded clean-price bounds and today’s fair price as the reference on a shared axis. Historical lenses use recorded spread bands, medians and same-day prints. Filled and hollow dots distinguish trades inside and outside those bands.
- Batch uses a common INR scale across holding rows and a separate scale for the portfolio total. Live config shows the selected bond’s before and after ranges on a shared clean-price axis. Crisis compares recorded tracker and fixed widths on one basis-point scale as playback or scrubbing changes the frame.
- RangeLens opens in 200 ms when the data changes, respects reduced motion, and uses the existing tier tokens and word/icon badges where tiers exist. Crisis widths update directly during playback to keep pace with the chart.

### Checks

`npm ci`, lint, typecheck, all 125 tests in 17 files, and the production build passed. Initial JS is 164.72 KB gzip, and the lazy chart chunk is 190.61 KB gzip. Tests cover proportional widths, exact decimal pupil placement, all quote marker sides, null bands, historical caught/missed dots and pupil-free replay widths.

Chromium and axe verified Bond, the before/after drawer, Batch and Crisis. Browser checks covered a live rich quote, the fan and history, reduced-motion CSS and frame-driven width changes. Replay QA measured 56.6–61.6 fps across the final capture runs.

### Screenshots

Twelve `screenshots/c15-*.png` captures at 1366×768 and 1920×1080 cover Bond, Bond history, the bond config preview, Batch and two Crisis frames. The live Bond capture pairs a 1.70-point current interval with a 9.78-point 60-day interval and a historical date with both a caught and a missed trade. At 1366×768, the separate Bond history capture scrolls to the full horizon and history panels.

Contract requests: the approved variants are documented in `CONTRACT_REQUESTS.md`. Heatmap cells and movers have spread summaries without intervals. AI bugs logged: W-41, W-42.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | The main-relative diff contains only `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Clean install, lint, typecheck, Vitest, production build, Chromium and axe passed. |
| C3 Pins | ✓ | The package manifest and lockfile are unchanged. |
| C4 Strictness | ✓ | Existing TypeScript and ESLint rules passed without suppressions. |
| C5 W/W2 | ✓ | Uses the shared number formatters, W2 quote direction, hash-keyed queries and existing tour anchors. |
| C6 Contract | ✓ | Scales use contract values throughout. The replay width comparison has no pupil and historical bands use spread units. Generated types and fixtures are unchanged. |
| C7 States | ✓ | Existing loading and error regressions pass. Partial and empty fan data, missing history, null bands and the no-band quote are covered. |
| C8 Design | ✓ | The owner-approved SVG replaces range visuals inside the existing panels. Reviewed both desktop sizes, tier labels, history symbols and reduced motion. |
| C9 Maintainability | ✓ | The views share one SVG renderer and one scale implementation. The prior interval strip and fan chart rendering were replaced. |
| C10 Reporting | ✓ | The contract decisions, checks, screenshots and scope are recorded here. |

Audit fixes done: none blocking in web-c14. Next: await the web-c15 audit.

## Web C14 — Pre-submission audit fixes: DONE (pushed web, tag web-c14)

Merged `origin/main` at `b5a5a51` into `web`. The newest audit, web-c13, passed with no blockers.

- Crisis reports the date the tracker first returned within the configured tolerance. The live 95% replay returned within 2 pp on 5 Oct 2018. At the last frame its 86.0% coverage is explicitly shown below the 93.0% recovery threshold.
- The rollback status names the restored config hash and the hash it rolled back from, in visible text and in the accessible group name. The copy button still identifies the current hash.
- Restoring step five opens Calibration with the Live config drawer on the 95% preset. It starts a fresh tour draft if the manual drawer was open and shows when the preset is already active.

### Checks

`npm ci`, lint, typecheck, 117 tests and the production build passed. Initial JS is 162.91 KB gzip, and the lazy chart chunk is 190.61 KB gzip. Chromium verified the reload and preview, dated replay frames, and the rollback with the original config restored. Axe passed on the restored step, Crisis end state and rollback view.

### Screenshots

Four 1366×768 captures in `screenshots/`: `c14-tour-step5-restored.png`, `c14-crisis-within-floor.png`, `c14-crisis-below-floor.png` and `c14-status-rollback.png`. The below-floor screenshot retains the existing tight spacing between the coverage endpoint labels and the axis scale.

Contract requests: none. AI bugs logged: W-38, W-39 and W-40.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | The main-relative changes are confined to `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Install, lint, typecheck, all tests, build and browser QA passed. |
| C3 Pins | ✓ | The manifest and lockfile are unchanged. |
| C4 Strictness | ✓ | TypeScript and ESLint passed without suppressions. |
| C5 W/W2 | ✓ | Crisis uses the shared formatters, the config hash still drives refetch, and tour step five uses its existing anchor. |
| C6 Contract | ✓ | Replay dates and coverage come from the series, tolerance from config, and rollback hashes from the response. |
| C7 States | ✓ | Both Crisis recovery cases and drawer restore are tested. Existing loading, empty and failure tests pass. |
| C8 Design | ✓ | Existing layout and tokens carry the corrected copy. The requested states were inspected at 1366×768. |
| C9 Maintainability | ✓ | The changes reuse the existing config mutation, drawer, status bar and replay phase logic. |
| C10 Reporting | ✓ | Scope, checks, screenshots and fixes are recorded here. |

Audit fixes done: owner-requested Crisis end state, rollback status and step-five restore. Next: await the web-c14 audit.

## Web C13 follow-up — Missing-shock empty state: DONE (pushed web, updated tag web-c13)

Merged `origin/main` at `63f9c1e` into `web`. The newest published audit was web-c12 PASS with no blockers.

- The Crisis page and Home’s Crisis recovery tile show neutral shock-date guidance without Retry when `/v1/crisis/replay` responds with HTTP 404 and code `not_found`. Other errors retain the alert and Retry.
- Added one regression per page. The Home test also covers HTTP 500, a different 404 code and a network failure. Both regressions failed on the old rendering.

Checks: `npm ci`, lint, typecheck, 112 Vitest tests and production build passed. Initial JS is 162.59 KB gzip. Chromium verified both empty states at 1366×768 and 1920×1080, axe passed, and both pages still offered Retry for a 500 response.

Contract requests: none. AI bug logged: W-37.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Main-relative diff is limited to `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Clean install, lint, typecheck, tests, build and Chromium checks passed. |
| C3 Pins | ✓ | Package manifest and lockfile are unchanged. |
| C4 Strictness | ✓ | Existing strict rules passed without suppressions. |
| C5 W/W2 | ✓ | Dashboard title, replay loading panels and generic error behavior remain covered. |
| C6 Contract | ✓ | Uses the replay endpoint’s existing HTTP status and structured error code. |
| C7 States | ✓ | Both empty states have regressions, and real errors continue to show Retry. |
| C8 Design | ✓ | Crisis reuses the neutral empty panel and Home uses the proof tile’s existing typography. Both fit at the desktop targets. |
| C9 Maintainability | ✓ | Both views share the response check and copy. |
| C10 Reporting | ✓ | Scope, checks and behavior are recorded here. |

Audit fixes done: no blockers in the newest published audit. Owner-requested follow-up complete.

## Web C13 — Data disclosure, crisis measures and Batch freshness: DONE (pushed web, tag web-c13)

Fast-forwarded `web` to `origin/main` at `8e0b264`. The web-c12 audit passed with no blockers.

- Home discloses that the data is synthetic and calibrated to published Indian market numbers. The Home proof tile and Crisis captions distinguish the rolling coverage floors from the count of trades for the tracker quantile to reach its post-shock level. The live capture shows 76.0% vs 60.0% and 178 trades, all from `/v1/crisis/replay`.
- Empty search no longer renders a no-match status. A non-empty search with zero matches still gets feedback.
- Batch checks `/v1/config` when it starts displaying live results, on refocus and every five seconds while visible. A hash change marks the previous result stale and offers revaluation.
- Added six regressions covering the disclosure, Home measures, search status, tour tolerance, the Drishti KPI and external Batch changes. Extended the existing Crisis-caption regression to check both measures on the page.

### Checks

`npm ci`, lint, typecheck, all 110 Vitest tests and production build passed. Initial JS is 162.46 KB gzip, and the lazy chart chunk is 190.61 KB gzip. Chromium and axe passed on Home and Crisis. Crisis playback measured 61.3 fps.

### Screenshots

Recaptured all nine `screenshots/home*.png` files and `screenshots/crisis.png`. Home and its state captures cover 1366×768 and 1920×1080. Market today is below the fold at 1366×768 under the owner-requested stacked order. The 1366×768 Crisis capture shows both captions and separated range-width labels.

Contract requests: none. AI bugs logged: W-34, W-35 and W-36.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Main-relative diff contains only `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Clean install, lint, typecheck, tests, build and browser checks passed. |
| C3 Pins | ✓ | package.json and lockfile are unchanged. |
| C4 Strictness | ✓ | Strict TypeScript and ESLint passed without suppressions. |
| C5 W/W2 | ✓ | Formatting stays in `lib/format.ts`. Batch reuses the hash-keyed query layer and the tour regression uses the existing replay anchor. |
| C6 Contract | ✓ | Coverage floors and trade count come from the replay summary. The current config hash and tolerance come from `/config`. Generated types and fixtures are unchanged. |
| C7 States | ✓ | Existing state tests passed, Home loading/error/empty captures were refreshed, and the Batch stale transition has a regression. |
| C8 Design | ✓ | Existing Home order and Crisis layout were verified in Chromium. The owner-requested copy uses existing styles and the Crisis captions fit at 1366×768. |
| C9 Maintainability | ✓ | Home and Crisis share the floor formatter. The Batch config check reuses its existing request and cache key. |
| C10 Reporting | ✓ | Checks, scope, screenshots and audit fixes are recorded here. |

Audit fixes done: empty search status, non-default tour tolerance test, direct “Stayed within” test and external Batch staleness. Next: await the web-c13 audit.

## Web C12 — Home section order and eye logo: DONE (pushed web, tag web-c12)

Fast-forwarded `web` to `origin/main` at `1f6188d` before the C12 commit. The newest audit, C11, passed with no blockers.

- The 1100px breakpoint set `order: -1` on Market today, and the desktop grid placed the entire card beside the hero. Home now uses one column with four consecutive sections in DOM and visual order: hero, confidence metrics, How it works, Market today.
- The top bar uses the Lucide Eye at the existing 16px size and with the existing colors and `Drishti home` accessible label.
- Added one regression per change. Chromium verified the logo and vertical order at widths 320, 390, 768, 1100, 1366 and 1920. Axe passed on the live Home page.

Recaptured all nine `screenshots/home*.png` files, including loading, error and empty states at 1366×768 and 1920×1080. The requested stack replaces the two-column mockup. At 1366×768, the heatmap and curve extend below the initial viewport. The state captures scroll to the Market today panel to show the corresponding states.

Checks: clean `npm ci`, lint, typecheck, 104 Vitest tests and production build. Initial JS is 162.24 KB gzip, and the lazy chart chunk is 190.61 KB gzip. Contract requests: none. AI bug logged: W-33.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Main-relative changes are confined to `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Clean install, all four scripts, browser order checks and axe passed. |
| C3 Pins | ✓ | Existing Lucide dependency and exact lockfile are unchanged. |
| C4 Strictness | ✓ | Existing TypeScript and ESLint rules passed without suppressions. |
| C5 W/W2 | ✓ | Home continues to use existing formatting and query hooks. |
| C6 Contract | ✓ | No contract, generated type or fixture changes. |
| C7 States | ✓ | Home state tests passed, and loading, error and empty screenshots were recaptured. |
| C8 Design | ✓ | Owner-requested eye mark and stacked section order verified at both desktop targets and narrower widths. |
| C9 Maintainability | ✓ | Removed the extra wrapper and responsive reordering rules. |
| C10 Reporting | ✓ | Scope, test results, screenshot coverage and the visual difference are recorded above. |

Audit fixes done: no blocking findings. Owner-requested C12 changes are ready.

## Web C11 — Crisis audit follow-up: DONE (pushed web, tag web-c11)

Merged `origin/main` at `a0bae9e`, which publishes the C10 PASS audit. No blocking findings were listed. This follow-up covers only the four owner-requested items.

- The Crisis announcement reports when coverage returned to the configured tolerance. The sidebar labels the observed tracker count as trades to the post-shock quantile level and keeps fixed-range coverage recovery in its own group.
- The range-width labels now use a spaced legend, with the end labels removed from the width chart. Recaptured `screenshots/crisis.png` at 1366×768 against the live API and verified the label rectangles do not overlap. Only this README image was recaptured.
- Added one regression each for the recovery caption, equal-width labels, direct exact rendering when paise exceed the safe-integer range, and singular “1 percentage point” formatting.

Checks: clean `npm ci`, lint, typecheck, all 102 Vitest tests and production build passed. The live Chromium capture passed axe and measured 59.0 fps. Initial JS is 162.34 KB gzip, plus the separate 190.61 KB gzip chart chunk. Contract requests: none new. AI bugs logged: W-31 and W-32.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Main-relative changes are confined to `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Clean install, all four scripts, live capture and axe passed. |
| C3 Pins | ✓ | Project dependencies and lockfiles are unchanged. |
| C4 Strictness | ✓ | Existing TypeScript and ESLint rules passed without suppressions. |
| C5 W/W2 | ✓ | Replay still uses the configured tolerance and shared formatting. Coverage recovery and quantile adaptation are labeled separately. |
| C6 Contract | ✓ | The display uses the existing coverage, width and summary fields. Contract, generated types and fixtures are unchanged. |
| C7 States | ✓ | Existing replay loading, error, empty and keyboard tests passed. |
| C8 Design | ✓ | Reviewed the README capture at 1366×768. The range-width values are distinct even where the traces are close. |
| C9 Maintainability | ✓ | The width legend uses existing series colors and formatting. |
| C10 Reporting | ✓ | Test results, visual changes and scope are recorded above. |

Audit fixes done: the selected C10 recovery wording, README label overlap and two missing regression tests. Web frozen after `web-c11`.

## Web C10 — Final quote fixes and README screenshots: DONE (pushed web, tag web-c10)

Merged `origin/main` through `b3f8483`, including `9bc0f2b` for the Docker `libgomp1` fix and the published C9 audit. The audit passed with no blocking findings and independently verified another live recovery tolerance.

- C9 already resolved the recovery tolerance finding. Its regression verifies that `crisis.recovery_tol = 0.03` from `/config` changes the recovery floor to 92% at a 95% target and shows “3 pp.”
- The rich quote example offsets the live upper band in integer paise and submits an ungrouped decimal string. A regression submits and resubmits a large price without losing paise. The headline price uses exact decimal display when its value exceeds safe integer paise.
- The rich verdict chip and sentence show the same unsigned gap. A regression checks the rendering of a −2.71 bp response.

README captures at 1366×768: `screenshots/home.png`, `bond.png`, `calibration.png`, `crisis.png`, `batch.png` and `live-config.png`. Captured from the production frontend served by the merged FastAPI backend. Bond shows a real rich quote, Batch shows the valued sample, and Live config shows an unapplied 95% preview. The live sample differs from mockup figures, and the Crisis width labels overlap where the series finish close together.

Checks: clean `npm ci`, lint, typecheck, 98 Vitest tests and production build passed. Live Chromium and axe passed on all six capture views. Crisis playback measured 61.0 fps. Initial JS is 162.19 KB gzip, plus the lazy chart chunk at 190.61 KB gzip. Contract requests: none new. AI bugs logged: W-29 and W-30.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Only `src/web/` and `.codex/` differ from the merged main tree. |
| C2 Checks | ✓ | Clean install, all four scripts and six live capture checks passed. |
| C3 Pins | ✓ | Exact dependencies and lockfiles are unchanged. |
| C4 Strictness | ✓ | Existing strict TypeScript and ESLint checks passed without suppressions. |
| C5 W/W2 | ✓ | Shared formatting and the existing quote request, verdict and tour anchors remain in use. |
| C6 Contract | ✓ | Backend fields, generated types and fixtures are unchanged by C10. |
| C7 States | ✓ | Existing state coverage passed alongside the quote and recovery regressions. |
| C8 Design | ✓ | Reviewed the six requested captures at 1366×768. Live-data differences are documented above. |
| C9 Maintainability | ✓ | The quote example and price display share exact paise conversion. |
| C10 Reporting | ✓ | Audit scope, regression evidence, screenshot names and bundle sizes are recorded here. |

Audit fixes done: the requested remaining C8 quote findings. C9's configured recovery tolerance was verified. Web frozen after `web-c10`, with further changes limited to blocking audit findings.

## Web C9 — Configured Crisis recovery tolerance: DONE (pushed web, tag web-c9)

Fixed the owner-selected non-blocking C8 finding. Crisis Replay and the Guided Demo now read `crisis.recovery_tol` from `GET /config`. Both coverage series use it for the recovery floor, and the recovery heading, captions and tour copy format the same value in percentage points. The legacy frozen configuration fixture lacks the field and retains its original two-point replay. Live responses without a valid tolerance keep the recorded summary and show generic recovery copy.

Checks: clean `npm ci`, lint, typecheck, 96 Vitest tests and production build passed. The new regression proves that a configured 0.03 tolerance recovers at 92% for a 95% target and displays “3 pp.” Chromium verified the live two-point configuration in the replay and tour. Axe reported no violations, and live playback measured 58.4 fps. Initial JS is 162.10 KB gzip, plus the separate 190.61 KB gzip chart chunk.

Visual review: `screenshots/c9-crisis-recovery-*.png` at 1366×768 and 1920×1080. With the live tolerance at two points, the reviewed layout and recovery wording match the C8 presentation. Live chart data differs from the design sample and coincident labels can overlap.

Contract requests: none new. AI bug logged: W-28.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Main-relative changes are limited to `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Clean install, all four scripts, live browser and axe passed. Bundle sizes recorded above. |
| C3 Pins | ✓ | Project dependencies and lockfiles are unchanged. |
| C4 Strictness | ✓ | Existing TypeScript and ESLint settings passed with no new suppressions. |
| C5 W/W2 | ✓ | Uses the existing hash-keyed config query, shared formatting and existing tour anchors. |
| C6 Contract | ✓ | Live threshold comes from the existing config field. Contract, generated types and fixtures are unchanged. |
| C7 States | ✓ | Existing replay loading, retry and empty tests pass, alongside the new threshold regression. |
| C8 Design | ✓ | Reviewed the recovery panel at both required viewport sizes. |
| C9 Maintainability | ✓ | One config reader and one percentage-point formatter serve the replay and tour. |
| C10 Reporting | ✓ | The compatibility fallback, test evidence and visual differences are recorded above. |

Audit fixes done: the C8 hardcoded recovery tolerance item. Ready for the owner's final merge.

## Web C8 — Owner-requested audit fixes: DONE (pushed web, tag web-c8)

Merged `origin/main` at `62e31fa` into `web`, including M10 Docker and E2E commit `47b21f7` and the ADRs. The C7 audit had no blocking findings. C8 changes are limited to the owner's list.

- Bond quote copy uses “an” before AA, A and A+. The guided example checks a price ₹0.10 above the live upper edge. The QA bond's upper edge was ₹98.11, and the ₹98.21 quote returned 3 bp rich.
- Calibration consistently shows one decimal place for error comparisons. Missing fan horizons keep their time-axis position and show “no band” alongside the chart.
- Crisis recovery uses the backend rule of reaching target minus two percentage points after a dip below that floor. Step seven explains this rule.
- After rollback, Batch identifies the previous result as stale and its bands as previous value ranges. Revaluing submits the same holdings under the restored settings.
- Charts use a 200 ms transition outside Crisis playback. The headline bond price counts up, with the exact price available to assistive technology. Reduced motion skips both effects.

Checks: clean `npm ci` · lint · typecheck · 95 Vitest tests · production build · 16 Python E2E and hosting tests · live Chromium and axe on the guided flow. Live replay measured 60.3 fps. The browser verified the rich marker, stale Batch state, successful revaluation at 90%, restored config hash and reduced-motion controls. Initial JS is 161.90 KB gzip, or 352.51 KB with the lazy ECharts chunk. The Python tests exercised the merged hosting path. The Docker image itself was not run locally because the Docker daemon was unavailable.

Lighthouse desktop accessibility scored 100 on all five live routes. Performance scores were 99 (Home), 91 (Bond), 90 (Calibration), 89 (Crisis) and 99 (Batch).

Visual review: `screenshots/c8-*.png` at 1366×768 and 1920×1080. The rich quote uses the live bond and the live verdict, and the stale Batch state has a dedicated heading and revaluation action. At 1366×768 the quote verdict is visible above the status bar, with the final flag line below the fold. The live numbers and viewport differences recorded in C7 still apply.

Contract requests: none new. AI bugs logged: W-22 through W-27.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | The main-relative diff contains only `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Clean install, lint, strict typecheck, Vitest, build, Python E2E and live browser QA passed. |
| C3 Pins | ✓ | Project dependency versions and lockfiles are unchanged. |
| C4 Strictness | ✓ | Existing TypeScript and ESLint settings passed with no new suppressions. |
| C5 W/W2 | ✓ | Uses shared formatting, a real quote request, hash-based stale state and the approved tour anchors. |
| C6 Contract | ✓ | No generated types or fixtures changed. The tour quote input comes from the live band edge, and the API returns the verdict. |
| C7 States | ✓ | Existing loading, retry, empty and insufficient states remain covered. Added mixed-horizon and stale-result behavior checks. |
| C8 Design | ✓ | Compared the affected screens at both sizes. Live values and requested copy, gap and stale-state differences are noted above. |
| C9 Maintainability | ✓ | Changes reuse the existing formatters, chart wrapper, motion dependency and API hooks. |
| C10 Reporting | ✓ | Build size, motion checks, QA captures and the local Docker limitation are recorded. |

Audit fixes done: all seven requested C8 items. Ready for the owner's final merge.

## Web C7 — Live proof tiles and guided demo: DONE (pushed web, tag web-c7)

Fast-forwarded `web` to the owner's integration commit `a19e1fe`. The Home proof tiles read the live calibration summary and crisis replay for empirical coverage, the test trade count, the Diebold–Mariano results including AMFI, and observed, predicted and fixed-range recovery. Each tile links to the page that shows the underlying evidence.

The nine-step tour follows the approved sequence and restores the current step from its URL. It checks the current bond's fair price against the live quote endpoint, previews the 95% preset, applies it through the drawer on explicit confirmation, and shows the refreshed Calibration figures and hash. The replay starts at the shock and the recovery recap shows the full recorded series. The Batch step values the sample portfolio with the active config. The tour can restore the previous config after completion.

Checks: clean `npm ci` · lint · typecheck · 87 Vitest tests · production build · live Chromium tour and axe on all nine steps. Live Crisis playback measured 60.7 fps. The browser run restored the starting config and verified its hash. Lighthouse desktop accessibility was 100 on all five live routes. Desktop performance scores were 99 (Home), 92 (Bond), 90 (Calibration), 89 (Crisis) and 99 (Batch). Initial JS is 159.10 KB gzip, and the lazy ECharts chunk is 190.61 KB gzip. Both assets together are 349.71 KB gzip.

Visual review at 1366×768 and 1920×1080: see `screenshots/c7-*.png`. The figures, issuer and scenario outcomes come from the live server and differ from the mockup samples. Home uses named proof tiles, a curve legend and live heatmap changes. Step five overlays Calibration so the updated KPIs are already in view after Apply. It highlights the preset and preview together. Per-bond comparison remains available when a bond is in view. The live sample portfolio had no left-out holdings in this run. Replay traces with equal values can overlap.

Contract requests: see `CONTRACT_REQUESTS.md` for cold fields absent from the live config view and the replay trade count. AI bugs logged: W-18 through W-21.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Main-relative changes are confined to `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Clean install, all four scripts, live browser checks and both viewport captures. Initial and lazy bundle sizes recorded above. |
| C3 Pins | ✓ | Exact project dependencies and the lockfile are unchanged. |
| C4 Strictness | ✓ | TypeScript and ESLint checks passed with the existing strict rules and no suppressions. |
| C5 W/W2 | ✓ | `Home.tsx` uses formatters and the recorded DM outcomes. The browser check exercises tour anchors, live quote, explicit Apply, refetch and rollback. |
| C6 Contract | ✓ | Generated types and fixtures are unchanged. Proof and tour results use the existing contract and logged workarounds. |
| C7 States | ✓ | Existing fixture loading, retry, empty and Bond insufficient cases remain covered. The tour waits for the target panel and allows progress if it is unavailable. |
| C8 Design | ✓ | Compared Home and the tour scenes at both sizes. Live-data and presentation differences are recorded above. |
| C9 Maintainability | ✓ | Tour actions reuse the existing query hooks, drawer, quote checker and Batch valuation. |
| C10 Reporting | ✓ | QA evidence, contract gaps, audit fixes and visual differences are recorded here. |

Audit fixes done: no C6 blockers. Addressed the requested non-blocking items by preserving text in cold rerun commands through Make's shell expansion, removing the unsupported “Trades since shock” tile, and showing ISIN beside the issuer in Batch rows. Home also shows the fixed-range recovery comparison.

Next: C8 only for fixes requested by the owner.

## Web C6 — Live API and same-origin hosting: DONE (web-c6)

Merged `origin/main` at `m8-api` (`63b780c`) in `94c7573`. Regenerated the frozen OpenAPI types with no diff. The default frontend and production bundle now use the relative `/v1` endpoints. The test runner retains fixtures and the live build emits no fixture chunks.

Built: paginated live bond selection and Batch issuer lookup, live quote requests, server-provided Calibration slider levels, config preview/apply/rollback, and before/after bond ranges read from the valuation endpoint without changing the active config. The server classifies lot size as cold, so that preset shows a rerun command.

Contract requests: see `CONTRACT_REQUESTS.md`. Hosting commit `955d36e` was merged in `4a571db`. FastAPI on port 8000 serves the built HTML at `/`, `/bond`, a real ISIN deep link, `/calibration`, `/crisis` and `/batch`. Compiled JavaScript, CSS and fonts load. Missing assets and API routes return 404, and `/v1/health` returns live JSON.

AI bugs logged: W-17.

Checks: clean `npm ci` ✓ · lint ✓ · typecheck ✓ · 83 Vitest tests ✓ · production build ✓ · Chromium and axe through FastAPI on the same origin ✓. Home heatmap selection, a live quote, live calibration, crisis playback, batch valuation with issuer metadata, preview ranges, apply and rollback passed. Captures use 1366×768 and 1920×1080. Initial JS is 158.16 KB gzip and the lazy chart chunk is 190.61 KB gzip.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Main-relative changes are under `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Clean install, all four scripts, direct HTTP checks, and production browser QA passed. |
| C3 Pins | ✓ | Existing exact pins and lockfile retained. |
| C4 Strictness | ✓ | TypeScript and ESLint rules unchanged. |
| C5 W/W2 and hosting | ✓ | Live calls use the shared API boundary. FastAPI serves the same-origin frontend, and Chromium verified config-hash updates, refetch and rollback. |
| C6 Contract | ✓ | Frozen types regenerated unchanged. C6 requests are recorded in `CONTRACT_REQUESTS.md`. |
| C7 States | ✓ | Fixture regression suite retained, and live flows verified through FastAPI. |
| C8 Design | ✓ | Live captures compared at both sizes. Actual issuer names, price data, statuses and config classes differ from mockup values. Coincident live replay traces can overlap their direct labels. |
| C9 Maintainability | ✓ | Shared paginated catalog, mode-specific fixture loading and typed config preview queries. |
| C10 Reporting | ✓ | The resolved hosting gap and same-origin verification are recorded. |

Audit fixes done: the six C5 blockers were addressed before the M8 merge. No newer frontend audit was present at C6 preflight.

Next: C7 — guided demo and polish.

## Web C5 audit follow-up — six blocking items fixed

Merged `main` through `m6-conformal` in `0c1d984`. Regenerated the OpenAPI types with no diff. The frontend remains in fixtures mode.

| Audit item | Fix and regression test |
|---|---|
| 1 · Crisis replay | Reports equal and worse drawdowns and distinguishes coverage that never fell below target. Tested with copies of the frozen replay in `Crisis.test.tsx`. |
| 2 · Calibration | Uses only the 80%, 90% and 95% evaluated stops. Tested in `CalibrationStops.test.tsx`. Requested `eval.alphas` in `/config`. |
| 3 · Batch | The edge-to-edge NAV range states that it makes no coverage promise. `C3Pages.test.tsx` verifies the holding interval at submitted alpha 0.05 and the absence of the old 90% copy. |
| 4 · Cold settings | Derives a command from each locked field's key and current value. `ConfigPanel.test.tsx` checks all four commands. Requested exact per-field commands in `/config`. |
| 5 · Config metadata | Ignores the previous hash and accepts a third hash. Tested in `store.test.ts`. |
| 6 · Keyboard | `App.test.tsx` covers Escape in Live config, search and the URL-backed tour. It checks search input focus and return focus to Live config. Native dialog handling also passed in Chromium. |

Checks: lint ✓ · typecheck ✓ · 80 Vitest tests ✓ · build ✓ · C2–C5 Chromium and axe ✓. Updated the affected captures at both 1366×768 and 1920×1080. Initial JS 159.18 KB gzip.

Contract requests: the existing batch elapsed-time, calibration spread-width and config per-bond range workarounds remain in use. The rich quote keeps its recorded false flag and identifies it as such. No quote fixtures were added or edited.

AI bugs logged: W-12 through W-16. The original milestone tags identify their published snapshots. C6 waits for `m8-api`.

## Web C5 — Live config and panel states: DONE (web-c5)

Built: the keyboard-trapped drawer, coverage and lot-size drafts, automatic preview, Apply, hash-triggered query refetch, rollback, history and locked settings. Loading, failure and empty states retain their panel context. The fixture quote checker still covers the four recorded verdicts and all three Priced-like states.

Checks: clean `npm ci` ✓ · lint ✓ · typecheck ✓ · 69 Vitest tests ✓ · build ✓ · Chromium C5 interactions, axe and all five page-state captures ✓. The preceding branch-wide browser pass also verified C2–C4 and measured 60.7 fps on Crisis Replay. Initial JS 158.92 KB gzip and lazy charts 190.61 KB gzip. Drawer and state captures are in `screenshots/` at 1366×768 and 1920×1080. State scenes use intercepted fixture responses in the QA script.

Contract requests: see `CONTRACT_REQUESTS.md`. The owner approved showing the AA-only preset as unavailable because the frozen config view has no rating filter. The 95% preset has recorded preview/apply/history fixtures and can roll back to the baseline hash. The subsequent Bond and Calibration requests use the new alpha, for which no complete evaluation is recorded. Unsupported previews and valuations show their corresponding failure or empty state.

Visual differences: config preview width is in bp, and it omits the mockup’s individual-bond diff. Locked settings use the fields in the contract and the recorded command. State fixtures begin without a prior response, so Bond and Batch errors do not show the artwork’s retained valuations or portfolio totals. The Bond error is a shared valuation panel, and Batch preserves the submitted editor alongside Retry.

AI bugs logged: W-10 and W-11.

Rules checklist: ✓ scope in `src/web/` and `.codex/` · ✓ strict TypeScript and ESLint with no suppressions · ✓ exact dependency pins and unchanged lockfile · ✓ loading, error, empty and insufficient states · ✓ style tokens and fixture-backed numbers · ✓ regression tests in `ConfigPanel.test.tsx` · ✓ approved layout comparisons and differences documented above.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Changes only under `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Pinned install, strict checks, fixture interaction and viewport QA. |
| C3 Pins | ✓ | Existing approved exact test pins retained. |
| C4 Strictness | ✓ | TS and ESLint rules unchanged. |
| C5 W/W2 | ✓ | The owner approved the unavailable AA-only preset. A behavior test verifies the explanation and that the disabled control sends no request. Coverage preset, preview, apply, rollback, history, refetch and focus behavior are implemented. |
| C6 Contract | ✓ | Config actions use typed fixture responses and published history. Missing values are documented. |
| C7 States | ✓ | All five pages have browser state captures. Tests cover drawer load, retry, validation, apply, mounted refetch, history, rollback and keyboard dismissal. |
| C8 Design | ✓ | Both target viewports compared and differences recorded above. |
| C9 Maintainability | ✓ | One API boundary and shared state panels, removed the unwired drawer. |
| C10 Reporting | ✓ | Approval, fixture limitations, design differences, and verification recorded here. |

Audit fixes done: no new published audit findings at C5 preflight.

Next: C6 — Waiting for `m8-api`.

## Web C4 — Crisis Replay: DONE (web-c4)

Built: one chart instance with paired coverage and width plots, rolling target and shock markers, direct series labels, before/shock/recovery phase captions, replay controls, and observed, predicted and fixed-range recovery. The scrubber also works in reduced-motion mode.

Checks: lint ✓ · typecheck ✓ · 64 Vitest tests ✓ · build ✓ · Chromium interaction, reduced-motion and axe ✓ · approximately 60 fps while playing in Chromium · initial JS about 155 KB gzip.

Contract requests: see `CONTRACT_REQUESTS.md`. The frozen replay specifies a 50-trade rolling window. The aggregate recovery counts are recorded, but the per-frame number of trades since shock and a numeric spread-jump caption are unavailable. The chart therefore uses the frozen coverage/width curves and leaves that per-frame count blank. Compared before, shock and recovered captures at both viewport sizes. The replay uses a dashed shock marker without the mockup’s shaded background.

AI bugs logged: W-9.

Rules checklist: ✓ scoped web diff · ✓ no TS/lint suppressions · ✓ same pinned dependencies · ✓ loading/error/empty scenes · ✓ frozen series and recovery counts · ✓ keyboard, reduced motion and renderer-reuse tests · ✓ both target viewport comparisons.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Only `src/web/` and `.codex/`. |
| C2 Checks | ✓ | All four scripts, Chromium QA and axe. |
| C3 Pins | ✓ | Same exact lockfile from C2 clean install. |
| C4 Strictness | ✓ | Strict TS and ESLint. |
| C5 W/W2 | ✓ | One RAF clock and chart instance, two grids, recovery captions, speed, seek, keyboard and motion preference. |
| C6 Contract | ✓ | Frozen crisis series and summary, missing frame counts recorded. |
| C7 States | ✓ | Replay loading, Retry, empty, missing early coverage and reduced motion covered. |
| C8 Design | ✓ | Figma comparison with recorded-value and chart-background differences above. |
| C9 Maintainability | ✓ | Retired the scaffold and reused the existing chart wrapper. |
| C10 Reporting | ✓ | Checks and fixture gaps listed. |

Audit fixes done: no new findings at C4 preflight. The earlier C2/C1 findings were addressed on the branch.

Next: C5 — Live config and panel states.

## Web C3 — Calibration Lab and Batch Valuation: DONE (web-c3)

Built: contract coverage, width, MAE, CI, interval score, reliability chart and confidence intervals, sortable cells/unions, hypothesis tests and 95% preview. Batch supports CSV upload/drop/paste, inline row errors and filtering, sample valuation, value/NAV ranges, exclusions and CSV export.

Checks: lint ✓ · typecheck ✓ · 63 Vitest tests ✓ · build ✓ · Chromium with axe ✓. Initial JS 152.44 KB gzip, lazy charts 190.61 KB gzip. Used the clean install and unchanged lockfile from C2.

Contract requests: see `CONTRACT_REQUESTS.md`. The batch table shows value rather than mockup clean prices, and reports total server time without a per-bond percentile. Calibration shows width in spread bp and a snapshot date. The 95% preview uses values from the frozen preview response. Captures at 1366×768 and 1920×1080 are in `screenshots/`.

AI bugs logged: W-8.

Rules checklist: ✓ scope under `src/web/` and `.codex/` · ✓ strictness and exact pins retained · ✓ fixture-backed values · ✓ states and behavior tests · ✓ tokens and approved page hierarchy · ✓ design differences recorded.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Scoped web-only diff. |
| C2 Checks | ✓ | Tests, build, browser screenshots and axe from the pinned install. |
| C3 Pins | ✓ | Unchanged exact package pins and lockfile. |
| C4 Strictness | ✓ | TypeScript strictness and ESLint unchanged. |
| C5 W/W2 | ✓ | Coverage sorting, DM sign test, preview-only rate slider, decimal-preserving CSV and shared formatters. |
| C6 Contract | ✓ | Typed frozen responses and documented missing variants. |
| C7 States | ✓ | C3 page tests cover loading, retry, empty, inline validation and insufficiency/exclusions. |
| C8 Design | ✓ | Compared the approved Calibration and Batch layouts at both target sizes. Recorded data, supported preview options, and added W2 controls differ from the artwork. |
| C9 Maintainability | ✓ | Typed kit, shared mutation hooks and one CSV parser. Removed the old Batch placeholder. |
| C10 Reporting | ✓ | Checks, gaps and audit fixes recorded. |

Audit fixes done: C1 item 2 now includes CoverageTable, TestCard and a dismissible Toast, with behavior tests. C2 fixes are on `web` at `9372f0d`.

Next: C4 — Crisis Replay.

## Web C2 — Home and Bond Valuation: audit fixes

The owner approved moving `web-c2` from the provisional snapshot `b0138d3` to the audited follow-up `9372f0d`. GitHub reports the updated tag at `9372f0d`.

Built: frozen Home and Bond responses, contract-shaped PriceHero, typed curve/history/contribution components, shared loading/error/empty panels, quote mutation with the current date and alpha, and fixture-only sample controls keyed by ISIN.

Checks: `npm ci`, lint, typecheck, 54 Vitest tests, build, and Chromium interaction and axe checks. Initial JavaScript is about 147 KB gzip. The lazy ECharts chunk is 191 KB gzip.

Contract requests: see `CONTRACT_REQUESTS.md` for missing valuation/history variants and approved mockup gaps.

AI bugs logged: W-2 through W-7.

Rules checklist: ✓ scope under `src/web/` and `.codex/` · ✓ no suppressions or explicit any · ✓ owner-approved exact Testing Library, jsdom and axe dev pins in `package.json` and `package-lock.json` · ✓ ready/loading/error/empty/insufficient states in `pages/` · ✓ status colours and CSS tokens in `styles.css` and `theme/echarts.ts` · ✓ fixture-backed metrics · ✓ behavior tests · ✓ ready and insufficient layouts compared at both viewport sizes.

| Part C item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Frontend diff is restricted to `src/web/` and `.codex/`. |
| C2 Checks | ✓ | Clean install, all four scripts, Chromium and axe. |
| C3 Pins | ✓ | Exact test-only pins approved by owner and required by W2.7. |
| C4 Strictness | ✓ | Strict compiler and lint rules retained. |
| C5 W/W2 | ✓ | Shared number formatters, current date and alpha in quote requests, hash-keyed refetch test, correct quote marker direction. Later config and tour actions remain in C5/C7. |
| C6 Contract | ✓ | Generated contract types and frozen fixtures, with absent cases logged. |
| C7 States | ✓ | Home and Bond state tests, live-mode POST contract test, all four quote verdicts and three Priced-like variants in Chromium, shortcut and Escape checks. |
| C8 Design | ✓ | Ready and insufficient screenshots in `screenshots/`. Fixture values and spread-bp history differ from the artwork. The quote panel starts with input rather than a precomputed verdict. |
| C9 Maintainability | ✓ | Reused PriceHero and ErrorPanel, extracted typed local kit, deleted the old checker, hook and preview page, reformatted stylesheet. |
| C10 Reporting | ✓ | Scope, tests, known visual differences and tag state recorded here. |

Audit fixes done: C2 items 1–8 and C1 items 1–3 for the C2 surface. The remaining C1 kit items (CoverageTable, TestCard and Toast) are assigned to C3.

Next: C3 — Calibration Lab and Batch Valuation.

## Web C2 — Part C re-audit in progress after `32a5c28`

Published `web-c2` points to `b0138d3`, the pre-audit snapshot. Treat that tag as provisional. The table below applies to the follow-up, with no replacement tag published.

| Item | Result | Evidence |
|---|---|---|
| C1 Scope | ✓ | Main-relative frontend changes are under `src/web/` and `.codex/`. |
| C2 Checks | ✓ | `npm ci`, lint, typecheck, 52 Vitest tests, build and Chromium interaction checks passed. Initial JavaScript is 146.07 KB gzip, with ECharts lazy loaded. |
| C3 Pins | ✓ | Existing exact pins and lockfile retained. Inter and JetBrains Mono are bundled from upstream tagged releases with their licenses. |
| C4 Strictness | ✓ | Strict TS flags and lint rules retained. No suppressions added. |
| C5 W/W2 | ✗ | Quote mutation, formatting, marker placement, route-backed tour anchors, and search focus are implemented. Config apply/hash propagation and the later tour actions remain unverified. |
| C6 Contract | ✓ | Recorded Home and Bond values, quote verdicts, and band positions come from frozen fixtures. Contract differences are logged. |
| C7 States | ✗ | Vitest covers loading, error, empty, insufficient, all quote verdicts and all priced-like variants. Chromium covers quote selection and keyboard dismissal. Testing Library and axe are absent from the lockfile and await approval. |
| C8 Design | ✗ | Compared the Home and rich Bond screens at both sizes. Historic bands are in spread bp and use different axes from the mockup. State-frame comparison and accessibility verification are still open. |
| C9 Maintainability | ✓ | Added named verdict and theme modules. Quote requests cross the API client and TanStack Query mutation boundary. |
| C10 Reporting | ✓ | Check results are scoped to the follow-up. C2 remains open under the updated gate. |

No external `WEB_AUDIT.md` was present at preflight. See `AI_BUGS.md` W-2 and W-3.

## Web C2 — Home and Bond Valuation: published before the updated audit gate

- Merged the quote examples from `5d0446c`. Bond now checks the recorded rich, inside, cheap and no-band cases, with the marker on the correct side or at the inverted spread position inside the price band.
- Lint, typecheck, 37 tests and build passed. Initial JavaScript is about 103 KB gzip. The ECharts runtime is lazy loaded.
- Compared Home, Bond and the insufficient-evidence state at both reference sizes. PNGs are in `screenshots/`. Fixture values differ from mocked values. The bond history chart uses spread bp from the contract. The quote checker opens with selectable examples.
- Scope is `src/web/` and `.codex/`; no dependency changes, no source suppressions, no invented data. Tests cover all four quote verdicts and the unavailable history case.
- Audit file absent at preflight. No unresolved quote fixture request. See `CONTRACT_REQUESTS.md` for remaining data differences.
- Next: C3 Calibration Lab and Batch Valuation.

## Web C2 — Home and Bond Valuation: earlier checkpoint

- The approved top bar and tokens were committed separately without a tag. Main is merged. The frontend uses generated OpenAPI 1.0.0 types and frozen JSON responses in fixtures mode.
- Home reads market, calibration, crisis and health fixtures. The market heatmap filters the fixture bond list. Bond opens the requested ISIN and shows the price, waterfall, evidence, fan, history and quote checker. The insufficient fixture shows the point estimate with no interval.
- Compared Home, Bond and insufficient-evidence screenshots at 1366×768 and 1920×1080. Fixture numbers, bond names, heatmap labels and the display units of historical bands differ from the mockups because the contract supplies different values and gives historical bands in spread bp. The curve includes an RMSE caption and legend. The ready Bond frame initially offers a sample quote instead of displaying an already-submitted verdict.
- C2 remains incomplete. The quote sample set cannot demonstrate inside or cheap with authoritative spread gaps. Other Bond samples have no recorded history. The guided tour is still a shell, and the loading/error variants have not received full visual parity review. See `CONTRACT_REQUESTS.md`.
- Audit preflight found no `WEB_AUDIT.md` at either configured location. No milestone tag was created. C3 starts after C2 meets its completion gate. C6 and C7 wait for `m8-api`.

C2–C8 are void. Their previous tags were withdrawn because those commits contain foundations only. The code remains in history. C2 restarts on the frozen M2 fixtures and approved design. C6–C7 wait for `m8-api`; C8 is reserved for owner-requested fixes. No C0/C1 tags will be moved without an audit request.

I1: merged `main` at `4116e25`; generated OpenAPI 1.0.0 types. No `WEB_AUDIT.md` was present at C2 preflight.

## Web C8 — Final verification: VOID (historical foundation)

Built: no additional owner-requested changes; final scope, lint, typecheck, test, build, and forbidden-pattern verification.

Checks: lint ✓ · typecheck ✓ · 32 Vitest tests ✓ · build ✓ · `git diff --check` ✓ · forbidden patterns none · worktree clean. Build output: 129.63 KB gzip initial app chunk, 190.61 KB gzip lazy ECharts chunk.

Contract requests: none. `m2-contract`, `m8-api`, and `WEB_AUDIT.md` were not present during this session, so contract-backed fixture/live verification remains pending backend integration.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: none; `WEB_AUDIT.md` was absent.



## Web C7 — Guided tour and accessibility polish: VOID (historical foundation)

Built: 10-step URL-backed guided tour aligned to Home, Bond, Calibration, Crisis and Live Config anchors; target highlighting/scrolling with reduced-motion handling; dialog Escape handling; and explicit tour anchors on shell panels.

Checks: lint, typecheck, 32 Vitest tests, and Vite build all pass. Initial app chunk is 129.63 KB gzip; ECharts remains lazy-loaded at 190.61 KB gzip.

Contract requests: none. Live fixture data remains blocked on the missing backend tags; no numbers were fabricated.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.

## Web C6 — API mode/status plumbing: VOID (historical foundation)

Built: status bar now reflects the configured fixtures/live mode and shared response metadata (`config_hash`, `as_of`, `pipeline_seconds`); the API hook updates metadata on successful responses.

Checks: lint, typecheck, 32 Vitest tests, and Vite build all pass.

Contract requests: none. `m8-api` is not present, so live endpoint verification could not be claimed; fixture mode remains the honest default.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.



## Web C5 — Config and quote foundations: VOID (historical foundation)

Built: Live Config slide-in content with judge preset and alpha input, explicit unavailable/apply-disabled state, Quote Checker price/yield controls, rich/cheap/inside/no-band verdict logic, and Bond integration.

Checks: lint, typecheck, 32 Vitest tests, and Vite build all pass. No dependency changes.

Contract requests: none. `m2-contract` and `m8-api` are absent, so config mutations and quote responses remain safely unavailable.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.



## Web C4 — Crisis Replay interaction shell: VOID (historical foundation)

Built: typed replay state machine, play/pause/reset, 1×/2×/4× controls, scrubber, completion caption, coverage chart integration, and honest no-data state.

Checks: lint, typecheck, 29 Vitest tests, and Vite build all pass. The ECharts runtime remains lazy-loaded.

Contract requests: none. `m2-contract` is still absent; replay frames are supplied only through typed props.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.



## Web C3 — Calibration and batch foundation: VOID (historical foundation)

Built: client-side batch CSV parser with optional header support, 5,000-row guard, normalized ISINs, line-specific validation errors, Batch workspace, and explicit Calibration/Bond/Batch unavailable states.

Checks: lint, typecheck, 27 Vitest tests, and Vite build all pass. Build output is 126.55 KB gzip for the initial app chunk and 190.61 KB gzip for the lazy ECharts chunk.

Contract requests: none. `m2-contract` is still absent; no sample holdings or valuation metrics were fabricated.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.



## Web C2 — Bond valuation foundation: VOID (historical foundation)

Built: contract-independent API client boundary with fixture/live modes, structured API errors, metadata-aware `useApi`, shared decimal-safe display formatters, interval strip, priced-like badge, reusable empty/error states, and tests for the no-contract state.

Checks: lint, typecheck, 23 Vitest tests, and Vite build all pass. Largest lazy ECharts chunk is 190.61 KB gzip; initial app chunk is 125.47 KB gzip.

Contract requests: none. `m2-contract` is not present; fixture loaders remain explicit and empty, so no response data is invented.

AI bugs logged: W-1.

Rules checklist: scope only `src/web/**` and `.codex/**` ✓ · no `any` / `ts-ignore` / `eslint-disable` ✓ · no new dependency ✓ · exact pins ✓ · loading/error/empty/insufficient states ✓ · tokens only ✓ · no invented numbers ✓ · tests added ✓

Audit fixes done: no `WEB_AUDIT.md` exists in the challenge checkout yet.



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
