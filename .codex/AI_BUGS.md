# Frontend AI audit log

## W-1 · Scaffold displayed unsupported performance figures

- Date: 4 Dec 2026 IST.
- The discarded scaffold passed hardcoded values off as fixture-backed baseline gains, recovery time and market statistics.
- Caught by comparing the old component source with the empty fixture directory.
- The rebuild displays explicit disconnected states. Typed component tests verify that missing intervals and empty datasets produce messages instead of chart marks.
