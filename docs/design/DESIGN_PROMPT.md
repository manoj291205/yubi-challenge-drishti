# Drishti UI design prompt

Paste this into the design tool (Claude design, or the D0 design session). It is the same spec as `AGENTS.md` §4, set out section by section.

---

## 1. What you're building
A web app called **Drishti** ("vision"). It shows a fair price, and a proven error range, for Indian corporate bonds that rarely trade. It is an entry for the Yubi Engineering Campus Challenge (Problem 2: illiquid asset valuation and uncertainty calibration). Yubi's engineers will judge it in a live 6-minute demo, on a laptop or projector at 1366×768.

## 2. Your business
- **The problem:** India has ~33,000 corporate bonds, but only a few hundred trade on any day. Funds and bond platforms must still price the rest daily. Today that is done with a fixed rulebook (the AMFI/CRISIL waterfall) that gives one number with no honest error bar. In crises (IL&FS 2018, DHFL, TruCap 2025) those prices were badly wrong.
- **What Drishti does:** for any bond on any day it gives:
  - a fair price;
  - a range that real trades fall inside 90% of the time, proven by a backtest;
  - an action tier: Auto (use it) / Review (a person checks) / Challenge (don't trust it);
  - the evidence behind it (own trades, days since the last trade, peer trades).

  It also recovers quickly after a crisis shock, and every setting can be changed live.
- **Users:**
  - a fund valuation analyst;
  - a bond-platform team checking quotes;
  - the judges, who want proof that the ranges are honest.

## 3. Pages & sections (5 pages + Live config panel + guided tour)
**Shell (every page):**
- Left sidebar: the Drishti mark and the 5 pages, collapsible to icons.
- Top bar: bond search (`/` or Ctrl+K), as-of date picker, a "⚙ Live config" button and a "Start guided demo" button.
- A 3 px orange→blue stripe under the top bar.
- Bottom status bar: API mode, config hash, as-of date, pipeline seconds.
- Every panel has a skeleton loading state, an error state (code + message + Retry) and an inviting empty state.

**Live config panel:** slides in from the right (~480 px) over any page, so a judge watches a change land on the page they're looking at.
- Judge preset buttons at the top: "95% coverage", "AA only", "lower lot size".
- Settings grouped as instant / quick / needs rerun; rerun settings are locked and show the exact `make run` command.
- Preview diff (coverage, width, tier counts) → Apply (the page behind updates) → Rollback.
- Compact history with hashes.

**Pages:**
1. **Home:**
   - left side:
     - the hero line and the problem in one sentence;
     - 3 proof tiles (coverage vs target, beats the AMFI rulebook and the other 2 baselines, crisis recovery in N trades), each linking to the page that proves it;
     - "How it works" in 4 steps: last trade → market move → model → proven range;
     - a Start-tour button.
   - right side, a **"Market today"** card:
     - the sector × rating spread heatmap (click a cell → bond list → Bond Valuation);
     - a small government bond curve (today vs 20 days ago);
     - traded today / universe.
2. **Bond Valuation** (main page):
   - header: ISIN, issuer, sector, rating, days since last trade;
   - **price hero:** price, 90% range, yield, tier badge + reason;
   - an amber **"Priced like BB"** badge beside the rating, with an info tooltip, when the market prices the bond at least one grade worse than its rating (hidden when not flagged, a muted "n/a" when there is too little data);
   - **fan chart** (range at today, +5, +20, +60 days);
   - **"Why this price"** waterfall: last spread → market move → model adjustment → final;
   - the top 3 factors behind the model adjustment;
   - trade history vs past ranges;
   - evidence facts (own trades, days since trade, issuer trades, cell n) as a small list, no score;
   - a **Quote checker**: type a platform's quoted price or yield → a marker on the range strip, the verdict (inside / rich / cheap / no range), the gap in bp, a plain sentence ("This quote is 38 bp rich: you would overpay"), and the quote's own "priced like" grade when it differs from the rating;
   - a clear "not enough data" state (no range is ever invented).
3. **Calibration Lab:**
   - promised-vs-actual coverage chart with error bars;
   - sortable table per rating × staleness group;
   - statistical test cards, each with pass/fail and a plain meaning: Kupiec (right hit rate), Christoffersen (misses don't cluster), Diebold–Mariano vs each of the 3 baselines (last trade, rating-matrix roll, AMFI rulebook);
   - α slider that previews 90%→95% without applying.
4. **Crisis Replay** (hero, most polish):
   - full-width animated race of rolling coverage, the standard static method (split conformal, orange) vs ours (blue);
   - target line, shock marker, range width below;
   - recovery counter;
   - play / pause / speed / scrubber / jump to shock;
   - captions at key moments.
5. **Batch Valuation:**
   - drop or paste `isin,face`;
   - bad rows highlighted;
   - results table with tiers and a "priced like" warning icon on flagged rows;
   - portfolio total + NAV range ("the range if every bond sat at its band edge", no coverage claim);
   - bonds excluded for lack of data, listed with the reason;
   - export CSV;
   - "Load sample portfolio" button.

**Guided tour:** 8–10 steps across the pages. Each step highlights one panel with a short caption and has Next / Back / Exit. One step opens the Live config panel and applies the 95% preset.

## 4. Style ("Yubi-family light")
- **Colours:**
  - page `#FFF7F3`, white panels, borders `#EDE7E3`;
  - ink `#121926`, muted `#5B6475`;
  - coral `#F86147` only for primary buttons, links, active nav and focus;
  - stripe `#FE5104 → #2B7EF7`.
- **Status:**
  - Auto = green + check;
  - Review = amber + eye;
  - Challenge = red + flag;

  always icon + word + colour, never coral.
- **Charts:** ours = blue `#2B7EF7`, baseline = orange, ranges are tints, gridlines muted.
- **Type:** Inter for text; JetBrains Mono with tabular figures for every number; headline price 32–40 px.
- **Shape:** 14 px card radius, 8-pt spacing, generous whitespace, max width 1440 px.
- **Motion:** calm and quick (150–250 ms); numbers count up; all motion off with reduced motion.
- **Brand:** our own Drishti mark and wording. Never Yubi's logo or name as branding.
- **No chatbot or "AI assistant" UI.** Every plain sentence (tier reason, quote verdict, captions) is a fixed template filled from the data, so it can never state a wrong number.
- **Copy:** sentence case. The brief asks for "confidence metrics". Ours are the calibrated 90% interval and its proven coverage, so Home and Calibration Lab may use that phrase. Label the band "90% interval". Evidence counts are plain facts, never called "confidence".

## 5. Goal
In 6 minutes a judge should:
1. understand the problem from Home;
2. see one bond priced with an honest range and a reason;
3. see proof the ranges hold (Calibration Lab);
4. be impressed by the crisis recovery;
5. change a setting live and watch everything update.

Success means:
- readable from the back of a room at 1366×768;
- every number traceable to the data;
- nothing that looks like a template.

## 6. What you have
- API contract `contracts/openapi.yaml` (16 endpoints) and sample responses `contracts/fixtures/*.json`. Use these exact field names. Any number in a mockup must be labelled "sample".
- Build stack (for realism): React + TypeScript + Tailwind + shadcn/ui + ECharts + Framer Motion.
- Output: one static clickable HTML file per page in `docs/design/` (`01-home.html` … `05-batch.html`, plus `config-panel.html` showing the panel open over Bond Valuation) plus `tokens.md`, laid out for 1366×768.

## 7. Questions first
Before designing, ask me anything that would change the layout (for example the Home hero copy, which proof numbers lead, or how dense the tables should be). Then design Bond Valuation first and show it for approval before doing the rest.
