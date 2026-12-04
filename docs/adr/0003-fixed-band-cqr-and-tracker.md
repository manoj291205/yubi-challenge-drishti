# 0003 · Fixed-band CQR plus an online quantile tracker

**Status:** accepted (M6, M7)

**Context.** The brief wants calibrated intervals that adapt within a few trades of a shock. Split conformal gives a finite-sample guarantee but cannot move after calibration; adaptive conformal (ACI) moves α rather than the quantile.

**Decision.** Train the 10/90 band once. Calibrate each tail separately inside Mondrian cells (rating bucket × staleness bucket, merged until a cell has `conformal.min_cell` scores). Run one tracker per cell and tail: `q ← q + η(err − α/2)`, started at the conformal quantile and carried across monthly refits. Intervals nest across α by taking the maximum with the next wider level.

**Consequences.** Changing α re-reads sorted scores, with no retrain. On the sample the shipped band covers 0.902 against 0.873 for the static one, and in the IL&FS replay its minimum rolling coverage is 0.76 against 0.60. Recovery to within 2 pp is slow (178 trades observed against an 11-trade lower bound, because the shock ramps over 40 days); this is reported, not tuned away.
