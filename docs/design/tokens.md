# Drishti design tokens

Source of truth: the Figma variable collection **"Drishti tokens"** (mode Light) in the file listed in `FIGMA.md`. Every variable has its CSS name set as Figma code syntax, so the names below are the ones to use in the Tailwind theme (`theme.extend.colors` etc.) and in the ECharts theme.

Where these values differ from `AGENTS.md` §4.2, the approved mockups win (`AGENTS.md` §4.1). See the "Differences from AGENTS.md" table at the end.

## 1. Colour

### Surfaces and text
| CSS variable | Hex | Use |
|---|---|---|
| `--color-page` | `#FFF7F3` | Page background |
| `--color-panel` | `#FFFFFF` | Cards, drawer, popovers on light |
| `--color-subtle` | `#F7F1ED` | Table header row, skeleton blocks, code chips, empty-state wells |
| `--color-border` | `#EDE7E3` | Card borders, hairline dividers, table row lines |
| `--color-border-input` | `#8A847F` | Text-input and checkbox borders (3:1 against white) |
| `--color-ink` | `#1C1917` | Body text, headings, primary button fill, top bar, tooltips, toasts, tour popover |
| `--color-ink-2` / `--color-ink-hover` | `#292524` | Primary button hover, raised surfaces on the dark top bar |
| `--color-ink-border` | `#44403C` | Borders of controls on the dark top bar |
| `--color-on-ink` | `#FAFAF9` | Text on ink surfaces, active nav label |
| `--color-on-ink-muted` | `#A8A29E` | Secondary text on ink, inactive nav labels |
| `--color-muted` | `#57534E` | Secondary text, captions, eyebrow labels |
| `--color-text-3` | `#78716C` | Axis labels, tertiary text, waterfall "start" bar |

### Brand (signal only)
| CSS variable | Hex | Use |
|---|---|---|
| `--color-coral` | `#F86147` | Accent button fill ("Guided demo"), active-nav underline, focus ring, last-trade dot, tour highlight ring, step label in the tour popover |
| `--color-coral-text` | `#C8402A` | Links and coral text on light surfaces (AA on white and on page) |
| `--color-coral-tint` | `#FEECE8` | Selected / hover row tint |
| `--color-stripe-start` → `--color-stripe-end` | `#FE5104` → `#2B7EF7` | 3 px gradient stripe under the top bar only |

Coral never carries a status. A coral-filled button always has an **ink** label (white on coral fails AA).

### Charts
| CSS variable | Hex | Use |
|---|---|---|
| `--color-chart-ours` | `#2B7EF7` | Drishti series, median line, "fair" marker, final waterfall bar |
| `--color-chart-ours-tint` | `#D5E5FD` | Drishti 90% band, CI bars, heatmap mid tones |
| `--color-chart-ours-tint-2` | `#EAF2FE` | Outer fan band, forecast wash, heatmap lightest tone |
| `--color-chart-base` | `#E8820C` | Baseline / split conformal / fixed range series |
| `--color-chart-base-tint` | `#FBE6CE` | Baseline band, baseline bars in comparison charts |
| `--color-chart-grid` | `#EDE7E3` | Horizontal gridlines only (no vertical grid) |
| (not a variable) | `#95BEFB` | Waterfall intermediate step bars |
| (not a variable) | `#78716C` | Waterfall start bar (= `--color-text-3`) |

Chart rules shown in the mockups:
- y-axis on the right;
- direct labels on series instead of legends where it fits;
- bands have no outline;
- a dashed vertical "Today" line;
- dashed connectors between waterfall bars;
- square bar ends.

### Status (always icon + word + colour, never coral)
| CSS variable | Hex | Pairs with |
|---|---|---|
| `--color-auto` / `--color-auto-tint` | `#15803D` / `#E6F4EC` | Auto tier, "Met", "Pass", coverage OK. Icon: check |
| `--color-review` / `--color-review-tint` / `--color-review-border` | `#B45309` / `#FFF1D1` / `#B45309` | Review tier, "Priced like" badge, "Below" in group table, row warnings. Icon: eye (tier), triangle (priced like) |
| `--color-challenge` / `--color-challenge-tint` | `#B42318` / `#FDECEA` | Challenge tier, errors, invalid input rows. Icon: flag (tier), triangle (error) |
| `--color-blue-text` | `#1D63D6` | Blue text on light (chart labels, "Show all" links in charts) |

### Overlays (raw values, not variables)
- Drawer scrim: `rgba(28, 25, 23, 0.32)`.
- Tour scrim: `rgba(28, 25, 23, 0.45)`, with a cut-out around the highlighted panel (18 px radius, 6 px padding) and a 2 px `--color-coral` ring outside it.

## 2. Type

Fonts: **Inter** for all UI text; **JetBrains Mono** with `font-variant-numeric: tabular-nums` for every number. JetBrains Mono has no ₹ glyph, so render ₹ in Inter Semi Bold right before the mono number.

| Style | Font | Size / line height | Use |
|---|---|---|---|
| `text/display` | Inter Bold | 28 / 34 | Home hero headline |
| `text/heading-page` | Inter Bold | 22 / 28 | Page title (written as the finding, e.g. "We promised 90%…") |
| `text/heading-section` | Inter Semi Bold | 18 / 24 | Drawer title, large panel titles |
| `text/heading-card` | Inter Semi Bold | 15 / 20 | Card titles, empty/error state titles |
| `text/body-lg` | Inter Medium | 16 / 24 | Lead sentences |
| `text/body` | Inter Regular | 14 / 20 | Default body, table cells |
| `text/body-sm` | Inter Regular | 13 / 18 | Captions under titles, descriptions |
| `text/caption` | Inter Regular | 12 / 16 | Footnotes, status bar |
| `text/label` | Inter Medium | 11 / 14 | Eyebrow labels: UPPERCASE, Semi Bold, letter-spacing 6% |
| `num/price-hero` | JetBrains Mono Bold | 46 / 52 | Bond fair price |
| `num/xl` | JetBrains Mono Bold | 28 / 34 | KPI values, proof-tile values |
| `num/lg` | JetBrains Mono Medium | 18 / 24 | Secondary values, preview "after" values |
| `num/md` | JetBrains Mono Medium | 15 / 20 | Evidence values, inline numbers |
| `num/sm` | JetBrains Mono Medium | 13 / 18 | Table numbers, ISINs, hashes |
| `num/axis` | JetBrains Mono Regular | 11 / 14 | Chart axis ticks, error codes |

Copy is sentence case everywhere except eyebrow labels.

## 3. Space, radius, elevation

| CSS variable | Value |
|---|---|
| `--space-half` | 4 px |
| `--space-1` … `--space-8` | 8, 16, 24, 32, 40, 48, 56, 64 px (8-pt grid) |
| `--radius-sm` | 4 px: tier badges, chips, tags, skeleton blocks |
| `--radius-control` | 6 px: buttons, inputs, segmented controls |
| `--radius-card` | 14 px: cards and panels |
| `--radius-lg` | 20 px: drawer inner sections |
| `--radius-pill` | 999 px: dots, toggles |

| Effect style | Value | Use |
|---|---|---|
| `shadow/popover` | `0 6px 18px rgba(18,26,38,0.18)` | Tooltip, tour popover, toast |
| `shadow/drawer` | `-8px 0 32px rgba(18,26,38,0.16)` | Live config drawer |
| `shadow/card-hover` | `0 2px 8px rgba(18,26,38,0.08)` | Clickable cards on hover (proof tiles, heatmap cells) |

Cards have no resting shadow: a 1 px `--color-border` and a 14 px radius only.

## 4. Component kit mapping (AGENTS.md C1)

| C1 component | Figma component / frame | Tokens and rules |
|---|---|---|
| **PriceHero** | Bond page, "Fair price today" column | Eyebrow `text/label`; ₹ (Inter) + `num/price-hero`; range line `text/body-sm` muted + `num/md` ink; yield/spread pair `num/md` with a hairline divider; TierBadge-lg + reason `text/body-sm` |
| **FanChart** | Bond page, "Price range ahead" | Median `--color-chart-ours` 2 px; inner band `--color-chart-ours-tint`; outer band `--color-chart-ours-tint-2`; forecast wash; dashed "Today" line; edge labels `num/axis` |
| **WaterfallBar** | Bond page, "Why this price" | Start bar `#78716C`; steps `#95BEFB`; final `--color-chart-ours`; dashed connectors; value labels `num/sm` above bars; step captions `text/caption` |
| **Heatmap** | Home, "Market today" | Sequential light-blue scale starting at `--color-chart-ours-tint-2` (kept light enough that `--color-ink` text passes AA on every cell); selected cell 2 px `--color-ink` border; values `num/sm` |
| **ReliabilityChart** | Calibration lab, "Promised vs actual" | Dashed diagonal; dots `--color-chart-ours`; CP error bars `--color-chart-ours-tint`; "overconfident" zone tinted `--color-subtle` |
| **CoverageRace** | Crisis replay main chart | Drishti `--color-chart-ours`, fixed range `--color-chart-base`; dashed target line at 90%; shock marker = dashed vertical + label; post-shock wash `--color-subtle`; width sub-chart below with the same colours |
| **TierBadge** | `TierBadge` (auto/review/challenge × lg/sm) | Outlined, 4 px radius, 1 px status colour border, status tint fill, icon + word in the status colour |
| **EvidenceList** | `EvidenceList` | Label `text/body-sm` muted, value `num/md` right-aligned, hairline between rows; footnote `text/caption` |
| **DataTable** | `Table/Cell` set | Header row `--color-subtle`, `text/label` muted; rows 40 px; numbers right-aligned `num/sm`; sort arrow on the active column; warning row tint `--color-challenge-tint` |
| **KpiTile** | `KpiCell` (Label / Value / Context) | Eyebrow `text/label`; value `num/xl`; context `text/caption` muted; tiles share one card, split by hairlines |
| **ProofTile** | `ProofTile` (Index / Value / Claim / Link) | Index `num/axis` muted; value `num/xl`; claim `text/body-sm`; link `--color-coral-text` with arrow; hover `shadow/card-hover` |
| **Skeleton** | `Skeleton`, `Panel` loading variant | `--color-subtle` blocks, 4–6 px radius. Panel titles stay as real text while data loads (Carbon pattern); never a spinner on a blank page |
| **TourStep** | `TourStep` (Step / Title / Body) | Ink popover, `shadow/popover`, step label `--color-coral`, title `text/heading-card` on-ink, body `text/body-sm` on-ink-muted; Back (on-dark secondary) + Next (accent) buttons; "Exit tour" text link |

Other kit pieces used by the screens:

| Figma component | Notes |
|---|---|
| `Shell/TopBar` | Ink bar, 56 px + 3 px stripe. Logo, 5 nav items (active: on-ink Semi Bold + 2 px coral underline), search, as-of date, Live config (on-dark button), Guided demo (accent button) |
| `Shell/StatusBar` | 28 px, `text/caption`, API mode dot, config hash, as-of, pipeline seconds |
| `Button` | primary (ink), secondary (white + border), accent (coral, ink label), on-dark, tertiary (text). 36 px tall, 6 px radius |
| `Input` | default / focus (2 px coral ring) / error (challenge border + message) / disabled |
| `SegmentedControl` | Price/YTM toggle, speed selector, judge presets |
| `VerdictChip` | inside (check, auto) / rich (arrow up, review) / cheap (arrow down, review) / no band (dash, muted) |
| `Badge/PricedLike` | Review colours, triangle icon + "Priced like BB" + info icon; opens `Tooltip`; "n/a" is a muted dashed-border chip; hidden when not flagged |
| `Tooltip` | Ink, title + body, `shadow/popover` |
| `Toast` | success / error / info; ink surface |
| `Panel` | ready / loading / error / empty variants |
| `Tag/SampleData` | Shown on every frame. Remove in live mode |

## 5. Differences from AGENTS.md §4.2–4.3 (mockups win)

| AGENTS.md says | Mockups use | Why |
|---|---|---|
| Ink `#121926`, muted `#5B6475` | Warm ink `#1C1917`, muted `#57534E` | Warmer near-black matches the cream page and reads less "template" |
| Coral for primary buttons | Primary = ink; coral only for the Guided demo accent button, active nav, focus and links | Coral as a signal, not a fill everywhere |
| Left sidebar, collapsible | **Navigation in the top bar**, no sidebar | Owner decision 4 Dec: keeps the UI distinct and gives content full width |
| Headline price 32–40 px | 46 px (`num/price-hero`) | Projector readability at 1366; it is the page's one number |
| Comfortable 48 px table rows (Phase 0 answer) | 40 px | Fits 9–10 rows at 1366×768 without scrolling |
