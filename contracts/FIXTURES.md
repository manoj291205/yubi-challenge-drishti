# Fixtures to freeze by Fri 4 Dec 10:00 IST (M2, Claude-owned)

- Every fixture is a JSON response body that must parse into its Pydantic model (`tests/integration/test_contract.py`).
- Values must be realistic and internally consistent: band order, nesting, tiers matching their thresholds, and coverage inside the CI flags. They are UI scaffolding only. **No fixture number may appear in SUBMISSION, README or docs.**
- All fixtures share one `config_hash` and `as_of` (2019-06-28), except the config fixtures, which show a change.

| File | Endpoint | Must exercise |
|---|---|---|
| `health.json` | GET /health | status ok, pipeline_seconds |
| `model_info.json` | GET /model/info | lib versions, metrics map |
| `market_overview.json` | GET /market/overview | full 4 sectors × 4 rating buckets heatmap; 2 curves (today and 20 days ago, model NS); 10 movers with all three tiers |
| `bonds_list.json` | GET /bonds | 50 items, mixed tiers, one `days_since_trade: null` |
| `valuation_liquid_aaa.json` | GET /bonds/{isin}/valuation | tier auto, step same_isin, narrow band, 4 fan horizons, priced_like AAA→AAA flag false |
| `valuation_stale_bbb_nbfc.json` | same | tier challenge, step matrix, wide asymmetric band, merged cell, **priced_like BBB→BB, gap 1, flag true** (shown in tier_reason) |
| `valuation_insufficient.json` | same | (a tiny judge `DATA_DIR` state, not the universe of the other fixtures: even the all-bonds group has n=14 < `min_cell`) status insufficient_evidence, band null, fan bands null, evidence with own_trades 0 and days_since_trade null |
| `bond_history.json` | GET /bonds/{isin}/history | ~40 trades incl. ineligible small lots; band history with one miss |
| `calibration_summary.json` | GET /calibration/summary | 16 cells + 8 unions; one cell below target; reliability at 0.8/0.9/0.95; Kupiec, Christoffersen ind/cc, DM vs B0, B1 and B2; scores for model/B0/B1/B2 |
| `crisis_replay.json` | GET /crisis/replay | ~250 dates ending at as_of (no look-ahead); `recovery_trades_split_observed` (added 4 Dec for the mockups' tracker-vs-split recovery panel); split dips well below target after the shock, tracker recovers; summary recovery numbers |
| `batch_request.json` | (request) POST /valuations/batch | 12 holdings incl. one unknown ISIN |
| `batch_response.json` | POST /valuations/batch | statuses ok / insufficient_evidence / unknown_isin; nav with `range_inr` (sum of band edges) and n_excluded ≥ 1; one row with priced_like_flag true; `elapsed_ms` (added 4 Dec for the Batch speed tile) |
| `config.json` | GET /config | ≥ 12 fields covering hot, warm and cold |
| `config_preview.json` | POST /config/preview | alpha 0.10 → 0.05: coverage up, width up, tier counts shift |
| `config_applied.json` | POST /config/apply, /rollback | previous_hash ≠ new hash |
| `config_history.json` | GET /config/history | initial, apply, rollback |
| `error_cold_change.json` | 409 | code cold_change, message names the command |
| `error_not_found.json` | 404 | code not_found |
| `error_invalid.json` | 422 | code invalid_input with a field list in detail |
| `trade_in.json` | (request) POST /trades | eligible trade |
| `trade_ingested.json` | POST /trades | covered false, tracker values, embedded valuation |
| `quote_check_in.json` | (request) POST /quotes/check | ISIN of the stale BBB NBFC bond + `yield_pct` |
| `quote_check_rich.json` | POST /quotes/check | verdict rich: quoted YTM below the band's lower yield, negative `gap_bp`, `band_position` null, tier **challenge** with the same `tier_reason` as `valuation_stale_bbb_nbfc.json` (same bond, same day), priced_like for the **quoted** spread: BBB→BBB, flag false (a rich quote is priced *better*, so the quote itself is not flagged) |
| `quote_check_inside.json` | POST /quotes/check | same bond and band as `quote_check_rich`; quoted clean price → spread 620 bp, verdict inside, gap 0, `band_position` 0.566; quoted spread priced like BB (flag true); added 4 Dec for the C2 quote-checker states |
| `quote_check_cheap.json` | POST /quotes/check | same bond; quoted YTM 14.70% → spread 780 bp, verdict cheap, `gap_bp` +45, `band_position` null, priced like BB (flag true); added 4 Dec |
| `quote_check_no_band.json` | POST /quotes/check | status insufficient_evidence, verdict no_band, band null, gap null, tier challenge |

After the freeze, changes are additive only (1.x), and only with the owner's OK. Codex requests go to `.codex/CONTRACT_REQUESTS.md` in its branch.
