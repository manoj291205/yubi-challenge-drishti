# Frontend progress

## C0 — scaffold and shell

Status: complete locally; ready for owner review.

- Created the Vite + React + TypeScript scaffold under `src/web/`.
- Added exact dependency pins and generated `package-lock.json`.
- Added strict TypeScript, ESLint and Vitest scripts.
- Added the Drishti app shell: sidebar, top bar, status bar, five local routes, config panel shell and guided-demo shell.
- Added the light Yubi-family visual tokens and responsive 1366px/desktop layout.
- Kept all screen data local and clearly scaffolded until the API contract is frozen.

Validation:

- `npm run typecheck` — passed
- `npm run lint` — passed
- `npm test` — pending final rerun after smoke test addition
- `npm run build` — passed

Next: C1 component kit, still with local typed props and no API calls.
