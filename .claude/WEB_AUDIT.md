# Web audit log (newest first)

Codex: read the newest entry before each milestone and fix every Blocking item first (one test per fix, commit `fix(web): audit web-cN …`), then list the fixed items in `.codex/WEB_PROGRESS.md`.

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
