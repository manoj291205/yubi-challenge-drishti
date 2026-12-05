# 0002 · The model predicts the residual to an anchor, not the spread

**Status:** accepted (M5), amended at M7 (OQ-31)

**Context.** A bond that traded last week is best priced from that trade; a bond that never traded is best priced from its peers. A tree model on raw spreads has to learn both from scratch and extrapolates badly in a crisis.

**Decision.** Anchor = the bond's last eligible spread plus a share w of the move of its sector × rating index since then (no last trade: the cohort median). LightGBM quantiles (10/50/90) predict `s_next − anchor`. The share w is the least-squares slope on training rows, clipped to [0, 1], because a thin 20-day median index measures composition as well as market moves.

**Consequences.** Market moves pass through linearly and the model only learns what the anchor misses. On the sample the median error is 28.1 bp against 28.7 (carry forward), 46.4 (matrix roll) and 48.0 (AMFI waterfall). The weight is learned from data, not tuned by hand.
