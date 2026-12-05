# Frontend AI audit log

## W-43 · History lens counted ineligible prints against the coverage band

- Date: 5 Dec 2026 IST.
- The web-c15 audit found that ineligible prints could create comparable dates, change the spread scale and count as caught or missed.
- The history lens now derives dates, axis and marks from eligible trades. Ineligible prints remain as neutral hollow diamonds on the timeline, with an exclusion caption. The regression covers a date with both kinds of print and a date with only an ineligible print.

## W-42 · The history date picker used an array method outside the TypeScript target

- Date: 5 Dec 2026 IST.
- Typecheck rejected `toSorted` in the draft history-date picker.
- The filtered list is sorted in place, so the frozen history remains unchanged and the existing TypeScript target passes.

## W-41 · A quote marker tooltip supplied multiple children to SVG title

- Date: 5 Dec 2026 IST.
- The quote fixture tests surfaced a React warning when rendering the new marker tooltip.
- The marker now renders one title string, and the quote fixture tests run without the warning.

## W-40 · Restoring tour step five could keep the manual drawer’s draft

- Date: 5 Dec 2026 IST.
- A history restore into an already open drawer reused the manual draft. A bare step-five URL also left Home behind the drawer, and the selected preset lost its highlight when 95% was already active.
- Step five restores Calibration and mounts the tour preset independently of the manual drawer. Tests cover the bare URL, history restore, and the already-active preset.

## W-39 · The status bar described rollback as apply

- Date: 5 Dec 2026 IST.
- Apply and rollback stored the previous hash without recording the action. The config status lacked a complete accessible label.
- The status now identifies the action and both hashes. An App regression applies and rolls back using the drawer and asserts the visible wording and accessible name.

## W-38 · The Crisis headline did not distinguish a past recovery from the active frame

- Date: 5 Dec 2026 IST.
- Any frame after the first recovery inherited the same present-tense headline, including frames where the tracker fell below the configured floor.
- The headline gives the first recovery date, and current below-floor coverage gets its own note. Regressions cover end frames inside and below the threshold.

## W-37 · A missing shock showed a retryable error

- Date: 5 Dec 2026 IST.
- The owner flagged that the replay endpoint’s `404 not_found` went through the generic error panel on both Crisis and Home.
- Both views now show neutral guidance for that response. The two regressions verify the guidance and absence of Retry. The Home regression also checks network and server failures and a 404 with a different code.

## W-36 · Home described the quantile trade count as recovery time

- Date: 5 Dec 2026 IST.
- The owner flagged that Home called the recorded count recovery time without stating what recovered.
- Home and the replay captions now distinguish the rolling coverage floors from trades to the tracker quantile’s post-shock level. Tests assert both measures on each page.

## W-35 · Batch freshness depended on another request changing the stored hash

- Date: 5 Dec 2026 IST.
- The web-c12 audit found that an external config change left the open Batch result marked current until some other request returned the new hash.
- Batch rechecks the config while results are displayed. A focus regression changes the mocked server hash with no app action and checks the old result switches to its stale state.

## W-34 · The search dialog rendered a no-match status for an empty query

- Date: 5 Dec 2026 IST.
- The web-c12 audit found a no-match status node with an empty query even while the dialog was closed.
- Search renders the status only for the current non-empty query in the open dialog. A regression checks empty, submitted and cleared search text.

## W-33 · Home put Market today first at the narrow breakpoint

- Date: 5 Dec 2026 IST.
- The owner found that the responsive layout moved the Market today card ahead of the Home content.
- Removed the breakpoint's negative grid order and placed all four sections in one stack. A DOM-order test and live viewport checks guard the resulting order.

## W-32 · Replay range-width labels overlapped

- Date: 4 Dec 2026 IST.
- The C10 audit found that close width traces placed their end labels on top of each other in the README capture.
- The range-width heading now has two separately spaced labels. The regression checks coincident values and disabled width end labels, and the browser check verifies that the label rectangles are disjoint.

## W-31 · The replay caption confused coverage recovery with quantile adaptation

- Date: 4 Dec 2026 IST.
- The C10 audit found that the recovery announcement used the tracker quantile adaptation count as its coverage recovery time.
- The recovery announcement describes the coverage threshold. The sidebar identifies which trades measure the quantile reaching its post-shock level. One replay regression checks both pieces of copy.

## W-30 · A rich chip showed the signed spread gap

- Date: 4 Dec 2026 IST.
- The C8 audit noted that the chip showed a negative spread gap beside a sentence that described the same overpayment as positive.
- The rich chip and verdict sentence now use the same magnitude. The verdict regression checks a −2.71 bp API gap renders as 3 bp in both places.

## W-29 · The guided quote round trip lost large-price precision

- Date: 4 Dec 2026 IST.
- The C8 audit flagged conversion of a formatted quote back to a JavaScript number. The regression reproduced lost paise above the safe-integer range.
- The tour offsets the band edge in integer paise and submits an ungrouped decimal string. The regression exercises both the tour button and manual resubmission of the populated price.

## W-28 · Crisis recovery ignored the live tolerance

- Date: 4 Dec 2026 IST.
- The C8 audit found that both replay series used a fixed two-point threshold and the tour caption repeated that number after a config change.
- The replay and tour now read `crisis.recovery_tol` through the shared config query. A regression with a 95% target and a three-point tolerance checks recovery at 92% and the matching copy.

## W-27 · Batch results looked current after rollback

- Date: 4 Dec 2026 IST.
- The C7 audit found that the 95% Batch result stayed on screen with its original interval after config rollback and offered no way to revalue it.
- Batch compares the response hash with the active hash. The result test and live tour verify the stale notice, hidden old interval label and revaluation with the restored settings.

## W-26 · Replay recovery used the full target

- Date: 4 Dec 2026 IST.
- The C7 audit found that the UI waited for the full target, while the backend counts recovery at a floor two percentage points lower.
- Both series use the documented floor for detecting a dip and recovery. A replay with 92% → 93% under a 95% target guards the boundary.

## W-25 · Missing fan horizons disappeared

- Date: 4 Dec 2026 IST.
- The C7 audit found that Bond dropped horizons with null bands before passing them to the fan chart.
- Their positions remain on the axis, with gaps in the band and a visible “no band” note. The Bond test checks both the series values and the note.

## W-24 · Calibration comparisons used mixed visible precision

- Date: 4 Dec 2026 IST.
- The C7 audit found that whole-number model errors lost their trailing zero next to decimal baseline errors.
- The point-error card, score table and DM cards now use one decimal place. A model MAE of 28 displays as 28.0 in the page regression.

## W-23 · The demo quote always appeared inside the band

- Date: 4 Dec 2026 IST.
- The C7 audit found that the guided quote reused the fair price, which produced a zero-gap verdict.
- The live example checks a price just above the upper band edge. The Bond test checks the submitted price and the live tour verifies the rich verdict and marker.

## W-22 · Quote copy used the wrong article before A grades

- Date: 4 Dec 2026 IST.
- The C7 audit observed “a AA bond” in the live quote result.
- The verdict uses the spoken article for AA, A and A+. A parameterized test also checks that BBB retains “a”.

## W-21 · Tour recap could stop before recovery was visible

- Date: 4 Dec 2026 IST.
- The live screenshot for step eight showed counting placeholders in the recovery panel. Seeking from the active race relied on computed threshold crossings and concurrent playback state.
- Step eight now opens at the final recorded frame with playback paused. The Crisis page test and live browser check assert that the observed and predicted results are visible together.

## W-20 · Cold commands lost spaces when Make expanded its recipe

- Date: 4 Dec 2026 IST.
- The first text-field fix preserved spaces through the caller's shell. A dry run showed the recipe also needed to preserve the argument as one value.
- The displayed command quotes both shell inputs. The drawer regression checks a raw date, a path with spaces and the serialized quantile list.

## W-19 · Tour text lost contrast during the entry animation

- Date: 4 Dec 2026 IST.
- Live Chromium with axe flagged low contrast while tour text faded in over the page.
- The popover now moves into position with its opaque ink background and readable text from the first frame. The live tour audits all nine steps.

## W-18 · Batch row headers joined issuer and ISIN

- Date: 4 Dec 2026 IST.
- The first Batch ISIN layout joined the issuer and identifier in the accessible row name.
- A whitespace separator keeps the heading readable with or without CSS. The Batch test finds the combined accessible row header.

## W-17 · Parallel band previews could hit a live 500

- Date: 4 Dec 2026 IST.
- The C6 browser check found that requesting two alpha valuations concurrently could fail inside the M8 point-in-time store.
- The drawer now reads the current band and then the proposed band. The live browser check verifies the comparison. The backend concurrency issue is recorded in `CONTRACT_REQUESTS.md`.

## W-16 · Config metadata ignored updates from another client

- Date: 4 Dec 2026 IST.
- The C5 auditor identified that the post-apply response guard discarded third-party config hashes along with stale pre-apply responses.
- The guard rejects the previous hash. A store test proves that a third hash reaches the status state without accepting the stale hash.

## W-15 · Locked settings shared one hardcoded override example

- Date: 4 Dec 2026 IST.
- The audit found that only the NBFC multiplier displayed a command, with a fixed example value.
- Each locked row shows an override based on its own key and value. A drawer test asserts all four recorded commands.

## W-14 · Batch NAV copy fixed the requested interval at 90%

- Date: 4 Dec 2026 IST.
- The audit found a hardcoded percentage in the edge-to-edge NAV range description.
- The range makes no coverage promise, and the holding interval uses the submitted alpha. A 95% batch test checks both labels.

## W-13 · Calibration offered an unevaluated slider stop

- Date: 4 Dec 2026 IST.
- The audit found a 99% stop outside the configured evaluation rates.
- The slider offers the three evaluated stops. Its range and labels are covered by a page test.

## W-12 · Replay captions could overstate recovery and understate a drawdown

- Date: 4 Dec 2026 IST.
- The audit found that the replay did not call out a tracker that fell as far as the fixed range, and kept counting when the tracker stayed above target.
- The caption distinguishes equal and deeper drawdowns, and the recovery panel reports a tracker that never dipped. Tests use copies of the recorded replay for all three outcomes.

## W-11 · Closing Live config could restore focus to Search

- Date: 4 Dec 2026 IST.
- The Chromium drawer test detected that focus failed to return to Live config after Escape.
- The shell saves the actual control that opened the drawer and restores focus to it after closing. The browser check verifies the return target.

## W-10 · Cold-config copy button had insufficient contrast

- Date: 4 Dec 2026 IST.
- Chromium axe identified that the quiet button inherited a light fill while its label used the on-ink text token.
- The copy control now uses the approved dark fill and on-ink text. The expanded locked-settings browser scene guards contrast.

## W-9 · Replay behavior tests launched the canvas renderer in jsdom

- Date: 4 Dec 2026 IST.
- The replay tests reached a real ECharts canvas initialization in a DOM environment without canvas support and emitted unhandled render errors.
- Unit tests replace the renderer boundary and assert that seeking updates one chart instance. Chromium still exercises the real canvas and measures animation frame timing.

## W-8 · Batch CSV footer had fewer columns than its header

- Date: 4 Dec 2026 IST.
- The export regression test exposed the footer’s inconsistent CSV shape.
- The NAV row now uses the same column count as each holding. The test asserts the exact footer layout and the recorded NAV range.

## W-7 · Price hero treated the contract coverage fraction as a percentage

- Date: 4 Dec 2026 IST.
- The external C1 audit identified that the kit would render a coverage fraction of 0.9 as 0.9%.
- The Bond page now uses the kit hero with its generated Band type and the shared interval formatter. Kit tests assert the percentage label and absence of an interval for the insufficient fixture.

## W-6 · Unused quote checker mislabeled a price change as basis points

- Date: 4 Dec 2026 IST.
- The external C2 audit found that the retired checker displayed a difference in clean price as a spread change.
- Removed the unused checker. C2 page and quote tests use the recorded verdict and gap in basis points for the displayed quote.

## W-5 · Market heatmap labels omitted visible spread changes

- Date: 4 Dec 2026 IST.
- Axe identified a mismatch between the visible numbers and accessible names. It also identified low contrast on the darkest cell.
- Each cell now includes the visible numbers in its accessible name and uses the ink token on the color scale. Home's browser audit guards both rules.

## W-4 · Status tints reduced small-text contrast

- Date: 4 Dec 2026 IST.
- Chromium axe flagged the amber badge and rich verdict at 4.48:1 on the review tint.
- The labels retain their semantic colours and outlines over the approved panel surface. Chromium axe checks the ready and insufficient evidence scenes.

## W-3 · Closing search could leave focus in the dialog

- Date: 4 Dec 2026 IST.
- The browser test could open search with slash but missed Ctrl+K immediately after Escape.
- The shell now explicitly restores focus to the originating control. The browser check verifies focus restoration before reopening search.

## W-2 · Quote verdict coverage stopped at lookup

- Date: 4 Dec 2026 IST.
- The earlier tests proved which fixture was selected. They did not catch the missing interval level in the inside and cheap verdict copy.
- Found in the Part C review of the tagged C2 diff.
- The shared verdict now reads the interval level from the quote response. Tests pin the four messages, marker sides, inverted inside position, and no-band omission.

## W-1 · Scaffold displayed unsupported performance figures

- Date: 4 Dec 2026 IST.
- The discarded scaffold passed hardcoded values off as fixture-backed baseline gains, recovery time and market statistics.
- Caught by comparing the old component source with the empty fixture directory.
- The rebuild displays explicit disconnected states. Typed component tests verify that missing intervals and empty datasets produce messages instead of chart marks.
