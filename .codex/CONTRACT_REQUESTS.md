# Frontend contract requests

## Approved mockup gaps at I1

- Batch, `POST /valuations/batch`: the frozen response now includes `elapsed_ms`. Use it for total runtime and omit the p99 per-bond caption until a measured per-bond percentile is supplied.
- Calibration Lab, `GET /calibration/summary`: price-denominated typical width is absent. Use `mean_width_bp` as the headline width.
- Live config, `POST /config/preview`: the preview does not return a bond band. Omit the per-bond row until the selected bond has an independently available valuation at the preview alpha.

The rich quote fixture has `priced_like.flag: false`. The quote checker labels that response as having no flag. The Bond Valuation badge describes the bond's own classification.

## C2 fixture coverage

- Resolved in `5d0446c`: `POST /quotes/check` has recorded `inside`, `cheap`, `rich`, and `no_band` cases. An unmatched input explains that a recorded response is unavailable.
- Bond history, `GET /bonds/{isin}/history`: the recorded history belongs to the stale BBB sample. Other known fixtures show the empty history state.
- Bond Valuation, `GET /bonds/{isin}/valuation`: the first mover in `market_overview.json` has no matching frozen valuation. The default follows the selected or most recently viewed bond, then the first mover. The unavailable mover shows the empty state with bond search.

## C3 fixture coverage

- `GET /config`: expose `eval.alphas` so Calibration Lab can read the evaluated slider stops. Until then the slider uses the configured backend defaults of 80%, 90% and 95%.
- Calibration Lab, `POST /config/preview`: one frozen preview covers the 95% preset. Other slider selections show an unavailable preview with Retry. The test period start is absent from `CalibrationSummary`, so the page shows the frozen as-of date and backtest sample size.
- Batch, `POST /valuations/batch`: the frozen result covers the sample request. Other portfolios show a recoverable unavailable error in fixtures mode. Result rows provide holding value and value bounds. The table labels them as values and uses the bond-list fixture for issuer and rating.

## C4 fixture coverage

- Crisis Replay, `GET /crisis/replay`: frames are dated aggregate observations. They do not contain the total number of trades since the shock, nor the spread jump shown in the mockup. Show the recorded observed and predicted recovery counts and mark the per-frame count unavailable. Locate recovery on the dated series when it returns to target after dipping.

## C5 config coverage

- `GET /config`: supply an exact `command` for each cold field, including any prerequisite overrides. The drawer currently derives the override from the field key and current value.
- `GET /config` exposes no rating filter for the “AA bonds only” preset. The owner approved showing it as unavailable for C5. The drawer explains why the preset is disabled.
- `POST /config/preview` and `POST /config/apply` have recorded responses for the 95% preset. Lower lot size and custom changes send the appropriate fields, but do not have recorded previews. The fixture history provides the rollback hash, without elapsed time.
- The revised alpha has no corresponding full Bond or Calibration fixture. Refreshing those panels under the new hash shows unavailable data rather than displaying the original 90% values as 95%.

## C6 live integration

- Resolved in `955d36e`: FastAPI serves the built frontend from `src/web/dist` and falls back to its HTML on frontend routes. Verified direct page loads, a bond deep link, compiled assets, fonts and separate JSON routing under `/v1`.
- Bond Valuation and Live config, `GET /bonds/{isin}/valuation`: simultaneous reads of the same bond at 90% and 95% reproduced a 500 in `rating_before` on M8. The drawer requests the two live bands in sequence. Please verify concurrency safety on the backend.
- Home heatmap, `GET /bonds`: this route accepts exact ratings while `GET /market/overview` returns rating buckets. The frontend loads the selected sector and filters the documented M8 buckets across pages. Expose the bucket mapping if it becomes editable.
- `GET /config` now exposes `eval.alphas`. Calibration uses those live values and retains the three frozen defaults in fixture tests. The server classifies the lot-size preset as cold. The drawer uses the existing rerun workflow and never applies it over the live API.

## C7 live demo

- `GET /config` does not expose `scenarios.*` or `market.*`. The drawer can explain reruns for the fields it receives, and the merged backend now forwards their overrides. A live drawer walkthrough of the NBFC shock multiplier would require exposing its field and rerun command.
- `GET /crisis/replay` still does not return a per-frame trade count. The replay omits that metric and shows recorded observed, predicted and fixed-range recovery counts.

## C15 RangeLens contract gaps

- Crisis Replay, `GET /crisis/replay`: each frame returns tracker and split widths in basis points and rolling coverage. It has no interval endpoints or point estimates in either clean-price or spread units. With the contract frozen, a width-only glyph on a shared bp scale can show the comparison through the scrubber, with the model names and without a pupil or endpoint prices.
- Trades vs past intervals, `GET /bonds/{isin}/history`: historical intervals have only spread endpoints and median (`lower_bp`, `upper_bp`, `median_bp`). Trades have both spread and clean price, but only the spread can be tested against the recorded intervals. The history lens can use a shared spread axis and classify trade dots against the matching recorded band. The response has no historical tier.
- Batch, `POST /valuations/batch`: valued rows have `value_inr` and `value_band_inr`, not clean prices. The inline lens can use the returned holding value and bounds on a labeled INR axis.
- Price range ahead, `GET /bonds/{isin}/valuation`: fan horizons supply price bounds but no horizon-specific point estimate. A shared clean-price axis can use the known current fair price as the explicitly labeled reference.

The owner approved these four variants on 5 Dec 2026 IST. The heatmap and movers expose spreads or spread moves without price intervals, so their summaries carry no lens. No API changes requested.
