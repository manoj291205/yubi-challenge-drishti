# Drishti mockups: Figma handoff

- **Figma file:** https://www.figma.com/design/lwGW8LMX69qVe1oFwrapth (file "Drishti – design directions").
- **Status:** approved by the owner on 4 Dec 2026.
- **Tokens:** `tokens.md`. The PNGs in this folder are 1× exports of the frames below.
- **Sample data:** every number on every frame is sample data. Each frame carries a "Sample data" tag; drop it in live mode.

Pages in the file:
- **Use:**
  - `Foundations` (tokens, text styles, components, specimen sheet);
  - `01 Home` … `05 Batch valuation`;
  - `06 Live config panel`;
  - `07 States`;
  - `08 Guided tour`.
- **Ignore:**
  - `Directions` (early explorations);
  - `09 Sample v2 (proposal)` (rejected restyle).

## 1. Frame index

| PNG | Figma node | Shows |
|---|---|---|
| `01-home.png` / `01-home-1920.png` | 15:620 / 15:849 | Home |
| `02-bond.png` / `02-bond-1920.png` | 14:628 / 14:933 | Bond valuation, flagged "Priced like BB", Challenge tier, quote checker showing "rich" |
| `03-calibration.png` / `03-calibration-1920.png` | 17:620 / 17:987 | Calibration lab |
| `04-crisis-before.png` | 20:620 | Crisis replay before the shock |
| `04-crisis-shock.png` / `04-crisis-shock-1920.png` | 20:827 / 20:1241 | Crisis replay at the shock (playing) |
| `04-crisis-recovered.png` | 20:1034 | Crisis replay after recovery: observed vs predicted |
| `05-batch-empty.png` | 21:620 | Batch, nothing pasted yet |
| `05-batch-bad-rows.png` | 21:758 | Batch, client-side validation of pasted rows |
| `05-batch-results.png` / `05-batch-results-1920.png` | 21:927 / 21:1220 | Batch results, NAV total and range, left-out bonds |
| `config-panel.png` / `config-panel-1920.png` | 19:620 / 19:1634 | Live config drawer, 95% preset previewed (not applied) |
| `config-panel-applied.png` | 19:946 | After Apply: toast, new hash, page behind updated |
| `config-panel-locked-rerun.png` | 19:1355 | A "needs full rerun" (cold) setting: locked, shows the `make run` override |
| `<page>-state-loading.png` | 22:620, 22:1088, 22:1708, 22:2457, 22:2890 | Skeletons; panel titles stay as real text |
| `<page>-state-error.png` | 22:855, 22:1398, 22:2087, 22:2673, 22:3230 | Error in the main panel: icon, title, `code · message` chip, reassurance, Retry |
| `<page>-state-empty.png` | 24:1496, 24:1728, 24:2037, 24:2407, 24:2627 | Empty: icon, title, reason, one primary action, optional link |
| `bond-state-not-enough-data.png` | 25:2222 | `band` null: no interval, own trades 0, days since "—", fan panel explains, quote verdict "No band" |
| `bond-state-quote-verdicts-priced-like.png` | 26:2027 | The 4 quote verdicts, and the "Priced like" badge flagged (with tooltip) / hidden / n/a |
| `tour-step-1-fair-price.png` | 26:2107 | Tour step 1 of 9 on Bond valuation |
| `tour-step-5-live-config.png` | 26:2393 | Tour step 5 of 9: the 95% preset in Live config |

`<page>` is one of `home`, `bond`, `calibration`, `crisis`, `batch`. The empty Batch state is the same screen as `05-batch-empty.png`.

## 2. Layout grid (every page)

- **Viewports:** designed at 1366×768 (the projector target) and 1920×1080. Nothing important may sit below the fold at 1366×768.
- **Top bar:**
  - 56 px ink bar plus a 3 px gradient stripe, full width, fixed;
  - left to right: logo, the 5 page links, flexible gap, search (160 px, `/` hint), as-of date, **Live config**, **Guided demo**;
  - active link: white Semi Bold with a 2 px coral underline.
  - **There is no left sidebar** (owner decision; replaces AGENTS.md §4.3 "left sidebar").
- **Status bar:** 28 px, full width, fixed at the bottom. Shows API mode, config hash (plus "applied …" after an apply), as-of and pipeline seconds.
- **Content area:**
  - width = `min(viewport − 216 px, 1504 px)`, centred horizontally. That gives 1150 px at 1366 and 1504 px at 1920, which reproduces the approved frames exactly;
  - padding 32 px left/right and 24 px top/bottom; 24 px between sections, 16 px inside cards;
  - vertical space = viewport − top bar − status bar.
- **Columns:**
  - main rows use 2 or 3 columns with 24 px gutters;
  - at 1366: Bond row 1 is roughly 0.29 / 0.46 / 0.25, and Calibration is 0.29 / 0.42 / 0.29 (chart, table, tests);
  - at 1920 the same columns grow, and charts gain plot width rather than more panels.
- **Cards:** white, 1 px border, 14 px radius, no resting shadow. Several metrics in one row share one card, split by hairlines (KPI strips, proof tiles).

## 3. Section order per page

**Home** (`01-home.png`)
1. **Left column:**
   - eyebrow "Fair value for bonds that rarely trade";
   - the hero line "A fair price for every bond, and a range you can check.";
   - a one-sentence problem statement;
   - **Start the tour** (primary) and **Open a sample bond →** (tertiary).
2. The eyebrow "Confidence metrics, proven by backtest", then 3 proof tiles in one card, in this order:
   1. coverage 90.4%;
   2. 3 of 3 baselines beaten (Diebold–Mariano);
   3. crisis recovery in 23 trades (vs 118).

   Each tile has a "How we know →" or "Watch the replay →" link.
3. "How it works": 4 steps (Last trade → Market move → Model → Proven range); the last step is highlighted.
4. **Right column, "Market today" card:**
   - the date and a one-line finding;
   - the sector × rating spread heatmap (PSU / NBFC / HFC / CORP × AAA / AA / A / BBB and below; the widest cell outlined);
   - a G-sec curve, today vs 20 days ago;
   - "Traded today 312 of 33,180 bonds".

**Bond valuation** (`02-bond.png`)
1. **Header:**
   - bond name;
   - meta line: ISIN · sector · Rated BBB [Priced like BB badge] · Last trade 14 days ago;
   - "Check another bond" (secondary).
2. **Card 1, three columns:**
   - **Fair price today:** PriceHero, yield/spread, TierBadge and a one-line action reason;
   - **Why this price:** a finding sentence, a 4-bar waterfall with a caption under each bar, and the top-3 factors in the "Model adjustment" caption;
   - **What this is based on:** EvidenceList (4 counts) and the footnote "More trades mean a higher tier, not a more accurate price."
3. **Card 2, two charts:**
   - **Price range ahead:** fan chart at Today / +5 / +20 / +60 d;
   - **Trades vs past intervals:** dots inside or outside the band; outliers labelled; the last trade dot in coral.
4. **Card 3, Is this quote fair?:**
   - a Price/YTM toggle, an input and **Check**;
   - a range strip with the fair marker and the quote marker;
   - the verdict chip, the gap in bp and a plain sentence.

**Calibration lab** (`03-calibration.png`)
1. **Header:** eyebrow "Calibration lab · confidence metrics", then the finding title and the test-period sentence.
2. **KPI strip** (one card):
   - trades inside the range (95% CI);
   - typical range width (in price, with bp and interval score below);
   - point error (MAE) against the baselines;
   - "Beats today's methods 3 of 3".
3. **Left: Promised vs actual.** A reliability chart (80/90/95 with CP bars), then "Try a stricter promise": a slider over 80/90/95/99 that calls `/config/preview` and shows inside / width / auto with "was …" under each. Nothing is applied.
4. **Centre: By bond group.** A sortable table (group, n, inside, likely range = CP 95% CI, status), weakest first, a "Below" row tinted, and "Show all 16 groups →".
5. **Right: How we know.** 5 test cards, each with a plain title, the test name, its p-value and Pass/Fail:
   1. Kupiec;
   2. Christoffersen;
   3. DM vs last trade;
   4. DM vs rating tables;
   5. DM vs AMFI rulebook.

   The DM cards show both error figures (e.g. 18.4 vs 22.1 bp).

**Crisis replay** (`04-crisis-*.png`)
1. **Header:**
   - eyebrow "Crisis replay · IL&FS default, Sep 2018";
   - a title that changes with the phase (before / shock / recovered);
   - a **Replay mode · date · not live** chip.
2. **Main card:**
   - the coverage race: "share of recent trades inside the range", last 100 trades rolling, with a dashed 90% target, a shock marker and direct series labels;
   - the range-width sub-chart below it.
3. **Side panel:**
   - Drishti coverage;
   - fixed-range coverage;
   - trades since the shock;
   - **Back to 90% after:** Drishti (observed), **Predicted** (`recovery_trades_predicted`) and Fixed range (observed). Observed values read "counting…" until reached.
4. **Three caption cards:** Before / The shock / Recovery. The current phase is outlined.
5. **Control bar:** play/pause, speed 1× 2× 4×, scrubber with the shock tick, current date, **Jump to shock**.

**Batch valuation** (`05-batch-*.png`)
1. **Empty:**
   - title and sub;
   - a drop zone ("Drop a CSV file here", two columns `isin, face`), then **or paste rows** (line-numbered box);
   - footer: **Load sample portfolio** and **Value N bonds**.
2. **Bad rows:**
   - each invalid row is tinted red with an inline reason;
   - a "12 rows · 2 need fixing" count and a **Show only rows to fix** filter;
   - the footer offers to value the valid rows now.
3. **Results:**
   - finding title (portfolio value), **Export CSV**, **New batch**;
   - KPI strip:
     - portfolio value;
     - "Range if every bond hit its edge" (worded "Not a 90% promise");
     - needs a person (tier counts);
     - speed.
   - results table (bond, rating with a ⚠ priced-like icon, face, price, 90% range, tier);
   - a "Left out (N)" panel listing excluded bonds with reasons;
   - a footer legend for ⚠.

**Live config drawer** (`config-panel*.png`)
- **Size:** slides in from the right, 440 px wide at 1366 and 480 px at 1920, over a scrim. The page stays visible behind it.
- **Order:**
  1. header: "Live config", live hash chip, close;
  2. title "Change a setting. Watch the page update.";
  3. **Judge presets** (95% coverage / AA bonds only / Lower lot size);
  4. **Instant** settings (applies in under 1 s);
  5. **Quick** (collapsed, "3 settings · reruns in ~10 s");
  6. **Needs full rerun** (collapsed, locked, "4 locked");
  7. **What will change** (preview, not applied): before → after for trades inside, typical width, auto-approved share and this bond's range;
  8. **History** (hash, label, Live chip, time; "Older" expander);
  9. footer: **Reset**, "Esc to close", **Apply to all pages**.

## 4. Interactions

- **Navigation:**
  - top-bar links switch pages;
  - `/` or Ctrl+K focuses search, and choosing a bond opens Bond valuation;
  - the as-of date opens a date picker; changing it refetches every panel.
- **Live config:**
  - Esc closes it, focus is trapped while open, and focus returns to the trigger.
  - Choosing a preset or editing a field calls `/config/preview` and fills "What will change".
  - **Apply** calls `/config/apply`. Then:
    1. the drawer closes;
    2. a success toast shows the new hash;
    3. the status bar shows `Config <new> (applied <old>)`;
    4. the page behind refetches.
  - Rollback is in the history row.
  - A cold setting shows its lock and the exact `make run` override instead of an input (409 from the API).
- **Calibration slider:** preview only. It never applies; the label says "Preview only".
- **Quote checker:**
  - the Price/YTM toggle changes the unit suffix;
  - **Check** (or Enter) calls `/quotes/check`;
  - the verdict chip, the marker on the strip, the gap and the sentence update together;
  - with `no_band`, the strip is hidden and the sentence says to get a second quote.
- **Priced-like badge:** hover or focus opens the tooltip ("Priced like BB" + reason). It is hidden when not flagged and shows a muted dashed "n/a" chip when `priced_like` is null.
- **Heatmap:** clicking a cell opens a bond list filtered to that sector × rating; choosing a bond opens Bond valuation.
- **Crisis replay:**
  - Space plays or pauses;
  - the speed segmented control works while playing;
  - dragging the scrubber pauses;
  - "Jump to shock" seeks to the shock and plays;
  - the caption card for the current phase is outlined;
  - counters count up;
  - under reduced motion: no animation, scrubber only.
- **Batch:**
  - drop or paste parses client-side;
  - invalid rows are flagged inline;
  - "Show only rows to fix" filters the list;
  - the valid rows can be valued without fixing the bad ones;
  - **Export CSV** downloads the results table.
- **Loading / error / empty:**
  - **loading:** skeletons per panel, with titles kept;
  - **error:** affects only the panel that failed, and shows `code · message` from the error body plus Retry;
  - **empty:** title, reason, one action.

  Never a spinner on a blank page.
- **Motion:**
  - 150–250 ms ease-out for the drawer, toasts and tour popovers;
  - numbers count up on change;
  - all motion is off under `prefers-reduced-motion`.

## 5. Guided tour (9 steps)

Each step dims the page (scrim 0.45), cuts out the target panel with a 2 px coral ring, and shows the TourStep popover beside it with Back / Next / Exit tour. The step number goes in the URL.

| # | Page | Highlight | Caption idea |
|---|---|---|---|
| 1 | Bond valuation | Fair price today | One fair price, and a range you can check (frame 26:2107) |
| 2 | Bond valuation | Why this price | Most of the move is the market, not the model |
| 3 | Bond valuation | Is this quote fair? | Type a platform's quote; see rich / cheap / inside |
| 4 | Calibration lab | Promised vs actual | 90% promised, 90.4% delivered on 18,240 trades |
| 5 | Live config | 95% preset + preview | Ask for a stricter promise (frame 26:2393) |
| 6 | Calibration lab | KPI strip after Apply | The new promise lands everywhere; the hash changes |
| 7 | Crisis replay | Coverage race (Jump to shock) | A fixed range breaks in a crisis; ours dips and adapts |
| 8 | Crisis replay | Back to 90% after | Observed recovery vs the formula's prediction |
| 9 | Batch valuation | KPI strip | A whole portfolio priced, with an honest range and the bonds we refused to guess |

## 6. Contract notes (log in `.codex/CONTRACT_REQUESTS.md` if still missing at I1)

The mockups show three numbers the frozen contract does not return:
1. **Batch "Speed" KPI:** total seconds and p99 per bond. `POST /valuations/batch` has no timing field. Ask for `elapsed_ms`, or drop the tile.
2. **Calibration "Typical range width" in price (±0.71):** `/calibration/summary` gives `mean_width_bp` only. Show the bp value as the main figure, or ask for a price-width field.
3. **Live config "This bond's range" in the preview diff:** `/config/preview` returns coverage, width and tier counts, but no per-bond band. Fetch `/bonds/{isin}/valuation?alpha=` for the bond on screen, or drop the row.

Also fix this before the contract freeze: the `quote_check_rich` fixture shares an ISIN with `valuation_stale_bbb_nbfc` but says tier `review` / `priced_like.flag` false. The valuation fixture (tier `challenge`, flag true) is the one the mockups follow.
