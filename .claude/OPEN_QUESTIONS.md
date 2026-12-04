# Open questions and assumptions

Status values: **ASSUMED** (proceed with the stated default and list it in SUBMISSION as an assumption) · **OWNER** (needs the owner's answer before the named milestone) · **RESOLVED** (answer recorded).

Do not decide an OWNER item yourself. If your task depends on one, stop: `BLOCKED — needs owner`.

## A. Owner details and process
| ID | Question | Needed by | Status / answer |
|---|---|---|---|
| OA-1 | GitHub username and repo name (repo must be public or reviewer-accessible) | M0 (Thu 18:30) | RESOLVED: `manoj291205/yubi-challenge-drishti`, public. Remote URL `https://manoj291205@github.com/manoj291205/yubi-challenge-drishti.git` (the username in the URL makes Git Credential Manager push as manoj291205, not the other gh login on this machine) |
| OA-2 | Git identity: `git config user.name` / `user.email` are set globally on this machine. Is that the identity to use? | M0 | OWNER (confirm) |
| OA-3 | Full name + roll number for the SUBMISSION header | Sun 13:30 (placeholders until then) | OWNER |
| OA-4 | Commit CLAUDE.md, AGENTS.md, HANDOFF.md, PROGRESS.md and `.claude/` as AI-workflow evidence? Default **yes** | M0 | ASSUMED yes |
| OA-5 | Owner-made screen designs in `docs/design/` (optional) | Fri 09:00 (core screens), Sat 09:00 (Crisis, Config) | OWNER (optional) |

## B. Domain assumptions (from the algorithm review; state each in SUBMISSION)
| ID | Assumption | Default used | Config key | Why it is an assumption | Status |
|---|---|---|---|---|---|
| OQ-1 | YTM compounding + Act/Act-SEBI year fraction | Annual effective; whole anniversary years + stub /365 or /366 if 29 Feb in stub | `pricing.compounding_per_year` | No primary source confirmed the corporate-bond convention (the SEBI circular covers dates only) | ASSUMED |
| OQ-2 | Price rounding | Full Decimal; round once to 4 dp HALF_EVEN at output | `pricing.round_dp` | No primary rounding rule found | ASSUMED |
| OQ-3 | Pre-18-Aug-2025 trades | Priced on holiday-adjusted (payment) dates | `pricing.pre_aug2025_use_payment_date` | Rule changed on 18 Aug 2025; synthetic dates are 2017–2019, so this rule is active for all of them | ASSUMED |
| OQ-4 | Traded fraction | 1.5% of ISINs per day | `market.arrivals.traded_fraction` | Derived from "400–500 of ~33,000" (SEBI speech), not a published statistic | ASSUMED |
| OQ-5 | INGARCH clustering parameters | α = 0.3, β = 0.5 + sensitivity sweep | `market.arrivals.alpha/beta` | No fitted values for Indian bonds found | ASSUMED |
| OQ-6 | Sector correlation | ρ = 0.45 (sensitivity 0.3–0.6) | `market.spreads.sector_rho` | No Indian estimate found | ASSUMED |
| OQ-7 | A / BBB spread levels | A ≈ 300 bp, BBB ≈ 500 bp | `market.spreads.base_bp` | Extrapolated; only AAA/AA are sourced | ASSUMED |
| OQ-8 | Crisis calibration | NBFC/HFC ×2 over 40 days, PSU flat, CORP ×1.3, G-sec −50 bp | `market.scenarios.ilfs.*` | Mixes 3y/5y series and dates (LEAP blog) | ASSUMED |
| OQ-9 | Staleness handling | No separate staleness model; Δt features + Mondrian staleness cells only | `conformal.staleness_edges_days` | Simpler and fully conformal; cell edges are a modelling choice | ASSUMED |
| OQ-10 | Rating timing | Known from the publication timestamp; lag 0 | `market.ratings.publication_lag_days` | Synthetic ratings have no real publication lag | ASSUMED |
| OQ-11 | Mondrian cell minimum | Merge below 20 calibration points | `conformal.min_cell` | Fewer gives unstable 95% bands | ASSUMED |
| OQ-12 | Tracker step | η = 0.1 × max calibration score, fixed | `conformal.tracker.eta_factor` | Paper default; a constant η keeps the bound clean | ASSUMED |
| OQ-13 | NAV range meaning | Sum of each bond's band edges, with no coverage claim; a calibrated portfolio band is a stated limitation | — | Bonds are correlated, so no simple coverage statement holds for the sum | ASSUMED |
| OQ-14 | Waterfall scope | Secondary-trade steps only; no primary-issue or polling steps | `waterfall.*` | No such data in the synthetic market | ASSUMED |
| OQ-15 | Instrument scope | Fixed-coupon bullets only | — | The endpoint map needs fixed cash flows | ASSUMED |
| OQ-16 | Runtime | Monthly refits × 3 quantile models fit within the 60 s pipeline budget | `backtest.refit_freq`, `model.lgbm.*` | Estimate; measured at M7. If over, reduce to quarterly refits (config) and say so | ASSUMED |
| OQ-17 | AMFI outlier-table columns | Read as **residual maturity** buckets (≤15 d / 15–30 d / >30 d), as CRISIL does | `waterfall.outlier_bp` | The published table is ambiguous | ASSUMED |
| OQ-19 | Convention of a quoted YTM entered in the quote checker | Treated as SEBI RFQ convention (May 2025): scheduled payment dates, no day-count adjustment, compounding `pricing.compounding_per_year` | `pricing.compounding_per_year` | Platforms may display YTM with other conventions; a mismatch shifts the verdict by a few bp | ASSUMED |
| OQ-20 | "Priced like" grade matrix | Letter grades (notches merged), tenor buckets from `waterfall.maturity_buckets`, cells need ≥ `flags.min_matrix_trades` (10) trades; flag at ≥ 1 grade worse | `flags.*` | Grade granularity and thresholds are modelling choices; finer notches would be too sparse in synthetic data | ASSUMED |
| OQ-21 | Month-end coupon dates | A maturity on a month-end rolls to month-end dues (30 Jun maturity gives 31 Dec coupons; 28 Feb non-leap gives 31 Aug); other days keep their day number, clamped | — | Indian same-day convention not separately sourced | ASSUMED |
| OQ-18 | Act/Act accrual basis | Days in the coupon period, between payment dates | — | Accrual convention not separately sourced | ASSUMED |

## C. Engineering questions raised during the build
(The coding session appends rows here. Use OWNER only when the answer changes code or behaviour.)
| ID | Question | Raised in | Status / answer |
|---|---|---|---|
| OQ-22 | Generator parameters the spec does not fix: the IL&FS shock holds its plateau until `persist_days` after the shock start (ramp included) and then decays over `scenarios.ilfs.decay_days`; the IL&FS and regime multipliers (`regime.spread_mult`) scale the whole additive spread; trading is busier in crisis (`regime.arrival_mult`) and thinner for lower ratings (`arrivals.notch_decay`); a share `noise.outlier_share` of prints are `noise.outlier_mult` times noisier; bond-level spread offset (`spreads.bond_sd_bp`) and tenor slope (`spreads.tenor_slope_bp`); spreads are additive in bp as §3.5 says, floored at `spreads.floor_bp`. The sector-correlation check reads about 0.02 below the configured rho (mean reversion), inside the +/- 0.05 band | M3 | ASSUMED; all values are config and cold-reload; none is in a model or a lookup table |
| OQ-23 | Holiday list in `data/sample/holidays.csv` is a representative NSE-style list for 2017-2019, not the official circulars; only the weekday holidays matter for the calendar | M3 | ASSUMED |
| OQ-24 | Rating moves publish at `ratings.publication_minute` (18:00 IST) on the event day; opening ratings are published the calendar day before `market.start` | M3 | ASSUMED |
| OQ-25 | Data contract rules beyond §3.1: non-empty tables; no padded ids; coupon <= `data.max_coupon_rate`, price <= `data.max_price`, notional <= `data.max_notional_cr`; one sector per issuer; every issuer rated; unique (issuer_id, published_ts); one maturity per gsec_id; trades on weekends or holidays are accepted (settlement simply rolls forward) | M3 | ASSUMED |
| OQ-26 | M4 choices the spec does not fix: the eligibility outlier test uses the sample SD (ddof 1) of the bond's base-eligible daily spreads over the previous `outlier_window_days` working days (by calendar position, strictly before the print's date); SD of 0 means no outlier; G-sec schedules are built with issue = first quote date minus 400 days; DuckDB reads registered DataFrames rather than Parquet files (same ASOF semantics, no disk round trip) | M4 | ASSUMED (ADR in M12) |
| OQ-27 | Curve weights are (1/duration)^2 on squared price errors, i.e. the sum of squared duration-scaled price errors, matching the reported yield-error RMSE; PSEUDOCODE M4 reads `w = 1/D` on r^2. G-secs have no issue date in the contract, so the schedule starts `curve.gsec_lookback_days` before the first quote (a limitation for real G-secs issued less than one coupon period before first quote) | CP1 | ASSUMED (ADR in M12) |
| OQ-28 | M5 choices the spec does not fix: the B1 matrix and the sector x rating index are trailing medians over `index.window_days` (20) working days; `waterfall.same_isin_days` is 20 working days; the AMFI outlier bands in `waterfall.outlier_bp` are illustrative values (the published table is ambiguous, OQ-17) measured against the grade x tenor matrix median, and only B2 uses them; the matrix uses merged letter grades and tenor buckets 0-2, 2-4, 4-7, 7+ years; modified duration is taken at the coupon as yield from the valuation date; `events.window_days` counts calendar days and reaffirmed ratings count as actions; the walk-forward embargo is in calendar days until M7 fixes the unit; the holdout month check is a smoke number, not the backtest | M5 | ASSUMED |
| OQ-29 | M6 choices the spec does not fix: a thin Mondrian cell widens its staleness window symmetrically around its bucket, then falls back to its whole rating bucket, then to all bonds; staleness and the calibration window and embargo count working days by grid position; I8 (coverage) is guaranteed only for unmerged cells with the tracker off; with the tracker on, bands nest across alpha by a running max over levels at or above alpha | M6 | ASSUMED (ADR in M12) |
