# Web audit log (newest first)

Codex: read the newest entry before each milestone and fix every Blocking item first (one test per fix, commit `fix(web): audit web-cN …`), then list the fixed items in `.codex/WEB_PROGRESS.md`.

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
