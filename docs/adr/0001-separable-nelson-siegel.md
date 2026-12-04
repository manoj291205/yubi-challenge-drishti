# 0001 · Separable Nelson–Siegel for the G-sec curve

**Status:** accepted (M4)

**Context.** Every z-spread is measured against a daily G-sec zero curve, so the curve fit must be deterministic and never fail on a bad day. FBIL publishes a cubic-spline curve and CCIL publishes Nelson–Siegel–Svensson; neither can be reproduced from the quotes we hold.

**Decision.** Fit Nelson–Siegel with the decay τ on a fixed grid (`curve.tau_grid`). For each τ the three betas are a weighted linear least-squares problem, so there are no local minima. Pick the τ with the lowest weighted error. Weights are the inverse squared duration (OQ-27).

**Consequences.** Identical output on re-run (I4). The fit has honest residual error because the generator adds a Svensson hump and per-ISIN noise; the median fit RMSE is reported in the pipeline's `curves` stage log line. The curve is less flexible than a spline at the 10–15 year end. We state that FBIL itself uses a spline.
