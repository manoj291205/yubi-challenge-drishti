# 0005 · Hot, warm and cold config changes

**Status:** accepted (M8); six keys reclassified (OQ-32, owner to confirm)

**Context.** Judges change constraints live. Some changes are a re-read of cached scores, some need a re-evaluation, and some need a different market or a retrained model. Pretending they are all instant would be dishonest.

**Decision.** Every setting declares `reload` in its schema. Hot: recompute bands and tiers from cached scores. Warm: re-bucket cached predictions. Cold: refused with 409 and the exact `make run YUBI__…` command. Applying swaps an immutable snapshot under a lock; reads take no lock; rollback undoes applies in reverse order and keeps ingested trades.

**Consequences.** A warm key that silently did nothing (A-15) is worse than a refused one, so `eligibility.*`, `conformal.calibration_days`, `conformal.rating_buckets` and `logging.*` are cold. `apply` takes about 1.0 s end to end, which misses the under-1 s target by a small margin; only the engine rebuild is proven under 1 s.
