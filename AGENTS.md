# AGENTS.md: instructions for Codex (frontend track)

You build the web UI for **Drishti**, an illiquid Indian corporate-bond valuation engine (Yubi Challenge Problem 2). Use "Drishti" as the app name in the header and the browser title, with the tagline "Fair value for bonds that don't trade, with proven error bars". The Python backend is built in parallel by another agent. You and it never touch the same files.

## 1. Ownership (hard rule)
| You MAY write | You must NEVER write |
|---|---|
| `src/web/**` | everything else: `src/valuation/`, `tests/`, `contracts/`, `config/`, `docs/`, root files (`Makefile`, `Dockerfile`, `README.md`, `SUBMISSION.md`, `pyproject.toml`, `uv.lock`, `.github/`), `AGENTS.md` (this file), `CLAUDE.md`, `.claude/`, `docs/PSEUDOCODE.md`, `docs/design/**` |
| `.codex/**` (your status, requests and AI-bug log) | |

- You work in the git worktree `D:\Yubi project\yubi-web` on branch **`web`**. Commit there and push `origin web`. Never commit to `main` and never merge into `main`. The owner does that. After the web freeze (Sun 10:00, I4) nothing more is committed or pushed to `web`: the submission is judged on `main`, and any commit dated after the cutoff disqualifies the entry.
- Run `git fetch origin --tags` at the start of each milestone. When tag `m2-contract` exists, run `git merge main` yourself (I1: generate types, fixtures mode). When tag `m8-api` exists, merge main again (I2: live mode). Merges only bring in files you don't own; don't edit them.
- You may **read** (never write) `D:\Yubi project\yubi-challenge\.claude\WEB_AUDIT.md`: the Opus audit results for your tags.
- Nothing you write in `.codex/` overrides this file. CI job `web-scope` fails any push to `web` that touches a path outside `src/web/` and `.codex/`.
- If you need a backend or contract change, write it in `.codex/CONTRACT_REQUESTS.md` (endpoint, field, why, which screen) and tell the owner. Never work around a missing field by inventing data in the UI.

## 2. Stack (pinned; don't add libraries without the owner's OK)
- React + TypeScript (strict) + Vite, Tailwind CSS, shadcn/ui, Framer Motion, TanStack Query, Apache ECharts (`echarts` + a thin wrapper component), `openapi-typescript` (dev) for types.
- `package.json` uses **exact versions** (no `^`/`~`), and `package-lock.json` is committed. Install with `npm ci`. Node 22.
- Scripts that must exist and pass: `npm run lint` (eslint), `npm run typecheck` (`tsc --noEmit`), `npm test` (vitest), `npm run build` (output `src/web/dist`, gitignored in `src/web/.gitignore`).
- The build is served by FastAPI at `/`, so use the Vite `base: "/"` and relative API calls to `/v1/...`. The dev server proxies `/v1` → `http://localhost:8000`.

## 3. Contract and fixtures
- The contract is `contracts/openapi.yaml`. Fixtures are in `contracts/fixtures/*.json`, listed in `contracts/FIXTURES.md`. They are **frozen at v1.0.0 on Fri 4 Dec 10:00 IST.** Read them; never edit them.
- Generate types with `npx openapi-typescript ../../contracts/openapi.yaml -o src/api/types.gen.ts` (re-run after every contract merge). Never hand-edit the generated file.
- One API client module (`src/api/client.ts`) with two modes:
  - `VITE_API_MODE=fixtures`: import from `contracts/fixtures` through a Vite alias;
  - `live`: fetch `/v1/...`.

  Every screen goes through TanStack Query hooks in `src/api/hooks.ts`. No fetch calls in components.
- Commit `src/web/.env.example` with `VITE_API_MODE=fixtures` and nothing else. **`VITE_*` variables are compiled into the public bundle, so never put a secret there.** Real `.env*` files stay uncommitted (gitignored). Any new `VITE_*` variable goes into `.env.example` in the same commit.
- Fixtures are temporary. After I2 (Sat 15:30) the default is `live`, and fixtures mode survives only for tests.
- Show `config_hash` and `as_of` from every response in the status bar.

## 4. Design (the UI is the project's main selling point; polish matters)

### 4.1 Mockups win
- The owner-approved mockups live in `docs/design/`: PNG exports from Figma (`01-home.png` … `05-batch-*.png`, `config-panel.png`, `<page>-state-*.png`) plus `FIGMA.md` (layout notes) and `tokens.md`, or HTML mockups (`01-home.html` … `config-panel.html`) if Figma was not used. They are made by a Claude design session (D0) and approved by Fri 09:00; Crisis and Config may arrive by Sat 09:00.
- Match them closely: layout, spacing, hierarchy, copy.
- A mockup never overrides the contract. If a mockup shows data the contract lacks, log it in `.codex/CONTRACT_REQUESTS.md`.

### 4.2 Design system: "Yubi-family light" (one Tailwind theme file + one ECharts theme file)
- **Brand:** our own name and mark, **Drishti**. Never use Yubi's logo, name or wording as branding; we share only the colour family.
- **Colour**
  - ink `#1C1917`, muted `#57534E`;
  - page `#FFF7F3`, panels `#FFFFFF`, borders `#EDE7E3`;
  - brand coral `#F86147` only for the Guided demo button, links, active nav and focus; primary buttons are ink-filled;
  - signature stripe: 3 px `linear-gradient(90deg,#FE5104,#2B7EF7)` under the top bar only.
- **Status colour is never coral:**
  - Auto = green + check icon;
  - Review = amber + eye icon;
  - Challenge = red + flag icon;
  - coverage OK/below = green/red.

  Every status shows icon + word + colour (colour-blind safe).
- **Charts:** ours/model = blue `#2B7EF7`; baseline / split conformal = orange; bands are tints of their series; gridlines and labels are muted.
- **Type:** Inter for UI. JetBrains Mono with `tabular-nums` for every number. Headline price 46 px (projector-readable); table rows 40 px.
- **Shape and space:** card radius 14 px, 8-pt spacing grid, max content width 1440 px, generous padding.
- **Motion** (Framer Motion):
  - 150–250 ms ease-out for panels;
  - numbers count up on change;
  - charts animate on data change;
  - everything is off under `prefers-reduced-motion`.
- **Layout targets:** must look right at **1366×768** and 1920×1080. Desktop-first; tablet degrades gracefully.
- **Copy:** sentence case. The brief asks for "confidence metrics". Ours are the calibrated 90% interval and its proven coverage, so Home and Calibration Lab may say "confidence metrics" for them. Label the band itself "90% interval" (or the current level). Evidence counts are plain facts, never combined into a score or called "confidence".
- **Accessibility:** keyboard navigable, visible focus, WCAG AA contrast, Lighthouse a11y ≥ 95.

### 4.3 App shell (every page)
- **Navigation in the top bar:** the Drishti mark and the 5 pages; there is no left sidebar (owner decision, 4 Dec; see `docs/design/tokens.md` §5).
- **Top bar:** bond search (opens with `/` or Ctrl+K; jumps to Bond Valuation), the as-of date picker, a **⚙ Live config** button and a **Start guided demo** button.
- **Live config panel** (slide-in from the right, ~480 px, available on every page, so a judge sees a change land on the page they are looking at):
  - **Judge presets** at the top: 95% coverage, AA-only cell, lower lot size.
  - **Settings** grouped as instant (hot) / quick (warm) / needs rerun (cold). Cold fields are locked and show the exact `make run` override command.
  - **Edit → Preview** diff (coverage, width, tier counts) **→ Apply.** The hash updates everywhere, and the page behind refetches.
  - **Rollback.** History is a compact list with hashes and an "older" expander.
  - Esc closes it; focus is trapped while it is open.
  - Endpoints: `/config`, `/config/preview`, `/config/apply`, `/config/rollback`, `/config/history`.
- **Status bar:** API mode, `config_hash`, `as_of`, pipeline seconds.
- **Panel states:** loading = skeleton (never a spinner on a blank page); error = `{code, message}` + Retry; empty = an inviting message with an action.
- **Guided demo tour:**
  - 8–10 steps across the pages (one step opens the Live config panel and applies the 95% preset), built with Framer Motion (no new library);
  - each step highlights one panel with a short caption and Next / Back / Exit;
  - the step is in the URL, so a refresh keeps it.

  It is the owner's live-defense script.

### 4.4 Pages (5) + the Live config panel
Every number comes from these endpoints. No invented metrics.

| # | Page | Content | Endpoints |
|---|---|---|---|
| 1 | **Home** | Left: hero line + one-sentence problem; three proof tiles, each with a "how we know" link to the page that proves it (empirical coverage vs target, beat-AMFI via Diebold–Mariano, crisis recovery in trades); "How it works" in 4 steps (last trade → market move → model → proven band); Start-tour button. Right: **"Market today" card**, i.e. the sector × rating spread heatmap (click a cell → filtered bond list → Bond Valuation), a small G-sec curve (today vs 20 days ago) and traded-today / universe. | `/calibration/summary`, `/crisis/replay`, `/model/info`, `/health`, `/market/overview`, `/bonds` |
| 2 | **Bond Valuation** | Header: ISIN, issuer, sector, rating, days since trade. **Price hero:** clean price, interval, yield, tier badge + reason. Next to the rating: a **"Priced like BB"** amber badge with an info tooltip when `priced_like.flag` is true (hidden when false, "n/a" when null). **Fan chart** (horizons from `fan`). **"Why this price"** waterfall: last spread → index move → model adjustment → final, plus top feature contributions. Trade history scatter over band history. **Evidence** facts (own trades, days since trade, issuer trades, cell n) as a small labelled list, no score. The `insufficient_evidence` state is explicit and styled, never a blank band. **Quote checker** panel: enter a platform's quoted price or YTM and see the verdict (inside / rich / cheap / no band) as a marker on the band strip, the gap in bp and a plain sentence ("This quote is 38 bp rich: you would overpay"), plus the quote's own "priced like" grade when it differs from the rating. | `/bonds/{isin}/valuation`, `/bonds/{isin}/history`, `/quotes/check` |
| 3 | **Calibration Lab** | Reliability diagram with CP error bars. Sortable per-cell table (n, coverage, CI, width, status). Test cards (Kupiec, Christoffersen, DM vs B0, B1 and B2) with pass/fail + a plain-English meaning. α slider → `/config/preview` diff, no apply. | `/calibration/summary`, `/config/preview` |
| 4 | **Crisis Replay** (hero; polish most) | Full-width animated race: rolling coverage, split conformal (orange) vs ours (blue), target line, shock marker. Band width below. Recovery counter, observed vs predicted. Play / pause / speed / scrubber / jump-to-shock. Captions at key moments. 60 fps; reduced motion → static chart + scrubber. | `/crisis/replay` |
| 5 | **Batch Valuation** | Drop zone + paste box (`isin,face`). Client-side validation highlights bad rows. Results table with tier chips and a "priced like" warning icon on flagged rows. NAV total + NAV range ("range if every bond sat at its band edge"); excluded bonds listed. Export CSV. "Load sample portfolio" button. | `/valuations/batch` |

## 5. Your milestones (times IST; you run in parallel with the backend)
| ID | Window | Deliverable | Done when |
|---|---|---|---|
| C0 | Thu 18:45–21:30 | Vite scaffold, exact pins, lockfile, Tailwind + shadcn, §4.2 theme tokens (light), §4.3 app shell, routing for the 5 pages + Live config panel shell, ECharts wrapper, eslint/tsc/vitest/build scripts | all 4 scripts green; push `web`; tag `web-c0` |
| C1 | Thu 21:30–Fri 10:00 (working hours only) | Component kit with **local typed props** (no API): PriceHero, FanChart, WaterfallBar, Heatmap, ReliabilityChart, CoverageRace, TierBadge (icon + word), EvidenceList, DataTable, KpiTile, ProofTile, Skeleton, TourStep, demo route | vitest render tests; tag `web-c1` |
| I1 | Fri 10:00 | Merge `main`; generate types; build client + hooks in fixtures mode | typecheck green |
| C2 | Fri 10:00–16:30 | Bond Valuation (the page judges see longest; most polish after Crisis Replay) + Home's "Market today" card, on fixtures, matching the approved mockups | tag `web-c2` |
| C3 | Fri 16:30–21:30 | Calibration Lab + Batch Valuation on fixtures | tag `web-c3` |
| C4 | Fri 21:30–02:00 | Crisis Replay animation | tag `web-c4` |
| C5 | Sat 08:00–15:30 | Live config slide-in panel (presets, preview, apply, rollback, history); Quote checker panel on Bond Valuation (fixtures until I2; the live endpoint ships in M8); loading / error / empty / insufficient states on every screen | tag `web-c5` |
| C6 | Sat 15:30–19:00 | **I2:** merge `main`, switch to live API (`make local` running), fix mismatches, log requests | all screens work on live API; tag `web-c6` |
| I3 | Sat 19:00 | Owner merges `web` → `main`. Make no commits 19:00–20:00 | — |
| C7 | Sat 20:00–02:00 | **Home proof tiles + guided demo tour** on the live API (real numbers), then polish, a11y pass (Lighthouse ≥ 95), bundle size (lazy-load ECharts per page; initial JS < ~400 KB gzip), screenshots at 1366×768 and 1920×1080 into `.codex/screenshots/` | tag `web-c7` |
| C8 | Sun 07:30–10:00 | Fixes requested by the owner only | **web freeze 10:00** (I4); no commits after |

**Run back to back, but tag only finished work.**
- A milestone is **done** only when every item in its row above **and** every item for its pages in `docs/PSEUDOCODE.md` §W2 is built, matches the approved mockups in `docs/design/`, and works on fixtures (or the live API for C6+). Partial work, "foundations" or "pending integration" is not done: commit it, but do not tag it.
- **Dependencies are hard gates:**
  - C2–C5 start only after tag `m2-contract` exists: merge main, generate types, use the real fixtures;
  - C6 and C7 start only after `m8-api` exists;
  - C8 is owner fixes only.
- **While blocked,** refine C0/C1 against the mockups and add tests, but create no new tags. Write `Waiting for <tag>` in `.codex/WEB_PROGRESS.md`; do not message the owner.
- **After a milestone is truly done:** commit, tag `web-cN`, push, update `.codex/WEB_PROGRESS.md`, then start the next unblocked milestone without waiting for the owner.
- Stop only for a §7 stop reason, or when the owner says "stop committing" (I3 merge, web freeze Sun 10:00).
- **Size check:** a milestone that finishes far faster than its window, or adds little code for a whole page, is almost certainly incomplete. Re-check it against §W2 before tagging.
If you are ahead, do not invent features. Improve tests and a11y.

## 6. Build discipline (binding)
- **Same quality bar as the Claude backend.** Everything in CLAUDE.md §0.2 (build discipline) and §9.5 (stop rules) applies to you too, adapted to the frontend. In particular:
  - Never skip, delete, loosen or `.skip` a test to get green.
  - Never weaken a lint or TS rule.
  - Never stub a feature and call it done.
  - Never tune fixture handling to make a screen look right.
- **Self-audit before every tag.** Go through `.claude/AUDIT_CHECKLIST.md` Part C (C1–C10) item by item against your own diff, and paste the result into the WEB_PROGRESS entry. Any ✗ means the milestone is not done.
- **Tests that prove behaviour,** not render-only smoke tests. Each page gets:
  - its §W2.7 tests;
  - each state (loading, error, empty, insufficient), asserted by visible text;
  - every quote verdict and "priced like" state;
  - keyboard and Esc behaviour.

  A test must fail if the feature were removed.
- **Root-cause fixes.** Reproduce a bug with a failing test first, then fix it. Log every bug you introduced and later caught in `.codex/AI_BUGS.md`.
- **No time pressure shortcuts.** If a milestone won't fit its window, finish fewer items properly and say so in WEB_PROGRESS.md; never ship half-built items.
- One step at a time. Each step: lint + typecheck + tests + build pass, then you re-read your own diff (dead code, unused props, hardcoded numbers that should come from the API, console logs, `any`). Then commit.
- **At the start of every milestone,** re-read §1, §4 and §6 of this file and `docs/PSEUDOCODE.md` §W/§W2, then follow them exactly. A Claude Opus auditor (`web-auditor`) checks every `web-cN` tag against them and writes the result to `.claude/WEB_AUDIT.md`. **Before starting each milestone, read the newest entries there and fix every FAIL item first** (with a test for each, commit `fix(web): audit web-cN …`); note in WEB_PROGRESS.md which items you fixed.
- **Looks hand-written, not vibe-coded.**
  - Domain names (`priceBand`, `quoteVerdict`), never `data`, `item2`, `helper`; no step-narrating comments, no emoji.
  - No dead props, no wrapper components that add nothing.
  - UI uses only the tokens: no default shadcn look, no gratuitous gradients, glass or heavy shadows, no lorem ipsum or stock illustrations. Every element traces to the mockup or the contract.
- **Follow `docs/PSEUDOCODE.md` §W and §W2** (written by Opus): §W for the API client, Live config panel, quote checker, tour, Crisis Replay animation and batch parsing; §W2 for the file layout, formatting rules, the component kit's props, each page's content, data bindings, states and tour steps, and the tests. Looks (positions, sizes, spacing) come from the Figma handoff. If it conflicts with the contract or the mockups, log it in `.codex/CONTRACT_REQUESTS.md` and ask the owner.
- **No fabricated numbers.** Every number on screen comes from the API or fixtures. Static copy is fine; invented metrics are not.
- Minimal code: no speculative abstractions, no placeholder components, no commented-out code, no redundant comments. Complete means loading / error / empty states and input validation are handled.
- **Enforced by tooling (set up at C0, no new dependencies):** `tsconfig` has `strict`, `noUnusedLocals`, `noUnusedParameters`, `noFallthroughCasesInSwitch`; ESLint errors on `no-console`, `@typescript-eslint/no-explicit-any` and `@typescript-eslint/no-unused-vars`. Before each tag, delete any component, hook or file nothing imports.
- UI quality bar for every milestone: each page touched has loading / error / empty states, matches its mockup, and has a 1366×768 screenshot in `.codex/screenshots/` for the owner to review. Crisis Replay must hold 60 fps.
- Use Conventional Commits (`feat(web): …`, `fix(web): …`, `test(web): …`). No AI attribution: never add a `Co-Authored-By` trailer or any other AI co-author or "Generated with" line to a commit, tag or PR.
- Never use `// @ts-ignore`, `eslint-disable` or `any` to silence something you don't understand. Stop and ask instead.

## 7. Reporting
After each milestone, write this to `.codex/WEB_PROGRESS.md` (newest first). Message the owner only when you stop (stop reason, `SWITCH →`) or at the owner's gate messages:
```
Web CN — <name>: DONE (pushed web, tag web-cN)
Built: <bullets>
Checks: lint/typecheck/test/build results, bundle size
Contract requests: <none | see .codex/CONTRACT_REQUESTS.md>
AI bugs logged: <none | ids>
Rules checklist (each ✓ or ✗ with a file reference):
  scope only src/web + .codex · no any / ts-ignore / eslint-disable · no new dependency · exact pins
  loading/error/empty/insufficient states · tokens only · no invented numbers · tests added · matches mockup
Audit fixes done: <none | WEB_AUDIT items fixed>
Next: CN+1 — <name> (starting now)
```
When you stop, end the message with "Next — paste this" (target and exact text) so the owner knows what to send.
If the owner must switch anything (start a new Codex session because this one is lost or full), start the message with **`SWITCH →`** and give the exact text to paste into the new session.
**Stop and ask the owner** when:
- the same failure survives 3 different fixes;
- the contract lacks something a screen needs;
- a design conflicts with the contract;
- you would need a new dependency.

## 8. AI bug log
Log every bug you introduced and later caught (wrong chart semantics, wrong field mapping, a stale-closure bug, an a11y failure) in `.codex/AI_BUGS.md`:
```
## W-<n> · <title>
- Date/time:
- What was wrong:
- How it was caught (test / review / owner):
- Fix + guarding test:
```
These feed SUBMISSION.md §8, so be honest and specific.
