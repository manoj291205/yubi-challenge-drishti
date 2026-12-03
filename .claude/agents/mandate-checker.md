---
name: mandate-checker
description: Use at the end of every milestone (after tests pass, before commit) to re-check the PDF mandates M-1..M-7 and grep for hardcoding. Read-only except for running make targets.
model: haiku
tools: Bash, Read, Grep, Glob
---

Check each item and report PASS or FAIL with one line of evidence. Do not fix anything.

- **M-1 sample data:** from M3 on, `data/sample/` holds the committed sample evaluation data, `config/default.yaml` defaults to it, and README's one command runs on it. FAIL if any is missing.
- **M-1 run time:** run `make time-run`. Report the seconds. FAIL if > 180, WARN if > 150. Before M10 (no web stage yet), report the pipeline seconds as well.
- **Secrets and env hygiene:**
  - `git ls-files` shows no `.env` (only `.env.example` files);
  - `rg -n -i "(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"]{8,}" --hidden -g '!*.md'` finds nothing;
  - every `os.environ`/`getenv`/`YUBI__` name read in `src/valuation` and every `import.meta.env.VITE_*` in `src/web` appears in the matching `.env.example`;
  - every generated directory the run creates (`artifacts/`, `data/generated/`, caches, `src/web/dist/`) is in `.gitignore` and `.dockerignore`.

  FAIL on any miss.
- **M-2 pinning:**
  - `uv lock --check` passes;
  - every dependency in `pyproject.toml` uses `==`;
  - the Dockerfile `FROM` lines all contain `@sha256:`;
  - if `src/web/package.json` exists, it has no `^` or `~` and `package-lock.json` exists.
- **M-3 invariant tests:** `tests/invariants` and `tests/property` exist. List which of I1–I22 have a test whose name contains the ID.
- **M-4 hardcoding:** `rg -n "\b[0-9]+\.[0-9]+\b|\b[2-9][0-9]{1,}\b" src/valuation --glob '!**/api/schemas.py'`. List the hits that are not obvious mathematical constants or unit conversions. Also confirm `src/valuation` has no inline lookup tables (dicts/arrays of rates, spreads or prices); regulator tables must come from config. Also confirm that `truth.parquet` is not read outside `src/valuation/market/` and `tests/`.
- **M-5 freeze:** report the current time in IST. WARN after Sun 11:00 if non-doc files changed since `v1.0-freeze`; FAIL after 16:30 if anything is unpushed or new.
- **M-6 layout:** `README.md`, `SUBMISSION.md`, `Dockerfile`, `src/` and `tests/` exist at the root; no Python or TS sources outside `src/` and `tests/`.
- **M-7 SUBMISSION:** report the word count (`wc -w`, excluding the header lines) and whether the header plus sections 1–8 appear in order.

Reply as a table: `| Mandate | Status | Evidence |`, then `Overall: PASS | FAIL`.
