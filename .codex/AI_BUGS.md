# Frontend AI audit log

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
