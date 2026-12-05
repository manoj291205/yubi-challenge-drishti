# Drishti (Yubi Challenge P2): master build plan (read fully at every session start)

You are building **Drishti** ("vision" in Hindi/Sanskrit: seeing the price of bonds nobody sees trading), an **India-calibrated illiquid-bond valuation engine** for the Yubi Engineering Campus Challenge, Problem 2: "Illiquid Asset Valuation & Uncertainty Calibration". It prices rarely traded Indian corporate bonds and returns a point estimate plus a **calibrated, backtested** interval.

Work **one milestone at a time** (§6). A milestone is done only when its acceptance criteria pass, it is audited, `make run` passes in under 3 minutes, `PROGRESS.md` is updated, and the commit is pushed and verified. Then continue to the next milestone of the same **stage** without waiting; stop only at a stage gate (§9.3) or for a stop rule (§9.5). Stop rules are in §9.

Hard deadline: **Sunday 6 Dec 2026, 17:00 IST**. Any commit after it disqualifies us. Our own target is 14:00. **Code freeze is at 11:00 Sunday.**

---

## 0. Non-negotiable rules

### 0.1 Git
1. Before the first commit in any session, run `git config user.name` and `git config user.email`. If either is empty, stop: `BLOCKED — needs owner: git identity not set`. Never set it yourself.
2. Use Conventional Commits (`feat(pricing): …`, `test(conformal): …`, `fix(api): …`, `docs: …`, `chore: …`), in small logical commits.
3. **No AI attribution anywhere.** Never add `Co-Authored-By: Claude …` or any AI co-author trailer, "Generated with" line or AI author identity to commits, tags or PRs (owner rule, 5 Dec 2026). AI use is disclosed only in prose: SUBMISSION §8, and this file and `AGENTS.md`, committed on purpose as evidence of the workflow.
4. Never commit secrets, `.env*` (except `.env.example`), `artifacts/`, `data/generated/`, `.venv/`, `node_modules/`, `src/web/dist/`, or `.claude/settings.local.json`.
   - **The project needs no secrets:** no API keys, no external database (DuckDB runs in-process on local files), no paid services. If a task ever seems to need one, stop and ask the owner.
   - **`.env.example` is committed.** It lists every environment variable the app reads (`DATA_DIR`, `CONFIG_FILE`, `YUBI__section__key` overrides such as `YUBI__logging__level`, `PORT`), with safe defaults and a one-line comment each. A real `.env` is optional, local only and gitignored.
   - **Keep them in sync in the same commit:** any change that adds an env variable updates `.env.example`, and any change that adds a generated or local-only path (cache, build output, artifact) updates `.gitignore` and `.dockerignore`. `mandate-checker` checks this.
5. Claude works on `main` in `D:\Yubi project\yubi-challenge`. Codex works on branch `web` in the worktree `D:\Yubi project\yubi-web`. **Never edit `src/web/**` or `.codex/**`.** Codex never edits anything else. Only the owner (or Claude, on the owner's explicit word) merges `web` into `main`, and only at the §6 integration points. Stage files by explicit path, never `git add -A`/`.`, and never stage `docs/design/` until the owner says the mockups are approved (the D0 design session writes there in parallel).
6. Never force-push. Never rewrite pushed history. Never push after **Sun 16:30 IST**.
7. **Push verification** after every milestone:
   1. `git status --porcelain` is empty.
   2. `git push origin main --tags` succeeds.
   3. `git fetch origin && git status -sb` shows no ahead/behind, and `git ls-remote --tags origin <tag>` lists the new tag.

   If any step fails: `BLOCKED — needs owner: push failed: <exact error>`.
8. The repo must be **public** (or readable by the reviewer handles) by Sunday 14:00. Check with `gh repo view --json visibility`. Repo: `manoj291205/yubi-challenge-drishti` (public). Add the remote as `https://manoj291205@github.com/manoj291205/yubi-challenge-drishti.git` so pushes use the manoj291205 login (OA-1).
9. **Final repo shape** (what reviewers check out at the submitted SHA):
   - The root holds `README.md`, `SUBMISSION.md`, `Dockerfile`, `src/`, `tests/`. All code, the frontend included, is under `src/`.
   - Branches: `main` is the only submission branch. `web` (Codex) is fully merged into `main` at I4, and nothing is committed to it after that. No other remote branches; `wip/*` stays local.
   - Tags: `m0-…`…`m12-docs`, `web-c0`…`web-c8`, `v1.0-freeze` (code freeze), `submission-content` (T, all docs final), `submission` (U, the SHA handed in).
   - Final check, run on Sunday before submitting:
     1. `git merge-base --is-ancestor origin/web origin/main` succeeds.
     2. `git diff v1.0-freeze submission --stat` lists docs only.
     3. No commit on any remote branch is dated after the cutoff (`git log --all --since="2026-12-06 16:30 +0530"` is empty after submitting).

### 0.2 Build discipline (binding; from the strategist prompt)
- One step at a time. Each step is: tests (unit + edge case + invariant) pass, the audit passes (re-read the diff for bugs, look-ahead leakage, hardcoded numbers, unpinned deps, dead code), and `make run` passes in under 3 minutes. Only then start the next step.
- **Build from `docs/PSEUDOCODE.md` (written by Opus).** Before coding a module, read its section there and the matching §3 section. §3 wins on formulas and defaults; the pseudocode wins on structure (function boundaries, data flow, order, edge cases). If they disagree, stop with `BLOCKED — needs Opus: pseudocode vs spec at <section>`. Do not build a module that depends on an unapproved **⚠ DECISION** (PSEUDOCODE §Z); ask the owner. If a step fails its tests or audit twice, stop with `BLOCKED — needs Opus` (§9.5) so Opus fixes it, instead of trying a third time.
- Re-check the PDF mandates (§1.2) after every milestone. The `mandate-checker` subagent does this.
- Each milestone names the rubric pillar it serves and the evidence for it. Drop work that serves no pillar.
- **Pure core, one-way layers, structured logs** (§4): core math functions are pure (no I/O, clock, globals or logging); dependencies only point down the four layers; every runtime event of note is a JSON log line, never a `print`.
- Write minimal complete code. No speculative abstractions, placeholders, "future use" hooks, commented-out code or comments that restate code. Comment only formulas, regulatory rules and invariants. Handle edge cases, validate inputs, fail loudly on bad data.
- The owner must be able to explain every line. Prefer explicit NumPy over clever one-liners.
- **Looks hand-written, not vibe-coded.**
  - Names come from the domain (`z_spread_bp`, `cell_scores`), never `data`, `result`, `helper`, `manager`, `utils2`.
  - No comments that narrate steps ("Step 1:", "This function…"), no emoji, no banner comments.
  - No blanket `try/except`, no wrapper or factory layers that add nothing.
  - One consistent style across modules.
  - Commit messages say what changed and why; docs have no filler sentences or marketing tone.
- **Every tunable lives in `config/default.yaml`** and its Pydantic model (§3.12). A numeric literal in `src/valuation/` is allowed only if it is a mathematical constant (0, 1, 2, 365, 366, 100 for per-100 pricing, 1e-12 machine tolerances named in config) or a unit conversion. `mandate-checker` greps for violations.
- Log every AI-introduced bug you catch in `docs/AI_AUDIT_LOG.md` (date, tool, what was wrong, how found, fix, test that now guards it).

### 0.3 When you must ask the owner
Ask when: git identity is missing, a push fails, the repo is not public by Sunday, an `OPEN_QUESTIONS.md` item blocks the task, the algorithm in §3 or a parameter default needs to change, or a contract change is needed after the freeze (Fri 10:00).

---

## 1. Inputs

### 1.1 Files
| File | Use |
|---|---|
| `C:\Users\manoa\Downloads\VIT X Yubi Assignment  (1).pdf` | Official brief: mandates, SUBMISSION template, rubric (summarised in §1.2) |
| `D:\Yubi project\prompts\yubi-challenge-strategist.md` | Judging lens + Build discipline (binding) |
| `D:\Yubi project\reports\P2 algorithm choices review.md` | Final algorithm picks, theorems, assumptions, priority order |
| `D:\Yubi project\reports\P2 gaps and standout USP ideas.md` | USPs, must/should/nice list, Indian calibration numbers |
| `D:\Yubi project\reports\Industry challenges of Yubi problems.md` (P2 section) | Domain context, incidents, invariants |

Research files stay **outside** the repo. Quote numbers from them only with the source named in `docs/`.

### 1.2 PDF mandates (breaking any one = instant fail)
| # | Mandate | How we meet it | Checked by |
|---|---|---|---|
| M-1 | One command builds and runs end to end on sample data in < 3 min | `make run` (Docker). Raw `docker build`/`docker run` fallback in README. Pipeline budget ≤ 60 s | CI job `run-budget` fails above 180 s; `mandate-checker` |
| M-2 | Strict pinning, reproducible build | `uv.lock` + `uv sync --locked`; `==` pins in pyproject; `package-lock.json` + `npm ci`; base images pinned by digest; fixed seeds | CI `uv lock --check`; `mandate-checker` |
| M-3 | Automated invariant tests | `tests/invariants/`, `tests/property/` (Hypothesis) | `make test` in CI |
| M-4 | No hardcoding, lookup tables or overfitting; out-of-sample, stress, live agents | Every value in config. The **model has no lookup tables**: it learns from trade data. Two regulator rule tables exist only as config inputs: the AMFI outlier-band table, used by the B2 baseline we beat, and the rating-transition matrix, used by the generator. README and DEFENSE_PACK say so. Rating order is an ordinal encoding, not a price table; data through the input data contract (§3.1) so judges can bring their own (`DATA_DIR=...`); `make stress`; `POST /v1/trades` live feed; walk-forward test only | `tests/integration/test_oos.py`, `test_stress.py`, `test_live_feed.py`, `test_adversarial_feed.py` |
| M-5 | Freeze at the submitted SHA | Code freeze Sun 11:00 (tag `v1.0-freeze`), docs-only after; submit by 14:00 | Final audit |
| M-6 | Root has `README.md`, `SUBMISSION.md`, `Dockerfile`, `src/`, `tests/` | All code under `src/` | `mandate-checker` |
| M-7 | SUBMISSION.md ≤ 800 words, header + 8 sections in order, AI audit log with ≥ 1 real AI bug | Written from real outputs on Sunday | `docs-checker` |

Rubric: Correctness & invariants **35%** (C) · Engineering rigor **25%** (E) · Performance & quant depth **20%** (Q) · Live defense **20%** (L). Judges change constraints live ("90% → 95%", "make the crisis worse").

---

## 2. Product summary

**Pitch.** "An India-calibrated illiquid-bond pricer that beats the AMFI valuation waterfall and, unlike every vendor score, proves its error bars: backtested against the next real trade, calibrated per liquidity bucket, and self-correcting within a few trades of an IL&FS-style shock."

**Flow.**
1. Load or generate an Indian corporate-bond market: bonds, trades, G-sec quotes, ratings, holidays.
2. Fit the G-sec zero curve every day.
3. Turn each eligible trade into a z-spread.
4. Build point-in-time features: one row per bond per day, strictly from data before that day.
5. Predict the spread residual to an anchor with quantile LightGBM.
6. Conformalise the 10/90 band per rating × staleness cell, with an online quantile tracker per cell.
7. Map the spread band to a price band.
8. Assign an action tier: Auto / Review / Challenge.
9. Backtest walk-forward against the next eligible trade, with statistical tests and three baselines.
10. Replay an IL&FS-style crisis: split conformal vs our tracker.
11. Serve everything through FastAPI plus a React web app (5 pages + a Live config slide-in panel + guided demo tour, "Yubi-family light" design; AGENTS.md §4). Every tunable is live-configurable (preview / apply / rollback, config hash).

**Mapping to the brief's "confidence metrics".** Our confidence metrics are:
- the calibrated (1−α) prediction interval, in spread, yield and price;
- its proven empirical coverage per cell, with Clopper–Pearson CIs and the Kupiec / Christoffersen tests;
- the action tier.

The evidence counts (own trades, days since last trade, issuer trades, calibration n) are plain facts shown next to the band. They are never combined into a score or called "confidence". SUBMISSION §1/§4 and Home use the brief's words ("confidence metrics") for the interval + coverage proof.

**Scope.** Fixed-coupon bullet bonds, coupon frequency 1 or 2, per-100 face. FRNs, callables, step-ups and amortisers are out of scope (stated limitation). The data is synthetic and calibrated to published Indian numbers. Real NSE/BSE data is the stated next step.

---

## 3. Algorithm specification (authoritative)

Notation: bond i, date d, trade k. Spreads are in bp. Every default below lives in `config/default.yaml` under the key shown as `key.path`. **Any change to a formula or default needs the owner's approval (§0.3).** Defaults are starting values. Where the research has no source, the item is in `.claude/OPEN_QUESTIONS.md`.

### 3.1 Input data contract (`src/valuation/market/schema.py`)
The pipeline reads CSV or Parquet from `data.dir`. The synthetic generator writes the same files, so judge-supplied data takes exactly the same path. Every file is validated on load: required columns, dtypes, uniqueness, value ranges, date order. A failure raises `DataContractError` with file, row and column.

| File | Columns |
|---|---|
| `bonds` | `isin` (unique), `issuer_id`, `sector` ∈ {PSU, NBFC, HFC, CORP}, `issue_date`, `maturity_date`, `coupon_rate` (decimal string), `coupon_freq` ∈ {1, 2}, `face` (decimal string) |
| `trades` | `trade_id` (unique), `isin`, `trade_ts` (IST), `price` (clean, per 100, decimal string), `notional_cr`, `is_inter_scheme` (bool) |
| `gsec_quotes` | `date`, `gsec_id`, `maturity_date`, `coupon_rate`, `coupon_freq`, `clean_price` |
| `ratings` | `issuer_id`, `rating` ∈ {AAA, AA+, AA, AA-, A+, A, A-, BBB+, BBB, BBB-, BB, B, C, D}, `published_ts` |
| `holidays` | `date`, `name` (input data, not code) |

`data.source` ∈ {`synthetic`, `dir`}; **default `dir` with `data.dir` = `data/sample/`**.
- **Committed sample:** `data/sample/` holds the **committed sample evaluation data**: the generator's default-seed output as CSV (bonds, trades, gsec_quotes, ratings, holidays, including the IL&FS scenario). So `make run` literally runs "end to end on sample evaluation data" (PDF mandate 1), and judges can open the files. `make sample` regenerates it, and a test asserts the committed files are byte-identical to `generator(seed)`. `truth.parquet` is never committed.
- **Synthetic mode:** with `data.source` = `synthetic` (used by stress, OOS and cold "make the crisis worse" changes), the generator writes to `data/generated/`, which is gitignored.
- **Judge data:** judges point `data.dir` at their own folder (`DATA_DIR=...`).

### 3.2 Calendar, schedule and day count (`calendar.py`, `schedule.py`, `daycount.py`)
- A working day is not a weekend and not in `holidays`.
- The schedule rolls backwards from `maturity_date` in steps of 12/`coupon_freq` months, end-of-month aware, down to `issue_date`. A short first stub is allowed; its coupon is pro-rata by the Act/Act-SEBI fraction × frequency (PSEUDOCODE D-1).
- Each cash flow stores **`due_date`** (unadjusted) and **`payment_date`**:
  - coupon on a holiday → **next** working day;
  - redemption on a holiday → **previous** working day (SEBI WG Annex E).

  The amount is unchanged.
- **Pricing uses `due_date`** (SEBI circular, 18 Aug 2025). Accrual and settlement use `payment_date`. `pricing.pre_aug2025_use_payment_date` = true prices trades before 2025-08-18 on payment dates.
- **Act/Act-SEBI** year fraction from a to b: count whole anniversary years back from b, each worth 1. The remaining stub is `days / (366 if 29 Feb lies in (a, b_stub] else 365)`. Use integer days and `fractions.Fraction`, never float. (Convention assumption: OQ-1.)
- Settlement is T + `pricing.settlement_lag_days` working days (default 1).
- Accrued interest = coupon × (days from last coupon `payment_date` to settlement) / (days in the coupon period). Act/Act-SEBI applies.

### 3.3 Pricing and solver (`pricing.py`, `solver.py`)
- Dirty price per 100: `P(y) = Σ CF_j · (1 + y/m)^(−m·t_j)`, where `m = pricing.compounding_per_year` (default 1, annual effective; OQ-1) and `t_j` is the Act/Act-SEBI fraction from settlement to `due_date_j`.
- Clean price = dirty − accrued.
- Money at the boundary uses **Decimal** (context precision `pricing.decimal_prec` = 28). Reported prices round once to `pricing.round_dp` = 4 with HALF_EVEN (OQ-2). Batch paths use NumPy float64. A parity test requires |Decimal − float| < 1e-8 per 100.
- **Z-spread** z over the fitted zero curve: `P(z) = Σ CF_j · DF_curve(t_j) · (1 + z/m)^(−m·t_j)`, where z is in decimal (bp / 1e4).
- **Solver = vectorised safeguarded Newton (rtsafe)**, used for both YTM and z-spread:
  1. Bracket [`solver.lo`, `solver.hi`] = [−0.05, 1.0].
  2. Start from the approximate YTM: `(C + (F − P)/n) / ((F + P)/2)`.
  3. Take a Newton step with analytic dP/dy. If the step leaves the bracket, bisect instead.
  4. Stop when |ΔP| < `solver.price_tol` (1e-10) or after `solver.max_iter` (50) iterations.
  5. Report a non-converged bond in a mask; never return a silent NaN.
  6. Run a final Decimal polish step for reported yields.

  SciPy `elementwise.find_root` (Chandrupatla) is used **only in tests** as the oracle.

### 3.4 G-sec curve (`curve.py`)
- **Separable Nelson–Siegel.** For each τ in `curve.tau_grid` (default logspace from 0.25 to 15 years, 60 points), build the basis matrix X(τ) = [1, (1−e^{−t/τ})/(t/τ), (1−e^{−t/τ})/(t/τ) − e^{−t/τ}]. Fit zero rates to G-sec prices by weighted least squares on price errors, weighted by `1/duration` (`curve.weighting` = `inverse_duration`). Linearise around the current fit and iterate `curve.gn_iters` (3) Gauss–Newton steps per τ for the β's. Pick the τ with the minimum weighted SSE. Add a ridge penalty `curve.ridge` (0) or a condition-number penalty `curve.cond_penalty`.
- NS only (minimal scope). The generator adds a small Svensson hump so the NS fit has honest error, and the median fit RMSE is reported.
- Output per day: β, τ, the zero function z(t), DF(t) = (1 + z(t)/m)^(−m t), and the fit RMSE in bp.
- FBIL itself uses a cubic spline (CCIL publishes NSS); the docs say so and explain why we use separable NS: deterministic, no local minima.
- Invariants:
  - DF ∈ (0, 1] and DF is non-increasing in t across the observed range;
  - the fit recovers known parameters with price error < 0.5 bp;
  - re-running gives identical output.

### 3.5 Synthetic Indian market (`market/generator.py`)
All values below are config under `market.*`. Seed: `seed`.
- **Universe:** `n_issuers` = 400. Bonds per issuer are Poisson with mean `bonds_per_issuer_mean` = 4.6, at least 1. Sector shares are `sector_shares`, rating shares `rating_shares`, tenors 1–10 y, coupon = spread + curve ± noise.
- **Dates:** `start` = 2017-01-02 to `end` = 2019-12-31. Holidays come from `holidays_file`, the committed sample NSE-style list in `data/sample/holidays.csv`; this is input data.
- **Rates:** dynamic Nelson–Siegel. β follow AR(1) with |φ| < 1 (`rates.ar_phi`). Add a small Svensson hump (`rates.hump_bp`) and per-ISIN G-sec noise (`rates.gsec_noise_bp`) so the NS fit has honest error. Note: Diebold–Li λ = 0.0609 is per month; in years it is ≈ 0.73.
- **Spreads:**
  - base level by rating from `spreads.base_bp` (AAA 50, AA 140, A 300, BBB 500, BB 800, B 1200, C 2000);
  - OU dynamics per issuer (`spreads.ou_kappa`, `spreads.ou_sigma_bp`);
  - plus an issuer random effect (`spreads.issuer_re_bp`);
  - plus a **one-factor sector shock** with correlation `spreads.sector_rho` = 0.45 (OQ-6).
- **Regime:** Markov calm/crisis (`regime.p_enter`, `regime.p_exit`). The **IL&FS scenario** (`scenarios.ilfs`):
  - starts on `start_date` = 2018-09-21;
  - NBFC/HFC spreads rise ×`nbfc_mult` = 2.0 over `ramp_days` = 40;
  - PSU ×`psu_mult` = 1.0, CORP ×`corp_mult` = 1.3;
  - the G-sec level moves `gsec_shift_bp` = −50 over the ramp;
  - it persists for `persist_days` = 250.

  "Make the crisis worse" means raising `nbfc_mult` / `ramp_days` (a cold change, §3.12).
- **Ratings:** a CRISIL-style 1-year transition matrix (`ratings.transition_matrix`, rows sum to 1, D absorbing), scaled to daily steps as I + (P − I)/252, clipped ≥ 0 and row-renormalised (PSEUDOCODE D-2). Each rating is published at its event time, plus `ratings.publication_lag_days` (0).
- **Trade arrivals:** daily Poisson-INGARCH(1,1) per ISIN. λ_t = μ_i·m(regime) + β·λ_{t−1} + α·N_{t−1}, N_t ~ Poisson(λ_t), with α = `arrivals.alpha` = 0.3 and β = `arrivals.beta` = 0.5 (α + β < 1 is enforced by the validator). μ_i is heavy-tailed across ISINs and solved so that the mean traded fraction = `arrivals.traded_fraction` = 0.015. (OQ-4, OQ-5.)
- **Trade prints:** price = fair + noise. The noise σ falls with size (`noise.sigma_bp_at_5cr`, `noise.size_exponent`). Sizes are lognormal. A share `noise.small_lot_share` of prints are below ₹5 cr, and a share `noise.inter_scheme_share` are inter-scheme transfers. Ground-truth fair spreads are kept in a separate file `truth.parquet`, used only by generator tests and never by the pipeline.
- **Stylized-facts check** (`market/stylized.py`, run by `make validate-data` and CI):
  - traded fraction within ±0.3 pp of target;
  - INGARCH dispersion index > 1;
  - within-sector spread-change correlation within ρ ± 0.05;
  - crisis NBFC/PSU widening ratio ≈ config;
  - transition-matrix χ² not rejected at 1%.

### 3.6 Point-in-time store (`store.py`)
- DuckDB in-process over Parquet.
- **Eligible trade:** `notional_cr ≥ eligibility.min_lot_cr` (5), not inter-scheme, and not an outlier. An outlier is a print whose spread is beyond mean ± `eligibility.outlier_sd` (2) SD of that bond's trailing `eligibility.outlier_window_days` (60, warm) spreads; with fewer than 3 points a print is never an outlier (PSEUDOCODE D-3).
- Aggregate to **one row per (isin, date)**: notional-weighted mean z-spread, trade count, total notional. Ties are broken deterministically by (`trade_ts`, `trade_id`).
- **Features for date d use only rows with date < d** (strict). Ratings join on `published_ts < d`.
- Implementation: DuckDB `ASOF JOIN` with a strict `<` inequality. If DuckDB rejects a strict ASOF on our version, use the equivalent `date − 1` bound and record the fallback in an ADR.
- Oracle test: `pandas.merge_asof(..., allow_exact_matches=False)` must give identical output.
- Invariants: shuffled input rows give identical output; a trade's own print never appears in its own features.

### 3.7 Features, anchor and target (`features.py`)
For a valuation of bond i on date d:
- `s_last`: the last eligible daily spread before d, and `Δt` = working days since it.
- **Sector × rating index** I_{g}(d): the median eligible daily spread of cell g = (sector, rating bucket) over the trailing `index.window_days` (20), using dates < d only, forward-filled.
- **Anchor:** `A = s_last + (I_g(d) − I_g(d_last))`. If the bond has no last trade, A = I_g(d), `has_anchor` = 0, and the cohort median is used. If cell g has no index yet, fall back to the rating-bucket index, then the all-bond index (PSEUDOCODE D-4).
- **Target:** `y = s_next − A`, where s_next is the next eligible daily spread observed on date d. The model predicts residuals; the anchor passes market moves through linearly. *Amended at M7 (owner-approved B-2):* the anchor carries a share w of the index move, `A = s_last + w (I_g(d) − I_g(d_last))`, with w the least-squares slope of (s_next − s_last) on the move over the **training rows only**, clipped to [0, 1] (`model.learn_move_weight`). A thin 20-day median measures composition as well as market moves, so w is usually below 1. The model's `index_move` feature is unchanged.
- **Issuer effect:** an empirical-Bayes shrunk mean residual of the issuer's other bonds, with weight n/(n + `issuer.shrink_k`) (k = 10), from dates < d. A new issuer gets 0, i.e. exactly the cell mean.
- **Other features:** `Δt`, `log1p(Δt)`, rating notch (AAA = 0 … D = 13), sector, residual maturity, modified duration, coupon, `has_anchor`, index move, last trade notional bucket, and rating action in the last `events.window_days` (30).
- **Waterfall step reached** (for the explanation and the tier; numbered 1–4 in this order for `tiers.auto_max_step`, PSEUDOCODE D-7):
  1. same ISIN traded within `waterfall.same_isin_days`;
  2. same issuer with similar maturity;
  3. similar issuer (same sector × rating);
  4. matrix.

### 3.8 Baselines (`baselines.py`)
- **B0:** last eligible spread carried forward. With no trade, use the cell median.
- **B1, matrix roll** (reported on its own and also B2's last step): s_last + the move in the **rating-grade × tenor-bucket median matrix** since d_last (CRISIL "relevant matrix movement"). Grades are letter grades (AAA, AA, A, BBB, BB, B, C; notches merged), tenor buckets come from `waterfall.maturity_buckets`, and medians use eligible daily spreads from dates < d. It is the industry's matrix-pricing method, so beating it separately is a second "better than today" result. The same matrix feeds the "priced like" flag (§3.11). With no last trade, B1 = the matrix median.
- **B2:** simplified CRISIL/AMFI waterfall, using only the secondary-trade steps:
  1. same ISIN;
  2. same issuer, similar maturity (AMFI maturity buckets from `waterfall.maturity_buckets`);
  3. similar issuer;
  4. fall back to B1.

  It applies the ≥ ₹5 cr filter and excludes inter-scheme trades. The AMFI outlier band table (`waterfall.outlier_bp`, keyed by liquidity class × residual-maturity bucket) is a filter. Liquidity class: liquid if traded on ≥ 50% of days in the quarter, semi-liquid if 10–50%, illiquid if < 10%. Each prediction records the step it used. Primary-issue and polling steps are skipped (stated limitation).

### 3.9 Spread model (`model.py`)
- LightGBM with `objective='quantile'` at α ∈ `model.quantiles` = [0.1, 0.5, 0.9].
- Settings: `deterministic=True`, `force_col_wise=True`, `seed`, `num_threads` = `model.num_threads` (4). Hyperparameters live in `model.lgbm`.
- **Monotone in rating notch (I7).** LightGBM rejects `monotone_constraints` with the quantile objective (owner-approved change, B-1). Instead each row is predicted at every rating notch with its other features fixed, and the residual quantiles are rearranged by a running maximum from the best notch to the worst: the value at notch n is the largest raw prediction at notches ≤ n. A worse rating therefore never lowers a residual quantile, and the anchor is unchanged.
- **Sort the three quantiles per row**, and log the pre-sort crossing rate.
- Final spread quantile = A + residual quantile. Monotonicity is tested on **anchor + residual**.
- Staleness enters only through the `Δt` features and the Mondrian staleness cells (§3.10); there is no separate staleness model.
- Explanation: LightGBM `pred_contrib=True` gives per-feature contributions to the median; the API returns the top 3.

### 3.10 Conformal layer (`conformal.py`)
- **Fixed-band CQR.** The 10/90 band is trained once. Calibration scores are kept separately for each tail:
  - `E_lo = q̂10 − y`
  - `E_hi = y − q̂90`

  For miss rate α (`conformal.alpha`, default 0.10), each tail gets α/2. With k = ⌈(n+1)(1 − α/2)⌉, Q_lo is the k-th smallest E_lo and Q_hi the k-th smallest E_hi. If k > n, the cell reports `insufficient_evidence`; there is no band.

  Interval: `[q̂10 − Q_lo, q̂90 + Q_hi]`. This is then clamped so that lower ≤ median ≤ upper. Clamping only widens, so validity is kept.

  Changing α only re-reads the sorted scores (< 1 s, no retrain). Intervals nest: the 95% interval contains the 90% interval.
- **Mondrian cells:** rating bucket (`conformal.rating_buckets`: AAA | AA+…AA- | A+…A- | BBB+ and below) × staleness bucket (`conformal.staleness_edges_days` = [0, 5, 20, 60, ∞)).
  - A cell with fewer than `conformal.min_cell` (20) scores merges with its staleness neighbour within the same rating first, then into the rating bucket, then into all bonds.
  - The response reports n and the merged cell id. Unions of cells inherit coverage (law of total probability).
- **Quantile tracker** (replaces ACI), one per cell per tail, when `conformal.tracker.enabled` = true:
  - Update: `q ← q + η·(err − α/2)`, where err = 1 if y fell outside that tail.
  - η = `conformal.tracker.eta_factor` (0.1) × the max |calibration score| in the cell.
  - It starts at the conformal quantile and is updated in trade-time order (ties by `trade_ts`, `trade_id`).
  - On a live α change, every tracker re-initialises at the new α's conformal quantile and replays the cached post-calibration errors (PSEUDOCODE D-5). Nesting across `eval.alphas` is enforced per tail by taking the max with the next wider level (D-6), so I9 holds with the tracker on.
  - Guarantee: |avg err − α/2| ≤ (B + η)/(ηT) for any sequence. Recovery after a jump Δq takes ≈ Δq / (η(1 − α/2)) misses.
- **Calibration window:** the last `conformal.calibration_days` (250) working days before each refit date, disjoint from training.

### 3.11 Price map, tiers, evidence (`engine.py`)
- **Point price** = P(z at the **median** spread). Band = [P(z_hi), P(z_lo)], which is exact because P is strictly decreasing in z. Prices are clean, per 100, rounded per §3.3. Yields are reported alongside.
- **Fan chart:** the interval at horizons `fan.horizons_days` = [0, 5, 20, 60]. Each horizon h is computed with Δt + h, using the staleness cell of Δt + h.
- **Action tier** (`tiers.*`):
  - **Challenge** if price half-width > `tiers.challenge_bp` (75 bp of price), or a rating action within `events.window_days`, or `insufficient_evidence`.
  - **Auto** if half-width ≤ `tiers.auto_bp` (20), waterfall step ≤ `tiers.auto_max_step` (2), and the bond is **not** flagged "priced worse than its rating".
  - Otherwise **Review**.
- **"Priced like" rating flag** (early warning, the TruCap lesson). Take the bond's **median spread** and compare it with the B1 matrix medians for its tenor bucket on date d. The data is from dates < d, and only grades whose cell has ≥ `flags.min_matrix_trades` (10) trades count.
  - `implied_grade` is the grade whose median is nearest (ties → the worse grade); `gap_grades` = implied − actual, in letter grades, positive = worse.
  - The flag is raised when `gap_grades` ≥ `flags.priced_like_min_grades` (1), e.g. "Rated BBB, priced like BB".
  - When the bond's tenor bucket has fewer than 2 usable grades, `priced_like` is null; it is never guessed.
  - A flag blocks Auto (minimum tier Review) and is added to `tier_reason`.
  - The quote checker applies the same rule to the quoted spread.
  - Pillars: Correctness (early-warning invariant I22) and Defense (a story judges know).
- **Evidence** (plain counts, no weighted score): own eligible trades in the last `waterfall.same_isin_days` (PSEUDOCODE D-11), days since the last trade, issuer trades, and the calibration n of the (merged) cell. Shown next to the band; never called "confidence".

### 3.12 Config (`config.py`, `config/default.yaml`)
- `pydantic-settings` with `extra="forbid"`, constrained types and cross-field validators (e.g. α + β < 1, edges increasing, α ∈ (0, 0.5)).
- Load order: YAML → env overrides `YUBI__section__key` → an optional `CONFIG_FILE`.
- The config is frozen. `config_hash` = SHA-256 of canonical JSON, first 12 hex characters, and it is on every API response.
- **Change classes**, declared per field via `json_schema_extra={"reload": ...}`:
  - **hot**: recompute conformal quantiles / tiers only, < 1 s. Examples: `conformal.alpha`, `tiers.*`, `flags.*`, `conformal.tracker.*`, `conformal.min_cell`.
  - **warm**: re-run evaluation from cached predictions, < 30 s. Examples: `conformal.staleness_edges_days`, `conformal.rating_buckets`, `eligibility.min_lot_cr` (re-filters eval trades).
  - **cold**: needs a regenerate/retrain via `make run` with an override. Examples: `market.*`, `scenarios.*`, `model.*`, `curve.*`. The API refuses cold changes with HTTP 409, naming the command to run.
- Preview → apply → rollback → history. Apply is an atomic swap of an immutable snapshot under a lock. History is kept in memory and appended to `artifacts/config_history.jsonl`.

### 3.13 Evaluation and crisis replay (`backtest.py`, `stats.py`, `crisis.py`)
- **Walk-forward:**
  - monthly refit (`backtest.refit_freq` = `MS`), expanding training window;
  - embargo of `backtest.embargo_days` (5) between train, calibration and test;
  - the first test month is `backtest.start`;
  - the target is the next **eligible** trade with information < its date.
- **Metrics:**
  - coverage at `eval.alphas` = [0.2, 0.1, 0.05];
  - mean width in bp and ₹;
  - interval (Winkler) score;
  - MAE / RMSE of the median vs B0, B1 and B2;
  - worst per-cell coverage gap.
- **Statistical tests:**
  - **Kupiec POF:** LR ~ χ²₁.
  - **Christoffersen** independence and conditional coverage: LR_cc = LR_uc + LR_ind ~ χ²₂. Run it on the pooled trade-time sequence.
  - **Clopper–Pearson** 95% CI per Mondrian cell and per union (rating, staleness).
  - **Diebold–Mariano** on |error| vs B0, B1 and B2, with an HAC variance and lag `eval.dm_lag` (5).
- *Amended at M7 (owner-approved B-2):* at each monthly refit the tracker starts from the new conformal quantiles plus the correction the previous month's tracker had learned on the same pool (`conformal.tracker.carry_over`); I11 is judged on the band the product ships (tracker on) and the static split band is reported next to it.
- **Crisis replay:** run the same backtest with (a) static split conformal and (b) the tracker. Output:
  - rolling `crisis.window_trades` (50) coverage;
  - band width;
  - the shock marker;
  - the minimum rolling coverage of each;
  - trades to recover to within 2 pp of target, both observed and predicted by Δq/(η(1−α/2)), where Δq = the 95th percentile of |score| over the first post-shock window minus the tracker's q at the shock (PSEUDOCODE D-8).
- All results go to `artifacts/*.json` (served by the API) and `docs/BENCHMARKS.md` (generated).

### 3.14 Portfolio and quote tools (must-have, M8)
- **Batch / NAV:** batch valuation of holdings. NAV total = Σ face/100 × clean price. The **NAV range** is the sum of each bond's band edges, labelled "range if every bond sat at its band edge". It is a simple, honest bound with no coverage claim; a calibrated portfolio band is a stated limitation. Bonds with `insufficient_evidence` are listed and excluded from both the NAV total and the range (PSEUDOCODE D-10).
- **Quote checker** (`POST /v1/quotes/check`): "is this platform's quote fair?"
  - **Input:** an ISIN plus exactly one of a quoted clean price or a quoted YTM, and optionally a date and α.
  - **Conversion:** turn the quote into a z-spread on the same curve and settlement as the valuation. A price goes through the §3.3 solver. A YTM is first priced with `pricing.compounding_per_year` on scheduled (due) dates, matching SEBI's May 2025 RFQ yield convention (OQ-19).
  - **Compare** that spread with the valuation's band:
    - `rich` if the quoted spread is below the band's lower spread edge (the buyer overpays);
    - `cheap` if it is above the upper edge;
    - `inside` otherwise;
    - `no_band` when the cell is `insufficient_evidence`.
  - **Also return:**
    - `gap_bp`, the signed distance from the nearest band edge (0 when inside);
    - `band_position` ∈ [0, 1] when inside;
    - the bond's tier and reason;
    - `priced_like` for the **quoted** spread (§3.11), e.g. "this quote prices a BBB bond like BB".
  - **Pillar:** the Aspero / retail-platform use case.
  - **Cost:** no new model and no new config; it reuses the pricing, solver and engine. Must-have, built in M8.

### 3.15 Invariants (each must have a named test; `tests/invariants/`, `tests/property/`)
| ID | Invariant | Test |
|---|---|---|
| I1 | Doubling face doubles price exactly (Decimal) | property |
| I2 | Price → yield → price round-trips < 1e-8; solver ≥ 99.9% converge ≤ 6 iters on generated universe | property + golden |
| I3 | Due-date price = payment-date price when no holidays; leap-year golden cases; redemption on holiday paid previous working day | golden |
| I4 | DF ∈ (0,1], non-increasing; NS recovers params; deterministic | unit/property |
| I5 | No feature row uses data dated ≥ valuation date; own print excluded; shuffle-invariant | invariant + merge_asof oracle |
| I6 | Quantiles never cross after sort; lower ≤ median ≤ upper | property |
| I7 | One-notch downgrade never lowers final median spread | metamorphic |
| I8 | Width non-decreasing in Δt, all else equal (via staleness cell) | metamorphic |
| I9 | 95% band ⊇ 90% band ⊇ point, for every bond; α change < 1 s, no retrain | property + timing |
| I10 | P(z_hi) ≤ P̂ ≤ P(z_lo); price coverage = spread coverage | property |
| I11 | Per-cell and per-union empirical coverage ≥ 1−α within Clopper–Pearson bound on backtest | statistical |
| I12 | Tracker: \|avg err − α/2\| ≤ (B+η)/(ηT) for every prefix T, on adversarial sequences | property |
| I13 | Same seed + same data → byte-identical artifacts (LightGBM included) | reproducibility |
| I14 | Batch valuation of a bond = single valuation; portfolio row order irrelevant | metamorphic |
| I15 | Insufficient cell → no band, tier Challenge, never a fabricated interval | unit |
| I16 | Data contract rejects bad input loudly (missing column, negative price, maturity < issue, duplicate trade_id) | unit |
| I17 | Live feed: concurrent ingests = sequential result; duplicate trade_id idempotent; out-of-order ts rejected | concurrency |
| I18 | Config: unknown key fails; invalid combo fails; rollback restores previous hash exactly | unit |
| I19 | On i.i.d. Bernoulli(α) hits, Kupiec/Christoffersen reject ≈ 5% (size test, seeded) | statistical |
| I20 | Tier is never Auto when the waterfall step > `tiers.auto_max_step` or the bond has no anchor; evidence counts are all computed from dates < d | unit |
| I21 | Quote checker: a quoted price and its equivalent YTM give the same verdict and gap (< 1e-6 bp); `inside` ⇔ P(z_hi) ≤ quote ≤ P(z_lo); `no_band` exactly when the valuation is insufficient | property |
| I22 | "Priced like": the implied grade is monotone in spread (a wider spread never gives a better grade); only data < d is used; a flagged bond is never Auto; null when the tenor bucket has < 2 usable grades | property + unit |

Hypothesis example counts are set by profile: `ci` (fast) and `deep` (nightly / manual). The `ci` profile keeps `make test` under 90 s.

---

## 4. Architecture and layout

```
yubi-challenge/
├── README.md  SUBMISSION.md  Dockerfile  Makefile  pyproject.toml  uv.lock  .python-version
├── .gitignore  .gitattributes (eol=lf)  .dockerignore  .github/workflows/ci.yml
├── CLAUDE.md  AGENTS.md  PROGRESS.md  HANDOFF.md  .claude/   (committed: AI-workflow evidence)
├── config/default.yaml            config/stress10x.yaml
├── contracts/openapi.yaml  contracts/FIXTURES.md  contracts/fixtures/*.json   (Claude-owned; frozen Fri 10:00)
├── data/sample/*.csv              (committed sample evaluation data + holidays; generated data → data/generated/, gitignored)
├── src/
│   ├── valuation/                 (Claude)
│   │   ├── config.py  calendar.py  daycount.py  schedule.py  pricing.py  solver.py  curve.py
│   │   ├── market/{schema.py, generator.py, stylized.py}
│   │   ├── store.py  features.py  baselines.py  model.py  conformal.py  engine.py
│   │   ├── backtest.py  stats.py  crisis.py  portfolio.py (batch, NAV, quote check)  state.py  pipeline.py
│   │   ├── agents/adversary.py    (live opposing agent for the trade feed)
│   │   └── api/{app.py, schemas.py, routes.py}
│   └── web/                       (Codex only; Vite build → src/web/dist, gitignored)
├── tests/{unit, edge_cases, golden, property, invariants, integration, benchmarks}/  conftest.py   (edge_cases/ = the PDF's "edge-case" suite: leap years, holidays, zero coupon, settlement on a coupon date, empty/one-trade bonds, insufficient cells, bad input)
├── docs/{adr/, AI_AUDIT_LOG.md, FAILURE_MODES.md, CONSTRAINT_PLAYBOOK.md, DEFENSE_PACK.md, BENCHMARKS.md, MODEL_CARD.md, design/}
└── artifacts/                     (gitignored; pipeline outputs + manifest.json)
```

- **Runtime:** `python -m valuation.pipeline` runs: load/generate → validate → curve → PIT → walk-forward (fit, calibrate, test) → crisis replay → final fit on all data → write `artifacts/` + `manifest.json` (data SHA-256, config hash, seed, lib versions, metrics, quantiles). It prints a summary table and the elapsed time. Then `uvicorn valuation.api.app:app` serves the API and `src/web/dist` at `/`, if `runtime.serve` = true.
- **Layers** (dependencies point one way only, top to bottom; enforced by `tests/unit/test_architecture.py`, which walks every module's imports with `ast`):
  1. **Pure core:** `calendar`, `daycount`, `schedule`, `pricing`, `solver`, `curve`, `features`, `baselines`, `model`, `conformal`, `engine`, `stats`, `portfolio`.
     - Pure functions over arrays and dataclasses, with config passed in as arguments.
     - No I/O, no clock, no global or module-level mutable state, no logging calls, no randomness except an explicit seeded `numpy.random.Generator` argument.
     - May import only the stdlib, numpy, scipy, pandas, lightgbm, each other and `config` (types only).
     - Never `fastapi`, `duckdb`, `uvicorn`, `state`, `pipeline` or `api`.
  2. **Data:** `market/*`, `store`. File and DuckDB I/O, validation, generation. May import the core.
  3. **Orchestration:** `backtest`, `crisis`, `pipeline`, `state`, `agents/*`. Wires data + core, owns timing and logging. May import 1–2.
  4. **Interface:** `api/*`. HTTP only, a thin layer over `state`. May import 1–3. `api` never imports `market.generator`, and nothing imports `api`.
- **Logging and observability** (`src/valuation/log.py`, stdlib `logging` only, no new dependency):
  - one-line JSON records with `ts`, `level`, `event`, `config_hash`, plus fields; `logging.format` = `json` (default) or `text`, `logging.level` = `INFO`;
  - the API adds an `X-Request-ID` header (taken from the request or generated) and logs one `request` event per call: method, path, status, ms, request_id;
  - the pipeline logs a `stage` event per stage with seconds, and a final `pipeline_done` with the total;
  - config logs `config_apply` / `config_rollback` with old and new hash and the changed keys;
  - trade ingest logs `trade_ingested` / `trade_rejected` with the reason;
  - errors log once at the boundary (API handler or pipeline) with the error code, never with a secret or a full data row;
  - `print` is forbidden in `src/valuation` (ruff rule `T20`); only the pipeline's final summary table goes to stdout via the logger.
- **State:** `state.py` holds an immutable `Snapshot` (config, models, calibration scores, trackers, PIT tables). Reads use the current snapshot without a lock. Writes (config apply, trade ingest) take one `threading.Lock`, build a new snapshot and swap the reference.
- **Makefile targets:**
  - `run`: docker build + run, pipeline + serve;
  - `local`: `uv sync --locked`, `npm ci && npm run build` in `src/web`, then the pipeline + serve;
  - `pipeline`: no serve;
  - `test`, `lint` (ruff + mypy --strict on `src/valuation`; ruff selects `F,E,W,I,B,UP,SIM,RET,ARG,ERA,T20` so unused imports/variables/arguments, commented-out code, needless branches and `print` fail the build, with no new dependency), `stress` (config/stress10x.yaml), `bench`, `validate-data`, `sample` (regenerate `data/sample/`), `adversary` (run the opposing agent against a running API), `openapi` (export + diff vs contracts), `time-run` (cold docker build + pipeline, prints seconds).
- **Dockerfile:**
  1. stage `web`: `node:22-slim@sha256:…`, `npm ci && npm run build`;
  2. stage `app`: `python:3.12-slim@sha256:…` + `COPY --from=ghcr.io/astral-sh/uv:<ver>@sha256:…`, `uv sync --locked --no-dev`, copy `src/valuation`, `config`, `data/sample` and the web dist.

  It runs as a non-root user. `CMD` runs the pipeline then serves on 8000.
- **CI** (`ubuntu-latest`) runs: `uv lock --check`, ruff, mypy, pytest (ci profile, coverage ≥ 85% on `src/valuation`), `make openapi` diff, `npm ci && npm run lint && npm run typecheck && npm test && npm run build` in `src/web`, docker build, and `time-run` (fails above 180 s).

---

## 5. API contract and frontend spec

### 5.1 Contract (`contracts/openapi.yaml`)
- The source of truth from M2 on is `src/valuation/api/schemas.py`. `make openapi` exports it, and a test fails if the export differs from `contracts/openapi.yaml`. The committed outline in `contracts/` is the starting point.
- Version 1.0.0 is frozen **Fri 10:00**. After that, only additive changes (1.x) with the owner's OK. No breaking changes after Sat 15:30.
- Endpoints (all under `/v1`; every response carries `config_hash` and `as_of`):

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | status, version, pipeline_seconds |
| GET | `/model/info` | manifest (seed, data hash, lib versions, metrics) |
| GET | `/market/overview?date=` | curve, spread-index heatmap (sector × rating), traded count, top movers |
| GET | `/bonds?q=&rating=&sector=&limit=&offset=` | paged bond list with latest tier |
| GET | `/bonds/{isin}/valuation?date=&alpha=` | point, band (spread/yield/price), fan, explanation, tier, priced-like flag, evidence, cell |
| GET | `/bonds/{isin}/history` | eligible trades + model band history |
| GET | `/calibration/summary?alpha=` | per-cell coverage + CP CI, reliability curve, Kupiec/Christoffersen, scores, DM vs baselines |
| GET | `/crisis/replay` | rolling coverage split vs tracker, widths, shock, recovery stats |
| POST | `/valuations/batch` | holdings → per-bond valuations (incl. tier and priced-like flag) + NAV total + NAV range (sum of band edges) |
| GET | `/config` | current config + hash + change classes |
| POST | `/config/preview` | diff of coverage/width/tier counts without applying |
| POST | `/config/apply` | apply hot/warm change; 409 for cold |
| POST | `/config/rollback` | restore previous |
| GET | `/config/history` | entries |
| POST | `/trades` | live trade ingest → updated band + tracker state (the returned valuation is as of the next working day, since features use dates < d; PSEUDOCODE D-9) |
| POST | `/quotes/check` | quoted price or YTM → verdict (inside / rich / cheap / no_band), gap in bp, band position, tier (must-have, M8) |

- Errors use `{code, message, detail}` with 404 / 409 / 422.

### 5.2 Frontend (Codex; full spec in `AGENTS.md`)
- **The UI is the main selling point**, so it gets mockups, a design system and a quality bar (`AGENTS.md` §4, §6).
- **Look:** "Yubi-family light". Light surfaces, navy ink, a coral accent for actions only, Inter + tabular monospace numerals. Green/amber/red, always with an icon and a word, mean tier and coverage status only. Our own Drishti brand, never Yubi's logo.
- **Mockups:** owner-approved HTML mockups in `docs/design/` (made by the D0 design session, approved by Fri 09:00) are what Codex matches.
- **Pages (5)**, plus a guided demo tour and a **Live config slide-in panel** available on every page:
  - **Home:** the 30-second story, three proof tiles from real artifacts, a start-tour button, and a "Market today" card (heatmap, curve, traded count).
  - **Bond Valuation:** fan chart, "why this price" waterfall and contributions, tier badge, evidence facts, quote checker.
  - **Calibration Lab:** reliability diagram, per-cell table with CP CIs, test results, α slider calling `/config/preview`.
  - **Crisis Replay (hero screen):** animated, split vs tracker coverage race, recovery counter.
  - **Batch Valuation:** CSV paste/upload → table + NAV total + NAV range.
  - **Live config panel:** judge presets, settings by class, preview diff, apply, rollback, history, hash. Because it slides in over any page, a judge sees the change land in context.
- The UI reads only contract endpoints. Fixtures mode is `VITE_API_MODE=fixtures`; live mode is the default after I2.

---

## 6. Milestones

**All times IST.** The owner's working blocks are Thu 17:30–02:00, Fri 08:00–02:00, Sat 08:00–02:00 and Sun 07:30–14:00.

Every milestone ends with:
1. `test-runner` green;
2. the step audit (`step-auditor`, or the named Opus agent);
3. `mandate-checker` PASS;
4. PROGRESS.md updated;
5. commit, tag, push and verify;
6. one line in PROGRESS.md "Log" (milestone, tag, tests, audit verdict, seconds);
7. if the Codex worktree has new `web-c*` tags, run `web-auditor` on each (§9.2);
8. **continue to the next milestone** of the stage. At a stage gate (end of M6, M9, M12 + CP3), post the §7 gate report and wait for the owner.

### 6.1 Timeline: two tracks with fixed integration points
| Time | Claude track (main, Sonnet unless noted) | Codex track (branch `web`, `src/web/` + `.codex/` only) |
|---|---|---|
| Thu 17:30–18:30 | Owner: answer questions, create GitHub repo, install uv + make, create `web` worktree after M0's first commit | (waits for owner setup) |
| Thu 18:30–21:30 | **M0** skeleton · in parallel: **D0** UI mockups in `docs/design/` (separate Claude design session, Thu 18:30–23:30; owner approves by Fri 09:00) | **C0** scaffold, theme, shell, routing (after M0 first commit ~18:45) |
| Thu 21:30–02:00 | **M1** pricing core | **C1** component kit on local typed props |
| Fri 08:00–10:00 | **M2** contract freeze + fixtures → **I1 10:00** | C1 cont.: polish kit, Storybook-free demo route |
| Fri 10:00–13:30 | **M3** synthetic market + data contract | **C2** Bond Valuation + Home market card on fixtures |
| Fri 13:30–16:30 | **M4** curve + PIT store | C2 cont. |
| Fri 16:30–17:30 | **CP1** Opus checkpoint | **C3** Calibration Lab + Batch (16:30–21:30) |
| Fri 17:30–21:30 | **M5** baselines + features + model | C3 cont. |
| Fri 21:30–02:00 | **M6** conformal + engine | **C4** Crisis Replay animation |
| Sat 08:00–11:30 | **M7** backtest + stats + crisis replay | **C5** Live config slide-in panel |
| Sat 11:30–12:30 | **CP2** Opus checkpoint | C5 cont. + loading/error/empty states |
| Sat 12:30–15:30 | **M8** real API + live config + live feed → **I2 15:30** | C5 finish; prepare live-mode switch |
| Sat 15:30–19:00 | **M9** invariant suite + stress + benchmarks (**must-haves complete 19:00**) | **C6** switch to live API, fix contract mismatches |
| Sat 19:00–20:00 | **I3** merge `web` → main; **M10** Docker incl. frontend, e2e, CI timing | (frozen for merge; resumes 20:00) |
| Sat 20:00–23:30 | **M10** cont. → **M11** hardening + rehearsal (no new features) | **C7** Home page + guided tour (live numbers), polish, a11y, perf, screenshots |
| Sat 23:30–02:00 | M11 cont. | C7 cont. |
| Sun 07:30–10:00 | **M12** docs: README, ADRs, failure modes, playbook, defense pack, SUBMISSION draft | **C8** fixes from M12 review only → **web freeze 10:00 (I4)** |
| Sun 10:00–11:00 | **CP3** final audit (Opus) → **code freeze 11:00**, tag `v1.0-freeze` | — |
| Sun 11:00–14:00 | Docs-only: SUBMISSION final (real numbers, SHA), rehearsal ×2, submit 14:00 | — |
| Sun 14:00–17:00 | Buffer. Emergency docs fix only; **no push after 16:30** | — |

Codex never waits on Claude except at I1 (contract), I2 (live API) and I3 (merge). Before I1, Codex works on components that take typed props, not on API calls.

### 6.2 Milestones (Claude)

#### M0 — Mandate-compliant skeleton · Thu 18:30–21:30 · tag `m0-skeleton` · pillars E, C
- **Tasks:**
  - identity check (§0.1);
  - `.gitattributes` / `.dockerignore` / `.env.example` **first** (`.gitignore` already exists; extend it only if a new tool needs it);
  - `uv init` with Python 3.12 (`.python-version`), pinned deps (`uv add pkg==<latest>` for numpy, scipy, pandas, pyarrow, duckdb, lightgbm, fastapi, uvicorn, pydantic, pydantic-settings, pyyaml; dev: pytest, hypothesis, pytest-cov, pytest-benchmark, ruff, mypy, httpx);
  - `config.py` + `config/default.yaml` with the `seed`, `runtime` and `data` sections only;
  - `pipeline.py` printing a timed banner;
  - `api/app.py` with `/v1/health`;
  - Makefile (all targets; unimplemented targets are **absent**, not stubs);
  - Dockerfile (python stage only; the `web` stage is added at I3), base images pinned by digest;
  - CI workflow, including a `web-scope` job: on pushes to `web` it fails if `git diff --name-only origin/main...HEAD` lists any path outside `src/web/` and `.codex/`;
  - `README.md` skeleton, `SUBMISSION.md` header + 8 headings, `docs/AI_AUDIT_LOG.md` seeded with the FBIL entry;
  - push; the owner creates the `web` worktree.
- **Files:** root files, `config/`, `src/valuation/{__init__,config,log,pipeline}.py`, `src/valuation/api/app.py` (with the request-ID + request-log middleware), `tests/unit/test_config.py`, `tests/unit/test_architecture.py` (the layer rules, which grow with each module), `tests/unit/test_log.py`, `tests/integration/test_health.py`, `.github/`.
- **Accept:**
  - `uv lock --check`, `make lint` (ruff incl. `T20` no-print), `make test` green;
  - the architecture test passes, and `/v1/health` returns an `X-Request-ID` and emits one JSON `request` log line;
  - `make run` builds the image and serves `/v1/health` in < 3 min cold (`make time-run` prints seconds);
  - an unknown config key raises;
  - CI is green on GitHub.

#### M1 — Pricing core · Thu 21:30–02:00 · tag `m1-pricing-core` · pillars C, Q · step-auditor on **Opus**
- **Tasks:** `calendar.py`, `daycount.py`, `schedule.py`, `pricing.py`, `solver.py` per §3.2–3.3; golden cases (leap year, holiday coupon, holiday redemption, short stub, settlement on a coupon date, zero coupon); Chandrupatla oracle; the Decimal/float parity test.
- **Accept:**
  - I1, I2, I3 pass;
  - solver ≥ 99.9% converge in ≤ 6 iterations on 10k random bonds;
  - `pytest-benchmark`: vectorised yield for 10k bonds vs a scalar Decimal loop on the same bonds. Record both numbers and the **speedup ×** (PDF §6 "throughput speedups");
  - edge cases go in `tests/edge_cases/test_pricing_edges.py`;
  - mypy strict is clean.

#### M2 — API contract freeze · Fri 08:00–10:00 · tag `m2-contract` · pillars E, L
- **Tasks:**
  - `api/schemas.py` (Pydantic models for every §5.1 endpoint), `make openapi`, `contracts/openapi.yaml` regenerated from it;
  - all fixtures in `contracts/FIXTURES.md`, hand-built but realistic and validated by `tests/integration/test_contract.py` (every fixture parses into its model; the export equals the committed YAML);
  - review the owner's `docs/design/*` (if present) against the contract.
- **Integration I1 (10:00):** the owner tells Codex "contract frozen". Codex merges `main` into `web` and generates TS types.
- **Accept:** the contract test is green; version 1.0.0; the Opus step-auditor checks the shapes against the mockups and FIXTURES.md. The owner reviews them at Gate 1; after that, changes are additive only.

#### M3 — Synthetic Indian market + data contract · Fri 10:00–13:30 · tag `m3-market` · pillars C, Q
- **Tasks:** `market/schema.py` (§3.1, I16), `market/generator.py` (§3.5), `market/stylized.py` + `make validate-data`, and `data/sample/holidays.csv`. Generate and commit the `data/sample/` evaluation dataset (`make sample`). The pipeline loads `data.dir` by default or generates when `data.source` = `synthetic`.
- **Accept:**
  - every stylized fact is within its band;
  - the INGARCH validator rejects α + β ≥ 1;
  - the generator is byte-identical for the same seed;
  - generating the default universe takes ≤ 15 s;
  - `DATA_DIR` pointing at a hand-made 5-bond folder loads;
  - `tests/integration/test_sample_data.py`: the committed `data/sample/` equals the generator output for the default seed, and passes the data contract + stylized-facts check. Total size ≤ 10 MB.

#### M4 — Curve + point-in-time store · Fri 13:30–16:30 · tag `m4-curve-pit` · pillars C, Q
- **Tasks:** `curve.py` (§3.4, separable NS) and `store.py` (§3.6, eligibility, one row per bond-day, strict ASOF + merge_asof oracle). Pipeline: curves for all days, then z-spreads for all eligible trades.
- **Accept:** I4 and I5 pass; the curve for all days fits in ≤ 10 s; the median fit RMSE is reported.
- **→ CP1 (16:30–17:30).** `opus-checkpoint` reviews M1–M4 against §3.2–3.6 and §3.15. It continues only on "safe to continue".

#### M5 — Baselines, features, spread model · Fri 17:30–21:30 · tag `m5-model` · pillars C, Q · `quant-reviewer` on the leakage audit
- **Tasks:** `features.py` (§3.7), `baselines.py` (§3.8), `model.py` (§3.9).
- **Accept:**
  - I6, I7 pass;
  - I13 for LightGBM (two fits byte-identical);
  - the leakage test passes (no feature timestamp ≥ target date);
  - median MAE beats B0 on a held-out month (number logged, not asserted as a threshold).

#### M6 — Conformal layer + engine · Fri 21:30–02:00 · tag `m6-conformal` · pillars C, Q, L · step-auditor on **Opus**
- **Tasks:** `conformal.py` (§3.10) and `engine.py` (§3.11: price map, fan, tier, evidence counts, explanation, insufficient evidence).
- **Accept:** I8, I9, I10, I12, I15, I20, I22 pass; an α change takes < 1 s without a retrain (timed test).

#### M7 — Backtest, statistics, crisis replay · Sat 08:00–11:30 · tag `m7-backtest` · pillars Q, C
- **Tasks:** `backtest.py`, `stats.py`, `crisis.py` (§3.13), artifacts JSON, and a generated `docs/BENCHMARKS.md` (calibration part).
- **Accept:**
  - I11, I19 pass;
  - the full pipeline takes ≤ 60 s;
  - the crisis replay shows the split-conformal minimum rolling coverage < the tracker's, with observed vs predicted recovery printed. If it does not, **report honestly**; never tune the generator to force it.
- **→ CP2 (11:30–12:30).** `opus-checkpoint` with the quant scope checks coverage claims, test implementations against the formulas, and leakage. It continues only on "safe to continue".

#### M8 — Real API, live config, live feed · Sat 12:30–15:30 · tag `m8-api` · pillars L, E, C
- **Tasks:** `state.py` and all routes over the snapshot; config preview/apply/rollback/history with hot/warm/cold classes; `POST /trades` (I17); `portfolio.py`: batch + NAV range and the quote checker `POST /quotes/check` (§3.14, I21); FastAPI serves `src/web/dist` if present.
- **Integration I2 (15:30):** `make local` serves the real API; Codex switches to live mode.
- **Accept:** I14, I17, I18, I21 pass; every fixture endpoint's live response validates against its schema (`test_contract_live.py`); a cold change returns 409.; `config_apply`, `config_rollback`, `trade_ingested` and `trade_rejected` log lines are asserted in tests (`caplog`)

#### M9 — Invariant suite, stress, benchmarks · Sat 15:30–19:00 · tag `m9-invariants` · pillars C, Q, E
- **Tasks:**
  - fill any gaps in I1–I22;
  - `make stress` (10× bonds via `config/stress10x.yaml`, which must finish and keep the invariants);
  - out-of-sample test: different seed and a different scenario, nothing retuned;
  - **adversarial live agent** (`src/valuation/agents/adversary.py` + `make adversary`, `tests/integration/test_adversarial_feed.py`). It posts to `POST /v1/trades`:
    - off-market prints;
    - sub-₹5 cr lots;
    - inter-scheme transfers;
    - duplicate `trade_id`s;
    - out-of-order timestamps;
    - bursts of eligible trades in one bond.

    Asserts:
    - ineligible prints never move any band;
    - duplicates are idempotent;
    - out-of-order is rejected (409);
    - an eligible burst moves the band and the tracker as the formulas say;
    - the API stays up (PDF mandate 4, "live opposing agents");
  - `pytest-benchmark`: p50/p95/p99 single valuation, batch bonds/s, α-switch latency, each over ≥ 5 repeats with a 95% CI;
  - **dynamic-workload benchmark** (`tests/benchmarks/test_load.py`, httpx async): concurrent valuation requests while the adversary agent ingests trades. Report p50/p95/p99, errors (must be 0) and throughput (PDF rubric: "resilient under dynamic workloads");
  - **latency bound:** a CI guard test that single-valuation p99 < `bench.p99_guard_ms` (config, generous, e.g. 50 ms). SUBMISSION §5 states it as an invariant with the measured value;
  - benchmark results to `artifacts/benchmarks.json` and `docs/BENCHMARKS.md`; `manifest.json` + `/model/info`.
- **Accept:**
  - all 22 invariants have named tests and pass;
  - coverage ≥ 85%;
  - stress run time is recorded.

  **All must-haves are done.**

#### M10 — Integration: Docker with frontend + e2e · Sat 19:00–21:00 · tag `m10-integration` · pillars E, L
- **I3 (19:00):** the owner merges `web` → `main`.
- **Tasks:** add the `web` stage to the Dockerfile; make `make run` serve the UI; `tests/integration/test_e2e.py` (TestClient: `/` returns the built index, each screen's endpoints respond, the batch upload flow works); a cold `make time-run` in CI.
- **Accept:** cold build + pipeline < 180 s on CI, with seconds logged; the UI is clickable at `localhost:8000` across all 5 pages and the Live config panel, and the guided tour runs end to end.

#### M11 — Hardening and rehearsal buffer · Sat 21:00–02:00 · tag `m11-hardening` · pillars C, E, L
- **No new features.** This block exists so the must-haves are excellent, not just present.
- **Tasks, in order:**
  1. fix everything the e2e run, the CP2 notes and the owner's UI review found;
  2. re-run `make time-run`, `make stress`, `make adversary` and the load benchmark; record the numbers;
  3. two full demo rehearsals with the guided tour on the Docker build; fix any rough edge seen on screen;
  4. start `docs/adr/*` drafts from the code as built.
- **Accept:** all invariants green on a cold Docker run; the demo runs twice with zero errors.

#### M12 — Docs and defense pack · Sun 07:30–10:00 · tag `m12-docs` · pillars E, L
- **Tasks:**
  - README (architecture flow, one command, `DATA_DIR`, stress, screenshots from Codex);
  - 4–6 ADRs (`docs/adr/`): separable NS; residual-to-anchor; fixed-band CQR + tracker; DuckDB PIT; config change classes; the Claude/Codex contract split;
  - `FAILURE_MODES.md`;
  - `CONSTRAINT_PLAYBOOK.md`;
  - `DEFENSE_PACK.md`: 11 questions with answers, 5 live changes with the exact key/file for each, demo flow, backup plan;
  - the SUBMISSION draft from real artifacts.
- **Accept:** `docs-checker` PASS (≤ 800 words, order, header, §8 has ≥ 1 real bug).

#### CP3 — Final audit · Sun 10:00–11:00 (Opus) · tag `v1.0-freeze`
- `opus-checkpoint` runs `.claude/AUDIT_CHECKLIST.md` → `.claude/AUDIT_REPORT.md`. Only blocking fixes are allowed.
- **Sun 11:00 code freeze.** After that, only `SUBMISSION.md`, `README.md` and `docs/` may change.
- **SHA rule:** a file can't contain its own commit's SHA. So:
  1. Finish every doc in commit **T** (tag `submission-content`), with the header hash field still empty.
  2. Make one last commit **U** (tag `submission`) that only writes T's SHA into the header: `Target Commit Hash: <T> (the following commit, tagged submission, adds only this line)`.
  3. Give the coordinator U's SHA. U is what the evaluation tools check out; it contains everything, including the filled header.
  4. Checks: `git diff T U --stat` shows exactly one line in SUBMISSION.md; `git diff v1.0-freeze U --stat` shows only SUBMISSION.md, README.md and `docs/` (the code is identical to the audited freeze).

### 6.3 Cut list (decide at these times; cut from the top)
The build session applies a due cut **automatically** when the "If behind" condition holds, records it in PROGRESS.md "Cuts taken" and as a SUBMISSION limitation, and reports it at the next gate. "Never cut" items are never cut without the owner.
| Decision time | If behind | Cut | Becomes limitation? |
|---|---|---|---|
| Fri 13:30 (end M3) | M3 > 30 min late | INGARCH → plain Poisson × regime (keep the dispersion test as xfail-free removal) | yes |
| Fri 21:30 (end M5) | M5 late | B2 similar-issuer step (B2 = same ISIN → same issuer → matrix roll); issuer EB feature | yes |
| Sat 02:00 | M6 late | fan horizons beyond 0 and 20; explanation contributions (keep anchor + waterfall step) | partly |
| Sat 12:30 (CP2) | M7 late | Diebold–Mariano vs B0 and B1 (keep vs B2), reliability beyond 3 levels (keep pooled Kupiec + Christoffersen + CP) | yes |
| Sat 19:00 | M9 not green | M11 turns into M9 catch-up; quote checker UI hidden if its endpoint is not green | partly |
| Sat 22:00 | Codex C4 late | animated Crisis Replay → static ECharts with a time slider | no |
| Sun 08:30 | M12 late | ADRs down to 3; MODEL_CARD | no |

**Never cut:** M0, M1, M6 core, the quote checker endpoint once green, Kupiec/Christoffersen/CP coverage, M8 config, M9 invariants, the 3-min run.

### 6.4 Risks
| Risk | Mitigation |
|---|---|
| 3-minute budget (cold Docker build + npm ci + LightGBM refits) | Pipeline ≤ 60 s budget, measured every milestone by `mandate-checker`; refit count and universe size in config; `num_threads` fixed; slim images; layer caching via `.dockerignore`; CI `time-run` gate from M0 |
| LightGBM non-determinism | `deterministic=True`, `force_col_wise=True`, fixed `num_threads`, `seed` → `bagging_seed`/`feature_fraction_seed`; I13 test; compare only within the same platform (CI Linux) |
| DuckDB strict ASOF support | Oracle test vs `merge_asof(allow_exact_matches=False)`; fallback to the `date − 1` bound or pandas; ADR |
| Unverified YTM compounding / rounding | Config keys (`pricing.compounding_per_year`, `pricing.round_dp`); OQ-1/OQ-2; stated assumptions; golden tests computed independently |
| Windows dev vs Linux eval | `.gitattributes eol=lf`; all runs in Docker; CI on Linux is the truth |
| Codex/Claude conflicts | Disjoint folders, separate worktree/branch, owner-only merges at I1–I4 |
| Contract drift | Export-diff test; fixture validation; live contract test at I2 |
| Circular synthetic data flatters coverage | Svensson hump + per-ISIN noise, OOS seed/scenario test, stated in SUBMISSION |

---

## 7. Gate report format (only at Gates 1, 2 and Final)
Between gates, each milestone writes one PROGRESS.md log line instead of a report.
```
Gate <1|2|Final> — Stage <A|B|C> (M<a>–M<b>): DONE (pushed, tags …, verified)
Per milestone: <M<n>: tests, audit verdict, seconds> (one line each)
Codex: <web tags audited, PASS/FAIL, open items in .claude/WEB_AUDIT.md>
Cuts taken: <none | list>
Pillar(s) + evidence: <pillar → test/benchmark/chart>
Built: <bullets>
Try it: <exact commands>
Tests: <passed/failed counts, coverage %, key timings, make run seconds>
Audit: <auditor + verdict; findings fixed>
Mandates: <mandate-checker table PASS/FAIL>
AI bugs logged: <none | ids in docs/AI_AUDIT_LOG.md>
Deviations: <none | list + why>
Questions: <none | list>
Next: <Stage B/C — waiting for your go-ahead | submission steps>
Next — paste this:
  Target: <this Claude session | Codex | none>
  <the exact message, in a code block>
```
Every gate report and every BLOCKED message ends with "Next — paste this" blocks: one for this session and one for Codex (or "none"). The only mid-stage message to the owner is the Codex start message right after M0 is pushed (I0).
If the owner must switch session or model (an Opus fix done by hand, or this session is lost or full), the message starts with **`SWITCH →`**, then names the target session and model, and gives the exact text to paste there and the text to paste back here afterwards. Otherwise never ask for a switch.

## 8. Session-start checklist
1. Read this file, `HANDOFF.md`, `PROGRESS.md`, `.claude/BLOCKERS.md` and `.claude/OPEN_QUESTIONS.md`.
2. Run `git status`, `git log --oneline -5` and `git config user.name`. Confirm the tree is clean and where you left off.
3. If a milestone is half-done, finish it first. Check any new Resolution in BLOCKERS or a new AUDIT_REPORT.
4. State the milestone, its time box and how far ahead or behind the §6.1 clock you are. If behind, name the cut-list decision that is due.

---

## 9. Agents, models, sessions, escalation

### 9.1 Who does what
- **Owner:** decisions, OPEN_QUESTIONS answers, go-aheads, merges `web` → `main`, GitHub settings, SUBMISSION header, defense.
- **Sonnet 5.5 (main session):** all normal coding, tests, docs.
- **Opus 5.5:** planning changes, math-critical step audits (M1, M6), checkpoints CP1–CP3, blockers. It runs via subagents, so the main session stays on Sonnet.
- **Haiku 5.5:** read-only or mechanical jobs via subagents.
- **Codex:** the frontend track per `AGENTS.md`, on branch `web` in its own worktree.

### 9.2 Subagents (`.claude/agents/`). The main session launches these **without asking**, for these jobs only
| Agent | Model | Fires when |
|---|---|---|
| `test-runner` | haiku | Before every commit; after any change batch; returns failures + counts + coverage only |
| `mandate-checker` | haiku | End of every milestone (after tests, before commit); returns PASS/FAIL table for M-1…M-7 + hardcoding grep |
| `step-auditor` | **opus** | End of every milestone except M4/M7 (covered by CP1/CP2), after `test-runner` has run the **full** suite (`make lint`, all pytest tiers, `make openapi` diff, `make pipeline`) |
| `web-auditor` | **opus** | At the end of every Claude milestone, for each new `web-c*` tag in `D:\Yubi project\yubi-web` (no owner action): audits that tag (scope, full npm checks, AUDIT_CHECKLIST Part C) and prepends PASS/FAIL + fix list to `.claude/WEB_AUDIT.md`, which Codex reads before each milestone. The owner merges `web` only when the latest entry is PASS |
| `quant-reviewer` | opus | M5 (leakage audit), and on demand when a coverage/statistical claim is written into docs |
| `opus-checkpoint` | opus | CP1 after M4, CP2 after M7, CP3 final audit Sun 10:00, any `BLOCKED — needs Opus` |
| `docs-checker` | haiku | Every edit of SUBMISSION.md/README.md (M12, Sun 11:00–14:00) |

No other subagent use unless the owner asks. Use the Explore agent only when a search genuinely spans many files.

### 9.3 Sessions and stages (switch sessions only when the model changes)
- **One Sonnet build session for M0–M12,** continued across sleep, breaks and usage-limit resets (after a limit reset the owner types `continue`). Rely on auto-compaction; never open a new session at a milestone boundary.
- **Opus runs as subagents inside it** (`step-auditor`, `web-auditor`, `quant-reviewer`, `opus-checkpoint`), so it never needs a switch.
- **Other sessions:** Codex, one session for C0–C8 in `D:\Yubi project\yubi-web`; the Figma design session (D0), which writes only `docs/design/`.
- **A new Claude session only** when the model changes or the build session is lost (SWITCH_GUIDE §4).

**Stages.** Inside a stage, milestones run back to back: each one gets its full tests, Opus audit and mandate check, then commit, push, tag and a PROGRESS.md log line, with no report and no wait.

| Stage | Milestones | Automatic inside | Gate (owner) |
|---|---|---|---|
| A · Engine (Fri) | M0 → M6 | Opus step-auditor each; CP1 after M4; quant-reviewer at M5; contract frozen at M2 | **Gate 1** after M6 |
| B · Proof + API (Sat) | M7 → M9 | Opus step-auditor each; CP2 after M7 | **Gate 2** after M9, then the owner merges `web` (I3) |
| C · Ship (Sat eve → Sun) | M10 → M12 + CP3 | Opus step-auditor each; docs-checker | **Final** after CP3: freeze + submission |

Between gates the session stops only for `BLOCKED — needs owner`, `SWITCH →`, or an audit still failing after the Opus fix attempt.

### 9.4 Checkpoints
- At CP1, CP2 and CP3 the main session launches `opus-checkpoint` with the job name.
- It relays the report to the owner.
- It continues only if the report ends with `Checkpoint done — safe to continue.`
- Otherwise it lists what needs the owner and stops.

### 9.5 Stop rules (do not work around these)
Stop if:
1. the same failure survives **3 genuinely different fix attempts**;
2. you are tempted to delete/skip/loosen a test, add `# type: ignore`/`noqa` you can't justify, hardcode a number, tune the generator to make a result look good, or fabricate/estimate a result;
3. a mandate is at risk: run time > 150 s, an unpinned dependency, the layout, the 800 words;
4. a spec ambiguity is not covered by `.claude/OPEN_QUESTIONS.md`;
5. a needed change touches the §3 algorithm/defaults or the frozen contract;
6. there is an environment, git identity, push or visibility problem.

**How to stop:**
1. Leave the tree sane (never push broken code to `main`; `git stash` or a `wip/*` local branch is fine).
2. Append to `.claude/BLOCKERS.md`.
3. Start the message with exactly one of:
   - `BLOCKED — needs Opus: <one line> (see .claude/BLOCKERS.md B-<n>)`
   - `BLOCKED — needs owner: <question>`
4. Wait. For a "needs Opus" stop, the main session may launch `opus-checkpoint` itself (§9.2) and resume only after `Blocker B-<n> RESOLVED — safe to continue.`

### 9.6 Integration points with Codex
| ID | Time | What | Who |
|---|---|---|---|
| I0 | Thu ~18:45 | After M0's first commit and push: `git worktree add "../yubi-web" -b web` and start Codex there | Owner |
| I1 | Fri 10:00 | Contract 1.0.0 frozen (tag `m2-contract`); Codex merges `main` → `web` itself when it sees the tag, generates TS types | Codex, on the tag |
| I2 | Sat 15:30 | Real API up (tag `m8-api`); Codex merges `main`, runs `make local` and switches to live mode, reports mismatches in `.codex/CONTRACT_REQUESTS.md` | Codex, on the tag |
| I3 | Gate 2 (~Sat 19:00) | Owner merges `web` → `main` (latest WEB_AUDIT entry PASS); Claude adds the Docker web stage + e2e (M10) | Owner + Claude |
| I4 | Sun 10:00 | Web freeze; final merge `web` → `main` before CP3 | Owner |
