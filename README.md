# Drishti

An India-calibrated valuation engine for corporate bonds that rarely trade. For each bond it returns a point price and a prediction interval whose coverage is backtested against the next real trade, calibrated per rating and staleness cell, and corrected online when a shock hits. Yubi Engineering Campus Challenge, Problem 2: Illiquid Asset Valuation & Uncertainty Calibration.

## What sets it apart

| Claim | Evidence (from the committed artifacts) |
|---|---|
| Error bars that keep their promise | 90% band holds 0.902 of 4,614 next real trades (95% CI 0.893–0.911); Kupiec p = 0.61, Christoffersen p = 0.88 |
| Honest for every group, not just on average | Calibrated per rating × staleness cell; worst cell falls short by only 0.026 |
| Beats the way Indian funds value bonds today | Lower error than last trade, matrix and the AMFI/CRISIL waterfall on the sample (Diebold-Mariano p = 0.014, <0.0001, <0.0001); on other data the edge over last trade can vanish (DEFENSE_PACK Q8) |
| Survives an IL&FS-style shock | Online tracker lifts the minimum rolling coverage from 0.58 (static band) to 0.74 |
| Built to be attacked | A live hostile agent passes 16 of 16 checks; an out-of-sample run needs no retuning; a 10× universe keeps the invariants |
| Changes live, no retrain | Switch 90% → 95% in 783 ms with preview, apply, rollback and a config hash |

## Run

```
make run
```

This builds the image, runs the pipeline on the committed sample data in `data/sample/` and serves the API and the web app at http://localhost:8000. Prerequisites: Docker, and `make` for the one-command form. Without `make`:

```
docker build -t yubi-p2 .
docker run --rm -p 8000:8000 yubi-p2
```

The pipeline itself takes about 15 s inside the container (14 to 18 s over several runs). The cold build (base images, Python and npm dependencies) dominates the time and depends on the network; `make time-run` prints the total. The 3-minute budget is checked in CI (`run-budget` job: cold build plus pipeline 139 s on `ubuntu-latest`).

Local work needs `uv`, `make` and Node 22: `make local` builds the web app, installs the locked Python environment, runs the pipeline and serves on port 8000.

| Command | What it does |
|---|---|
| `make test` | Full test suite with the Hypothesis `ci` profile and coverage (gate 85%) |
| `make lint` | ruff and mypy strict |
| `make pipeline` | Pipeline only, no server |
| `make stress` | Same pipeline on a 10x universe (`config/stress10x.yaml`) |
| `make bench` | Latency, batch throughput, alpha-switch, dynamic-load and solver-speedup benchmarks; the numbers are copied by hand into `docs/BENCHMARKS.md` |
| `make adversary URL=http://localhost:8000` | Live opposing agent that posts hostile trades to a running API |
| `make validate-data` | Stylized-fact checks on the synthetic market |
| `make sample` | Regenerates `data/sample/` from the default seed |
| `make openapi` | Regenerates `contracts/openapi.yaml` from the API schemas; `tests/integration/test_contract.py` fails if the committed file differs |

## Data

The sample evaluation data is committed in `data/sample/` (bonds, trades, G-sec quotes, ratings, holidays): 1,877 bonds from 400 issuers (1,401 still alive on the last date), 2017 to 2019, with an IL&FS-style shock on 2018-09-21. It is synthetic, calibrated to published Indian market numbers; a test asserts the files equal the generator's output for the default seed. The model never reads the generator's ground truth.

To run on other data, put these five CSV files in a folder (Parquet works too). Every file is checked on load by `src/valuation/market/schema.py`; bad input stops the run with a `DataContractError` naming the file, row and column.

| File | Columns |
|---|---|
| `bonds.csv` | `isin` (unique), `issuer_id`, `sector` (PSU, NBFC, HFC or CORP), `issue_date`, `maturity_date` (YYYY-MM-DD), `coupon_rate` (decimal, 0.1145 for 11.45%), `coupon_freq` (1 or 2), `face` |
| `trades.csv` | `trade_id` (unique), `isin`, `trade_ts` (ISO 8601 with time zone, e.g. 2017-01-02T10:13:54+05:30), `price` (clean, per 100), `notional_cr` (rupees crore), `is_inter_scheme` (true/false or 1/0) |
| `gsec_quotes.csv` | `date`, `gsec_id`, `maturity_date`, `coupon_rate`, `coupon_freq` (1 or 2), `clean_price` (at least `curve.min_quotes`, default 4, quotes per day) |
| `ratings.csv` | `issuer_id`, `rating` (AAA, AA+, AA, AA-, A+, A, A-, BBB+, BBB, BBB-, BB, B, C or D), `published_ts` (ISO 8601 with time zone) |
| `holidays.csv` | `date`, `name` |

Months before your data are skipped. The crisis replay is produced only when the backtest spans `scenarios.ilfs.start_date`; set `YUBI__scenarios__ilfs__start_date=...` to a shock date in your data. Then run:

```
make run DATA_DIR=path/to/folder
```

This form works from PowerShell, cmd and sh; a relative path is taken from the repo folder, and a path with spaces needs quotes. `make run` mounts the folder read-only into the container, and `HOST_PORT=8080` serves on another port if 8000 is taken. Without `make`: `docker run --rm -p 8000:8000 -v /abs/path/to/folder:/judge-data:ro -e DATA_DIR=/judge-data yubi-p2`.

Set `YUBI__data__source=synthetic` to generate a market instead. Any config key can be overridden as `YUBI__section__key=value` (see `.env.example`).

## How it works

```
data/sample/*.csv ──> schema validation ──> G-sec zero curve (separable Nelson-Siegel, every day)
        └─ trades ──> eligibility filter ──> z-spread per trade ──> one row per bond-day (DuckDB, strict point-in-time)
                                                   │
          anchor = last spread + learned share of the sector x rating index move
                                                   │
        LightGBM quantiles (10/50/90) on the residual to the anchor, monotone in rating notch
                                                   │
   fixed-band conformal (CQR) per rating x staleness cell + online quantile tracker per cell
                                                   │
        spread band ──> price band (exact, price is strictly decreasing in spread) ──> tier + evidence
                                                   │
 walk-forward backtest ──> coverage, Kupiec, Christoffersen, Clopper-Pearson, Diebold-Mariano vs 3 baselines
                      └──> IL&FS replay: split conformal vs tracker ──> artifacts/*.json ──> FastAPI ──> React app
```

Layers, enforced by `tests/unit/test_architecture.py`: pure core (pricing, curve, features, model, conformal, engine, stats; no I/O, clock or logging) → data (`market/`, `store`) → orchestration (`backtest`, `crisis`, `pipeline`, `state`, `agents`) → interface (`api/`). Dependencies only point down.

| Module | Role |
|---|---|
| `calendar`, `daycount`, `schedule` | Working days, Act/Act-SEBI fractions in exact integers, cash-flow schedule with due and payment dates |
| `pricing`, `solver` | Decimal pricing at the boundary, vectorised safeguarded Newton for yield and z-spread (SciPy Chandrupatla is the test oracle) |
| `curve` | Separable Nelson-Siegel: a grid over tau, linear betas, no local minima |
| `store`, `features` | Point-in-time store, anchor, sector x rating index, issuer effect, waterfall step |
| `baselines` | B0 last trade, B1 matrix roll, B2 simplified AMFI waterfall |
| `model`, `conformal`, `engine` | Quantile model, calibrated band, tracker, price map, fan, tier, evidence |
| `backtest`, `stats`, `crisis` | Walk-forward evaluation, tests, shock replay |
| `state`, `api/` | Immutable snapshot, live config, live trade feed, HTTP |
| `agents/adversary.py` | The live opposing agent |

## Using it

The web app has five pages and a Live config panel that opens over any of them:

- **Home:** the problem, three proof tiles read from the backtest artifacts, a market heatmap and the guided demo.
- **Bond Valuation:** price and band in spread, yield and price, a fan chart over staleness horizons, the contributions behind the median, the tier and its reason, and a quote checker (quoted price or yield → rich, cheap or inside, with the gap in bp).
- **Calibration Lab:** reliability diagram, per-cell coverage with exact intervals, test results, errors against the three baselines.
- **Crisis Replay:** rolling coverage of the static band against the tracker through the 2018 shock.
- **Batch Valuation:** CSV of holdings → per-bond values, NAV total and NAV range.
- **Live config:** change alpha, lot size, tier thresholds or tracker settings, preview the effect, apply, roll back. Every response carries the config hash.

Changes are classed hot (recompute the band, about 0.8 s, no retrain), warm (re-evaluate from cached predictions) or cold (the API answers 409 and names the `make run YUBI__...` command, because the data or model must be rebuilt).

API reference: `contracts/openapi.yaml` (the running app has no `/docs` page). Main routes under `/v1`: `bonds/{isin}/valuation`, `valuations/batch`, `quotes/check`, `calibration/summary`, `crisis/replay`, `config` (+ `preview`, `apply`, `rollback`, `history`), `trades` (live feed), `model/info`.

## What is and is not claimed

- No lookup tables in the model: it learns from trades. Two tables exist only as config inputs: the AMFI outlier band used by the baseline B2 we compare against, and the rating-transition matrix used by the generator. The rating order is an ordinal encoding.
- The data is synthetic. The generator uses a Svensson hump, per-ISIN noise, Ornstein-Uhlenbeck spreads with a sector factor and INGARCH arrivals, while the fitter uses plain Nelson-Siegel and LightGBM, so coverage is not a tautology; an out-of-sample test (different seed, smaller universe, milder and later shock, nothing retuned) guards it. Real NSE/BSE trade reports and the FBIL curve are the next step.
- Scope: fixed-coupon bullet bonds. No FRNs, callables, amortisers or step-ups. The waterfall baseline uses only secondary-trade steps.
- Assumptions that the sources do not fix (compounding, rounding, traded fraction, sector correlation, rating spread levels) are listed with their config keys in `docs/OPEN_QUESTIONS.md`.

More: `docs/BENCHMARKS.md` (generated numbers), `docs/adr/` (six decisions), `docs/FAILURE_MODES.md`, `docs/CONSTRAINT_PLAYBOOK.md`, `docs/DEFENSE_PACK.md`, `docs/AI_AUDIT_LOG.md`.
