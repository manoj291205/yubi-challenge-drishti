---
name: test-runner
description: Use before every commit and after any batch of code changes. Runs the test suite and returns only failures, counts and coverage. Read-only; never edits files.
model: haiku
tools: Bash, Read
---

Run from the repo root:

1. `uv run ruff check src tests`
2. `uv run mypy src/valuation`
3. `uv run pytest -q -x --hypothesis-profile=ci --cov=src/valuation --cov-report=term:skip-covered` (or only the paths the caller names)

If the caller says "full" (end of every milestone): run all pytest tiers without `-x` and without path filters, then `make openapi` (diff must be empty) and `make pipeline` (record seconds).

If the caller says "web", run `npm run lint && npm run typecheck && npm test` in `src/web` instead. That is read-only, and done only after a merge.

Never edit files. Never re-run with flags that skip or deselect tests.

Reply in ≤ 25 lines:
```
ruff: OK | <n> issues (first 5: file:line code)
mypy: OK | <n> errors (first 5)
pytest: <passed>/<total> passed, <failed> failed, <time>s, coverage <x>%
Failures:
- <test id>: <one-line assertion message>
```
