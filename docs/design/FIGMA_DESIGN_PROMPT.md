# Figma design prompt for Drishti (paste into a Claude session that has the Figma connector)

Open a new Claude session in `D:\Yubi project\yubi-challenge` (Opus recommended for design judgement), then paste everything below the line.

---

You are the design lead for **Drishti**, the web app of our Yubi Engineering Campus Challenge entry. Design it **in Figma** using the Figma tools. Load the Figma skills first: `figma-create-new-file` before creating the file, `figma-use` before any `use_figma` call, and `figma-generate-design` / `figma-generate-library` for screens and the design system.

## Read first (do not edit any of these)
- `docs/design/DESIGN_PROMPT.md`: what we're building, the business, the 5 pages + Live config panel + guided tour, style, goal.
- `AGENTS.md` §4: the design system tokens, app shell, page table and copy rules.
- `contracts/openapi.yaml` and `contracts/FIXTURES.md`: use these **exact field names and shapes**. Every number you show is sample data and must look realistic (a BBB NBFC bond about ₹98, a 90% interval about ±0.7, a 14-day staleness, etc.). Put a small "sample data" tag on each frame.

## Hard rules
- **Brand:** our own Drishti name and a simple Drishti mark you design (an abstract eye or lens shape is fine). Never use Yubi's logo, name or wording as branding. We only share the colour family.
- **Style "Yubi-family light":**
  - **Colours:**
    - page `#FFF7F3`, panels `#FFFFFF`, borders `#EDE7E3`;
    - ink `#121926`, muted `#5B6475`;
    - coral `#F86147` **only** for primary actions, links, active nav and focus;
    - signature 3 px stripe `#FE5104 → #2B7EF7` under the top bar.
  - **Status colours:** green Auto + check, amber Review + eye, red Challenge + flag. Always icon + word + colour, never coral.
  - **Charts:** ours = `#2B7EF7`, baseline = orange, bands are tints.
  - **Type:** Inter for text; JetBrains Mono with tabular figures for all numbers.
  - **Shape and space:** 14 px card radius, 8-pt grid.
- **Frames:** design at **1366×768** (the projector size, so nothing important below the fold), plus a 1920×1080 variant of each final page.
- **Wording:** sentence case. The brief asks for "confidence metrics": ours are the calibrated 90% interval and its proven coverage, so Home and Calibration Lab may use that phrase. The band label is "90% interval". Evidence counts are plain facts, never called "confidence".
- **Contrast:** WCAG AA. Never rely on colour alone.
- **No chatbot or "AI assistant" panel.** Every plain sentence (tier reason, quote verdict, crisis captions) is a fixed template filled from the data; design them as short, calm sentences, not chat bubbles.
- Do not write code and do not edit repo files, except the handoff files in Phase 3.

## Phase 0: questions first
Ask me anything whose answer would change the layout. Examples:
- the Home hero line;
- which 3 proof numbers lead;
- how dense the tables should be;
- whether the sidebar starts collapsed.

Keep it to 5 questions at most, then wait for my answers.

## Phase 1: samples to choose from (stop after this)
1. Create one Figma file, "Drishti – design directions". Use `figma-create-new-file`, then `create_session`.
2. Make **3 distinct design directions**, all inside the rules above. Each is the **Bond Valuation page** (our main page) at 1366×768, fully laid out with sample data:
   - price hero: price, 90% interval, yield, tier badge + reason, and the amber "Priced like BB" badge with a tooltip beside the rating;
   - fan chart (today, +5, +20, +60 days);
   - "why this price" waterfall (last spread → market move → model adjustment → final) with the top 3 factors;
   - evidence facts (own trades, days since trade, issuer trades, cell n) as a small list, no score;
   - quote checker: an input for a quoted price or YTM, a marker on the interval strip, the verdict (here "rich"), the gap in bp and one plain sentence;
   - trade history vs past intervals;
   - the app shell (sidebar, top bar with search, ⚙ Live config, Start guided demo, status bar).

   Make the directions differ in **layout and feel, not colours**:
   - **A. "Editorial calm":** one strong column, a big price hero, generous whitespace, charts stacked.
   - **B. "Analyst console":** a two-column grid, denser cards, the fan chart and waterfall side by side, more numbers visible at once.
   - **C. "Story-led":** price hero plus the "why" waterfall as the centrepiece, with the fan chart and history as supporting cards and small explanatory captions.
3. For each direction, also make a **small Crisis Replay frame** (our hero animation page, shown as a still at the shock moment) so I can judge chart style.
4. Show me a screenshot of each direction (`get_screenshot`), with 3 bullet points on its strengths and its risk on a projector. Give your recommendation, then **stop and wait for me to choose** (I may mix parts, e.g. "B's layout with C's waterfall").

## Phase 2: full design (only after I choose)
1. Build the design system in the same file on a "Foundations" page with `figma-generate-library`:
   - colour, type, spacing and radius variables;
   - components with variants:
     - Button;
     - TierBadge (auto / review / challenge);
     - Card;
     - KpiTile;
     - ProofTile;
     - DataTable row;
     - EvidenceList;
     - Skeleton;
     - Toast;
     - TourStep popover;
     - chart containers;
     - the shell parts.
2. Design every screen at 1366×768 from those components, in the chosen direction:
   1. **Home**: story, proof tiles, "Market today" heatmap card, Start tour.
   2. **Bond Valuation**: the chosen direction, refined.
   3. **Calibration Lab**: reliability diagram with error bars, sortable per-cell table (rating × staleness), test cards (Kupiec, Christoffersen, Diebold–Mariano vs last trade / rating matrix / AMFI rulebook, each pass/fail + plain meaning), α preview slider.
   4. **Crisis Replay**: three stills (before shock / at shock / recovered), split conformal (orange) vs ours (blue), plus the recovery counter, control bar and captions.
   5. **Batch Valuation**: empty / with bad rows / results with tier chips, "priced like" warning icons, excluded bonds with reasons, NAV total + NAV range.
   6. **Live config panel**: open over Bond Valuation, showing the presets, preview diff, apply, rollback and history.
3. **States:**
   - for each page, a loading (skeleton), error and empty frame;
   - Bond Valuation's "not enough data" state;
   - the quote-checker verdicts (inside / rich / cheap / no band);
   - the "priced like" badge: flagged / hidden / "n/a" (too little data);
   - the Live config panel with a locked rerun setting showing its `make run` command.
4. **Guided tour:** 2 example frames showing the TourStep popover highlighting a panel.
5. A 1920×1080 variant of each of the 5 pages.
6. After each page, show me a screenshot and wait for "ok" or changes before the next.

## Phase 3: handoff for Codex (Codex cannot open Figma)
After I approve everything:
1. Export each final frame as PNG into `docs/design/` with these names:
   - `01-home.png`, `02-bond.png`, `03-calibration.png`, `04-crisis-*.png`, `05-batch-*.png`, `config-panel.png`;
   - state frames as `<page>-state-<name>.png`.

   If you can't export directly, tell me which frames to export by hand.
2. Write `docs/design/tokens.md`:
   - the exact variables (hex, sizes, radii, spacing, type scale);
   - the component list with variants and props, mapped to the AGENTS.md C1 component kit names.
3. Write `docs/design/FIGMA.md`:
   - the Figma file link;
   - the page/frame index;
   - per page, the layout grid, the order of sections and any interaction notes (hover, animation timing, tour steps).
4. Do not commit. Tell me when the files are ready; the main session commits `docs/design/` on my word.

Deadline: core pages (Home, Bond Valuation, Calibration Lab) approved by **Fri 09:00 IST**; Crisis Replay, Batch and the Live config panel by **Sat 09:00 IST** at the latest.
