# 0006 · One contract, two tracks

**Status:** accepted (M2)

**Context.** The backend and the web app were built in parallel by separate agents in separate worktrees. Without a shared, checked interface they drift.

**Decision.** `src/valuation/api/schemas.py` is the source of truth; `make openapi` exports `contracts/openapi.yaml` and a test fails on any difference. Fixtures in `contracts/fixtures/` are validated against the models. The contract was frozen at M2; later changes are additive. The `web` branch may touch only `src/web/` and `.codex/` (a CI job enforces it), and `web` merges into `main` only after an audit entry of PASS.

**Consequences.** The UI could be built on fixtures before the API existed and switched to live in one step (C6). Every response carries `config_hash` and `as_of`. A mismatch is a bug in a test, not a surprise at demo time.
