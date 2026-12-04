# Drishti pseudocode (authoritative build guide, written by Opus)

**How to use this file.**
- Before coding any module, the builder (Sonnet main session, or Codex for §W) reads that module's section here **and** the matching CLAUDE.md §3 section.
- CLAUDE.md §3 wins on formulas and defaults. This file wins on *structure*: function boundaries, data flow, order of operations and edge cases.
- If the two disagree, stop with `BLOCKED — needs Opus: pseudocode vs spec at <section>`; do not pick one silently.
- Items marked **⚠ DECISION** are choices the spec left open. Opus has proposed a default, but the owner must OK it before that module is built. They are all listed in §Z.
- `cfg.x.y` means config key `x.y` (CLAUDE.md §3.12). No literal in this file becomes a literal in code unless CLAUDE.md §0.2 allows it (mathematical constants, unit conversions).
- Notation: `bp = 1e-4`; spreads in bp unless named `_dec`; dates are `date`; arrays are NumPy unless typed otherwise. `→` is a return type. `raise X` means fail loudly with a typed error.
- Layer tags: **[core]** pure, **[data]** I/O, **[orch]** orchestration, **[api]** HTTP (CLAUDE.md §4). A [core] function never logs, reads the clock, touches files or holds module state.

Contents: M0 skeleton · M1 pricing core · M2 contract · M3 market · M4 curve + PIT · M5 features, baselines, model · M6 conformal + engine · M7 backtest, stats, crisis · M8 state, config, API, portfolio, quotes, live feed · M9 adversary, stress, benchmarks · W web app logic · Z decisions for the owner.

---

## M0 · Skeleton

### `config.py` [core types]
```
class Section(BaseModel, frozen=True, extra="forbid")     # every section inherits this
Field(..., json_schema_extra={"reload": "hot"|"warm"|"cold"}) on every leaf field

class Settings(BaseSettings, frozen=True, extra="forbid"):
    seed: int
    runtime: RuntimeCfg      # serve: bool, port: int
    data: DataCfg            # source: Literal["dir","synthetic"], dir: Path
    logging: LoggingCfg      # format: Literal["json","text"], level: str
    ... further sections added by the milestone that first needs them (never earlier)

    model_config = SettingsConfigDict(env_prefix="YUBI__", env_nested_delimiter="__")

    @model_validator(after)  cross-field checks, e.g.
        arrivals.alpha + arrivals.beta < 1
        conformal.staleness_edges_days strictly increasing, first = 0
        0 < conformal.alpha < 0.5
        every alpha in eval.alphas in (0, 0.5)

def load_settings(yaml_path, env, config_file: Path | None) → Settings:
    # order per CLAUDE.md §3.12: YAML → env overrides → CONFIG_FILE (last wins); test this order
    raw = yaml_load(yaml_path)
    raw = deep_merge(raw, env_overrides(env, prefix="YUBI__"))
    if config_file: raw = deep_merge(raw, yaml_load(config_file))
    return Settings.model_validate(raw)                            # extra keys → ValidationError

def config_hash(s: Settings) → str:
    canon = json.dumps(s.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return sha256(canon.encode()).hexdigest()[:12]

def reload_class(dotted_key) → "hot"|"warm"|"cold":   read json_schema_extra of that field; unknown key → KeyError
def with_changes(s, changes: dict[str, Any]) → Settings:   # used by preview/apply
    d = s.model_dump(); for k, v in changes: set_dotted(d, k, v)  (unknown path → ConfigError)
    return Settings.model_validate(d)
```
Tests: unknown key raises (I18); invalid combo raises; hash stable across dict order; env override wins over YAML.

### `log.py` [orch helper]
```
class JsonFormatter(logging.Formatter):
    format(record) → json.dumps({"ts": iso_utc(record.created), "level": record.levelname,
                                 "event": record.msg, "config_hash": CURRENT_HASH_CTX.get(),
                                 **record.__dict__.get("fields", {})}, sort_keys=True)
def setup(cfg.logging) → None          # one handler on stdout, format json|text, level
def event(logger, name, **fields)      # logger.info(name, extra={"fields": fields})
CURRENT_HASH_CTX: ContextVar[str]      # set by state on swap and by API middleware
```
Never log secrets or full data rows; errors log `code` + identifiers only.

### `pipeline.py` [orch] (M0 version: banner only; grows each milestone)
```
def main(argv) → int:
    t0 = perf_counter(); cfg = load_settings(...); log.setup(cfg.logging)
    for stage_name, fn in STAGES:          # list grows: load, validate, curve, pit, backtest, crisis, final_fit, write
        ts = perf_counter(); ctx = fn(ctx, cfg); event("stage", name=stage_name, seconds=perf_counter()-ts)
    event("pipeline_done", seconds=perf_counter()-t0)
    print_summary_table(ctx) via logger
    if cfg.runtime.serve: uvicorn.run("valuation.api.app:app", port=cfg.runtime.port)
```

### `api/app.py` (M0)
```
app = FastAPI(version="1.0.0")
middleware request_id:
    rid = request.headers.get("X-Request-ID") or uuid4().hex
    t = perf_counter(); resp = await call_next(request)
    resp.headers["X-Request-ID"] = rid
    event("request", method, path, status=resp.status_code, ms=elapsed, request_id=rid)
GET /v1/health → {status:"ok", version, pipeline_seconds, meta}
```

### `tests/unit/test_architecture.py`
```
LAYER = {"core": [...], "data": ["market", "store"], "orch": [...], "api": ["api"]}
for each .py under src/valuation: parse with ast; collect imported valuation.* modules
assert layer(imported) ≤ layer(importer)      # core=1 < data=2 < orch=3 < api=4
assert core modules import none of {fastapi, duckdb, uvicorn, logging, time, datetime.now usage, os, pathlib, random}
assert no module imports valuation.api; api does not import market.generator
```

---

## M1 · Pricing core (all [core])

### `calendar.py`
```
@dataclass(frozen) class Calendar: holidays: frozenset[date]
def is_working(cal, d) → bool: d.weekday() < 5 and d not in cal.holidays
def next_working(cal, d) → date:  while not is_working(d): d += 1 day
def prev_working(cal, d) → date:  while not is_working(d): d -= 1 day
def add_working(cal, d, n) → date: step n working days forward (n ≥ 0)
def working_days_between(cal, a, b) → int: count working days in (a, b]   # used for Δt
```
Vectorised variant for Δt over arrays: precompute a sorted NumPy array of working days; `searchsorted(b) - searchsorted(a)`.

### `schedule.py`
```
@dataclass(frozen) class CashFlow: due: date; pay: date; amount: Decimal   # per 100 face
def build_schedule(bond, cal) → list[CashFlow]:
    step = 12 // bond.coupon_freq months
    dues = []; d = bond.maturity
    while d > bond.issue: dues.append(d); d = add_months_eom(d, -step)
        # add_months_eom: if the start is the month's last day, stay on last day
    dues.reverse()                       # first period may be a short stub from issue
    flows = []
    for j, due in enumerate(dues):
        start = bond.issue if j == 0 else dues[j-1]
        coupon = 100 * bond.coupon_rate / bond.coupon_freq
        if j == 0 and is_stub(start, due, step): coupon *= yearfrac_actact(start, due) * bond.coupon_freq
        is_last = (due == bond.maturity)
        pay = prev_working(cal, due) if is_last else next_working(cal, due)    # SEBI Annex E
        amount = coupon + (100 if is_last else 0)
        flows.append(CashFlow(due, pay, Decimal(amount)))
    return flows
```
Zero coupon (`coupon_rate == 0`): a single flow of 100 at maturity. Edge cases tested: maturity on a holiday, EOM, leap day, short stub. I3: due-date price = payment-date price when no holidays; redemption on a holiday is paid the previous working day; leap-year goldens.

⚠ DECISION D-1: stub coupon amount. Proposed: pro-rata by Act/Act-SEBI fraction × freq (above). Alternative: full coupon. Owner/OQ-1 confirms.

### `daycount.py`
```
def yearfrac_actact(a: date, b: date) → Fraction:          # Act/Act-SEBI, exact
    if b <= a: return Fraction(0) if b == a else -yearfrac_actact(b, a)
    years = b.year - a.year
    while add_years(b, -years) < a: years -= 1       # whole anniversaries counted directly from b (no drift)
    end = add_years(b, -years)                        # add_years: 29 Feb → 28 Feb in a non-leap year
    stub_days = (end - a).days
    denom = 366 if contains_feb29(a, end) else 365      # 29 Feb in (a, end]
    return Fraction(years) + Fraction(stub_days, denom)
def accrued(flows, settle, coupon_freq) → Decimal:
    prev, nxt = the coupon flows with prev.pay ≤ settle < nxt.pay (issue date if none before)
    if settle == prev.pay: return 0                       # settlement on a coupon date
    coupon = nxt coupon part (exclude redemption)
    return coupon * (settle - prev.pay).days / (nxt.pay - prev.pay).days
```
Integer days and `Fraction` only; convert to float once, at the array boundary.

### `pricing.py`
```
def times(flows, settle, use_payment_date: bool) → (t: float[], cf: float[]):
    keep flows with (pay if use_payment_date else due) > settle
    t_j = float(yearfrac_actact(settle, due_j or pay_j)); cf_j = float(amount_j)

def dirty_from_yield(t, cf, y, m) → float:        Σ cf · (1 + y/m)^(−m·t)
def d_dirty_dy(t, cf, y, m) → float:              Σ −t · cf · (1 + y/m)^(−m·t − 1)
def dirty_from_z(t, cf, df_curve, z, m):          Σ cf · df_curve(t) · (1 + z/m)^(−m·t)
def d_dirty_dz(...)                               analogous derivative

# Decimal twins for reported numbers
def dirty_from_yield_dec(flows, settle, y: Decimal, m) → Decimal   with localcontext(prec=cfg.pricing.decimal_prec)
def round_price(p: Decimal) → Decimal: p.quantize(Decimal(10) ** -cfg.pricing.round_dp, ROUND_HALF_EVEN)

def use_payment_dates(trade_date, cfg) → bool:
    return cfg.pricing.pre_aug2025_use_payment_date and trade_date < SEBI_DUE_DATE_RULE_FROM
    # SEBI_DUE_DATE_RULE_FROM = date(2025, 8, 18): a named regulatory constant with the circular cited
    # in a comment (allowed by CLAUDE.md §0.2 as a regulatory rule, not a tunable)
```
Batch form: pad bonds to a common max flow count; arrays `T[n,k]`, `CF[n,k]` with zeros on padding; all functions broadcast over rows.

### `solver.py` (vectorised safeguarded Newton, "rtsafe")
```
def solve(f_and_df, target: float[n], x0: float[n], lo, hi, tol, max_iter) → (x, converged: bool[n], iters: int[n]):
    x = clip(x0, lo, hi); a = full(n, lo); b = full(n, hi)
    active = ones(n, bool); iters = zeros(n)
    for it in range(max_iter):
        fx, dfx = f_and_df(x[active]); r = fx - target[active]
        done = abs(r) < tol; mark converged where done; active[active] &= ~done
        if not active.any(): break
        # keep the bracket: price falls as rate rises
        a = where(r > 0, x, a); b = where(r < 0, x, b)            # (on active rows)
        newton = x - r / dfx
        bad = (newton <= a) | (newton >= b) | ~isfinite(newton)
        x = where(bad, (a + b) / 2, newton); iters[active] += 1
    return x, converged, iters               # non-converged rows are reported in the mask, x kept, never NaN

def approx_ytm(C, F, P, n_years): (C + (F − P)/n) / ((F + P)/2)

def ytm(bonds, dirty, settle, cfg) → (y, ok):   solve(dirty_from_yield, dirty, approx_ytm(...), cfg.solver.lo, cfg.solver.hi, cfg.solver.price_tol, cfg.solver.max_iter)
def zspread(bonds, dirty, settle, curve, cfg) → (z, ok):  same, f = dirty_from_z, x0 = approx_ytm − curve zero at maturity
def polish_dec(y, flows, settle, dirty_dec) → Decimal: one Newton step in Decimal for reported yields
```
Tests: I1 (doubling face doubles the Decimal price exactly); Chandrupatla oracle (SciPy, tests only); I2 round-trip and ≥ 99.9% within 6 iterations on 10k bonds; Decimal/float parity < 1e-8; benchmark vectorised vs scalar Decimal loop → speedup ×.

---

## M2 · Contract
```
api/schemas.py: one Pydantic model per contracts/openapi.yaml schema, same names and field names.
    Decimal fields serialise as strings. Meta = {config_hash, as_of, api_version}.
make openapi: app.openapi() → YAML, sort keys → diff against contracts/openapi.yaml (test fails on any diff)
tests/integration/test_contract.py: for each contracts/fixtures/*.json: Model.model_validate(json) passes
```

---

## M3 · Market (data layer)

### `market/schema.py` [data]
```
REQUIRED = {"bonds": {...cols: dtype}, "trades": ..., "gsec_quotes": ..., "ratings": ..., "holidays": ...}
def load_dir(path) → MarketData:
    for name in REQUIRED: find name.csv or name.parquet (exactly one) else raise DataContractError(file=name, reason="missing")
    df = read(file, dtype=str for decimal columns)
    check_columns(df, REQUIRED[name])                        # missing column → error with file + column
    check_types_and_ranges(df):                             # row-level: first bad row number in the message
        bonds: isin unique; sector in SECTORS; coupon_freq in {1,2}; coupon_rate ≥ 0; face > 0; maturity > issue
        trades: trade_id unique; isin ∈ bonds; price > 0; notional_cr > 0; trade_ts parseable IST
        ratings: rating in RATING_SCALE; issuer_id ∈ bonds.issuer_id
        gsec_quotes: clean_price > 0; maturity > date
        holidays: date unique
    sort trades by (trade_ts, trade_id); ratings by published_ts
    return MarketData(frozen dataclasses of DataFrames)
```
I16 tests: missing column, negative price, maturity < issue, duplicate trade_id each raise with file/row/column.

### `market/generator.py` [data] (seeded; writes the same files `load_dir` reads)
```
def generate(cfg.market, cfg.scenarios, seed, out_dir) → None:
    rng = np.random.default_rng(seed)       # one root; child streams via rng.spawn(k) in a fixed order
    days = working days in [start, end] from holidays_file
    issuers = draw n_issuers with sector ~ sector_shares, rating ~ rating_shares
    bonds = for each issuer: n ~ max(1, Poisson(bonds_per_issuer_mean)); tenor U{1..10}y; issue date in window; coupon = curve + base spread ± noise
    # rates
    beta[t] = AR(1) per factor (|phi| < 1) around means; zero(t, τ) = NS(beta[t]) + hump_bp · svensson_term
    gsec_quotes = for each day, a fixed set of G-sec bonds priced off zero(t) + N(0, gsec_noise_bp)
    # spreads (fair, per issuer, then per bond = issuer + bond noise + tenor slope)
    regime = Markov(p_enter, p_exit) per day
    sector_factor[t] ~ one-factor shocks with corr sector_rho
    s_issuer[t] = OU(base_bp[rating], ou_kappa, ou_sigma_bp) + issuer_re + sector_factor
    apply ILFS scenario: from start_date, ramp multiplier linearly to nbfc_mult/psu_mult/corp_mult over ramp_days; hold persist_days; gsec level shifts gsec_shift_bp over the ramp
    # ratings
    daily_P = matrix_root(transition_matrix, 1/len(working days per year))   # scaled to daily; D absorbing
        ⚠ DECISION D-2: matrix root can have negative entries; proposed: use the
          first-order approximation P_daily = I + (P_year − I)/252, clipped ≥ 0 and row-renormalised.
    ratings rows = every change, published_ts = event + publication_lag_days
    # arrivals: Poisson-INGARCH per ISIN
    mu_i heavy-tailed (lognormal), scaled by bisection so mean traded fraction = traded_fraction
    λ_t = mu_i·m(regime) + β·λ_{t−1} + α·N_{t−1};  N_t ~ Poisson(λ_t)
    # prints
    for each trade: size ~ lognormal (small_lot_share below ₹5 cr); inter_scheme ~ Bernoulli(share)
        σ = sigma_bp_at_5cr · (size/5)^(−size_exponent); spread = fair + N(0, σ); price = P(z = spread) via pricing
    write csv: bonds, trades, gsec_quotes, ratings, holidays (stable column order, fixed float format)
    write truth.parquet (fair spreads) only when asked (tests), never into data/sample
```
Determinism: no set iteration, no dict order dependence, fixed float formatting → byte-identical files (`test_sample_data.py`).

### `market/stylized.py` [data]
```
def check(md, cfg) → list[Check(name, value, band, ok)]:
    traded fraction per day vs target ± 0.3 pp
    dispersion index var(N)/mean(N) > 1
    within-sector daily spread-change correlation ≈ sector_rho ± 0.05
    crisis NBFC/PSU widening ratio ≈ nbfc_mult/psu_mult (tolerance in config)
    rating transitions: χ² goodness of fit vs matrix, not rejected at 1%
make validate-data → exit 1 if any not ok
```

---

## M4 · Curve + point-in-time store

### `curve.py` [core]
```
def ns_basis(t, τ) → [n,3]:  x = t/τ;  [1, (1−e^{−x})/x, (1−e^{−x})/x − e^{−x}]   (x→0 limit: [1,1,0])
def fit_day(gsecs: GsecDay, cfg.curve) → CurveFit(β, τ, rmse_bp):
    w = 1 / duration(gsec)                                     # inverse_duration weighting
    best = None
    for τ in cfg.curve.tau_grid:
        β = initial: least squares of approx yields on basis at maturities
        repeat cfg.curve.gn_iters:
            r = model_price(β, τ) − market_price            # per G-sec
            J = ∂price/∂β (analytic: Σ cf · DF · (−m t)·basis/(1+z/m)... )
            β −= solve((Jᵀ W J + ridge·I), Jᵀ W r)
        sse = Σ w r²;  keep (τ, β) with minimum sse (+ cond_penalty · cond(Jᵀ W J))
    rmse_bp = sqrt(mean((yield_err)²))/bp
def zero(fit, t), df(fit, t, m) = (1 + zero/m)^(−m t)
def fit_all(days) → dict[date, CurveFit]   (loop of fit_day; vectorise over τ grid)
```
I4: DF ∈ (0,1] non-increasing over observed maturities; recovers known β with < 0.5 bp price error; deterministic.

### `store.py` [data]
```
def trade_spreads(md, curves, cal, cfg) → DataFrame[trade_id, isin, date, ts, z_bp, notional_cr, is_inter_scheme]:
    settle = add_working(cal, trade_date, cfg.pricing.settlement_lag_days)
    dirty = clean + accrued(settle); z = zspread(..., curves[trade_date])   (vectorised by date)
    drop non-converged rows into a rejected log with reason (never silent)

def eligible(trades, cfg) → mask:
    base = (notional_cr ≥ cfg.eligibility.min_lot_cr) & ~is_inter_scheme
    trailing mean/sd of the bond's *base-eligible* daily spreads over the previous W working days (dates < d)
    outlier = |z − mean| > cfg.eligibility.outlier_sd · sd        (sd defined only when ≥ 3 points; else not an outlier)
    return base & ~outlier
    ⚠ DECISION D-3: W (outlier window) is not in the spec. Proposed new key
      eligibility.outlier_window_days = 60, and the "< 3 points → keep" rule.

def daily(trades_eligible) → DataFrame[isin, date, s_bp, n_trades, notional]:
    sort by (ts, trade_id); groupby(isin, date): s = Σ z·notional / Σ notional

def pit_join(left: DataFrame[isin, d], right: DataFrame[isin, date, ...]) → left + last right row with date < d:
    duckdb: SELECT ... FROM left ASOF LEFT JOIN right ON left.isin = right.isin AND right.date < left.d
    (fallback if strict < unsupported: right.date <= left.d − 1 day; ADR)
ratings_asof(isins/issuers, d) → rating with published_ts < d (same ASOF)
```
I5: oracle vs `pandas.merge_asof(allow_exact_matches=False)`; shuffled input gives identical output; a trade's own print never appears in its own feature row.

---

## M5 · Features, baselines, model

### `features.py` [core]
```
cell_g(bond, rating) = (sector, rating_bucket(rating))
def index_series(daily, ratings, cfg) → I[g, d]:
    for each day d: I_g(d) = median of eligible daily spreads in cell g with date in [d − index.window_days, d)
    forward-fill gaps; a cell with no history yet = NaN until first value

def build_rows(targets: DataFrame[isin, d, s_next?], daily, I, ratings, bonds, cal, cfg) → Features:
    # targets = one row per (isin, d) to value; s_next present for training/eval rows
    last = pit_join(targets, daily)               # s_last, d_last, notional_last (strictly < d)
    Δt = working_days_between(d_last, d)  (NaN → has_anchor = 0)
    g = cell_g(bond, rating_asof(d))
    if has_anchor: A = s_last + (I_g(d) − I_g(d_last))
    else:          A = I_g(d)             # cohort median
        ⚠ DECISION D-4: if I_g(d) is NaN (empty cell) use the rating-bucket index, then the all-bond index.
    y = s_next − A                         # training/eval only
    issuer_effect = Σ residuals of the issuer's *other* bonds before d / (n + issuer.shrink_k)
                    # residual = s − A for their past eligible days; new issuer → 0
    X = [Δt, log1p(Δt), rating_notch, sector (categorical), resid_maturity, mod_duration, coupon,
         has_anchor, index_move = I_g(d) − I_g(d_last), notional_bucket_last, rating_action_30d, issuer_effect]
    step = waterfall_step(isin, d)           # same_isin | same_issuer | similar_issuer | matrix
    evidence = {own_trades: count(isin, [d − lookback, d)), days_since_trade: Δt or None,
                issuer_trades: count(issuer other bonds, same window), cell_n: filled later by conformal}
        ⚠ DECISION D-11: lookback is not in the spec. Proposed: reuse waterfall.same_isin_days (no new key),
          so "own trades" means the same window the waterfall uses.
    return Features(X, A, y, step, evidence, meta: isin, d, g, Δt, rating)

def waterfall_step(...):
    same_isin      if the bond traded within waterfall.same_isin_days before d
    same_issuer    elif a same-issuer bond in the same maturity bucket traded in that window
    similar_issuer elif any bond in cell g traded in that window
    else matrix
```
Leakage test: for every row, every source timestamp < d.

### `baselines.py` [core]
```
matrix M[grade, tenor_bucket, d] = median eligible daily spread, dates < d   (letter grades, notches merged)
B0(row) = s_last if has_anchor else cell median I_g(d)
B1(row) = s_last + (M[grade, tb, d] − M[grade, tb, d_last]) if has_anchor else M[grade, tb, d]
B2(row): apply the AMFI liquidity-class outlier filter to candidate trades (waterfall.outlier_bp),
         then: same ISIN (latest within window) → same issuer, same maturity bucket (median) →
               similar issuer: cell g median → B1
         record step used
liquidity_class(isin, quarter) = traded-days share ≥ 50% liquid, 10–50% semi, < 10% illiquid
```

### `model.py` [core]
```
def fit(Xtr, ytr, cfg.model, seed) → Models:
    for q in cfg.model.quantiles:
        params = {**cfg.model.lgbm, objective:"quantile", alpha:q, deterministic:True, force_col_wise:True,
                  seed, bagging_seed:seed, feature_fraction_seed:seed, num_threads:cfg.model.num_threads,
                  }   # no monotone_constraints: LightGBM rejects them with the quantile objective (B-1)
        models[q] = lgb.train(params, Dataset(Xtr, ytr, categorical=["sector"]))
def predict(models, X) → (lo, med, hi, crossing_rate):
    R = stack(models[q].predict(X)); crossing_rate = mean(not sorted); R = sort(R, axis=quantile)
    return A + R[:,0], A + R[:,1], A + R[:,2]      # spread quantiles = anchor + residual quantiles
def contributions(models[0.5], X_row) → top 3 (feature, value_bp) by |value| from pred_contrib=True (drop bias column)
```
I6 (no crossing after sort), I7 (one-notch downgrade never lowers final median: perturb rating_notch +1, keep anchor), I13 (two fits byte-identical model strings).

---

## M6 · Conformal + engine

### `conformal.py` [core]
```
@dataclass(frozen) class Scores: by_cell: dict[CellId, (E_lo: sorted float[], E_hi: sorted float[], max_abs)]
CellId = (rating_bucket, staleness_bucket)

def calibrate(cal_rows: (lo, hi, y, cell)) → Scores:
    E_lo = lo − y;  E_hi = y − hi;  group by cell; sort each; keep max |E| for η

def resolve_cell(cell, scores, min_cell) → (CellId used, merged_into: str|None, n):
    order = [cell, staleness neighbours within same rating (nearest first), rating bucket union, ALL]
    first with n ≥ min_cell wins; n < min_cell everywhere → that last candidate with n (k may exceed n → insufficient)

def quantile(sorted_E, alpha) → float | None:
    n = len; k = ceil((n + 1) · (1 − alpha/2));  return None if k > n else sorted_E[k − 1]

def band(lo, med, hi, cell, scores, alpha, cfg, tracker: Tracker|None) → Band | Insufficient:
    used, merged, n = resolve_cell(...)
    Q_lo = quantile(E_lo[used], alpha); Q_hi = quantile(E_hi[used], alpha)
    if Q_lo is None or Q_hi is None: return Insufficient(n, used, merged)
    if tracker and cfg.conformal.tracker.enabled: Q_lo, Q_hi = tracker.q[used]   (see nesting rule below)
    L = lo − Q_lo; U = hi + Q_hi
    L = min(L, med); U = max(U, med)                      # clamp only widens
    return Band(L, U, n, used, merged)

class Tracker (immutable; update returns a new one):
    q[cell] = (q_lo, q_hi) initialised to the conformal quantiles at alpha
    eta[cell] = cfg.conformal.tracker.eta_factor · max_abs[cell]
    def update(cell, lo, hi, y, alpha) → Tracker:
        err_lo = 1 if y < lo − q_lo else 0;  err_hi = 1 if y > hi + q_hi else 0
        q_lo += eta · (err_lo − alpha/2);   q_hi += eta · (err_hi − alpha/2)
    order: trade time, ties (trade_ts, trade_id)

⚠ DECISION D-5 (α change with tracker on): re-initialise every tracker at the new α's conformal
   quantile and replay the stored post-calibration error sequence (cheap: it is cached). Keeps I9 timing.
⚠ DECISION D-6 (nesting with tracker): enforce I9 by monotone clamping across levels:
   q(α_small) = max(q(α_small), q(α_large)) per tail, computed for every α in eval.alphas.
```
I8 (width non-decreasing in Δt via staleness cells: test with scores where higher buckets have larger scores, and assert the *band* rule never shrinks when only Δt grows), I9, I12 (tracker bound on adversarial sequences for every prefix), I15.

### `engine.py` [core]
```
def value(bond, d, alpha, snap) → Valuation:
    f = features row for (bond, d)
    lo, med, hi = model.predict(f); contrib = model.contributions(f)
    b = conformal.band(lo, med, hi, f.cell, snap.scores, alpha, cfg, snap.tracker)
    settle = add_working(d, lag); flows = schedule(bond)
    point = price_from_z(med) → clean, dirty, accrued, yield
    if b is Insufficient:
        status = insufficient_evidence; band = None; fan = [h: None for h]; tier = challenge; reason = "Not enough comparable trades in cell <id> (n=<n>)"
    else:
        band = {spread:[L, U], price:[P(U), P(L)], yield:[ytm(P(U)), ytm(P(L))], level: 1 − alpha}   # P decreasing in z
        fan = for h in cfg.fan.horizons_days: band with Δt + h features and staleness cell of Δt + h
    pl = priced_like(med, bond, d, snap.matrix, cfg.flags)
    tier, reason = tier_rule(band, point, f, pl, cfg)
    evidence = f.evidence with cell_n = b.n
    return Valuation(status, point, band, fan, explanation{anchor_bp:A, last_spread_bp, index_move_bp,
                     has_anchor, waterfall_step, residual_bp: med − A, contributions}, tier, reason, pl, evidence, cell)

def half_width_price_bp(band, point) = (P_lo_edge_price − P_hi_edge_price)/2 / clean_point · 1e4
def tier_rule(...):
    if insufficient → challenge
    if half_width > tiers.challenge_bp → challenge ("Range ±X bp of price is too wide")
    if rating action within events.window_days → challenge ("Rating action on <date>")
    if half_width ≤ tiers.auto_bp and step ≤ tiers.auto_max_step and has_anchor and not (pl and pl.flag) → auto
    else review, with the first failing condition as the reason (priced-like text appended when flagged)
    ⚠ DECISION D-7: step order same_isin=1 … matrix=4 for comparison with auto_max_step.

def priced_like(spread, bond, d, matrix, cfg.flags) → PricedLike | None:
    tb = tenor_bucket(bond, d)
    usable = [(grade, M[grade, tb, d]) for grade if trades(grade, tb, < d) ≥ flags.min_matrix_trades]
    if len(usable) < 2: return None
    implied = argmin over usable of |M − spread|, ties → worse grade
    gap = grade_index(implied) − grade_index(letter(bond.rating))
    return {actual, implied, gap_grades: gap, flag: gap ≥ flags.priced_like_min_grades}
```
I10 (P(z_hi) ≤ P̂ ≤ P(z_lo)), I15, I20, I22 (monotone: sweep spread up → implied grade never improves).

---

## M7 · Backtest, statistics, crisis

### `backtest.py` [orch]
```
def walk_forward(md, cfg) → Predictions:
    months = month starts from backtest.start to end
    for m in months:
        test = eligible daily rows with date in month m          # target = next eligible trade, info < date
        cal = rows in [m − embargo − calibration_days, m − embargo)
        train = rows with date < start(cal) − embargo             # expanding
        models = model.fit(train)
        scores = conformal.calibrate(predict(cal))
        tracker = Tracker.init(scores, alpha).carried(previous month's final tracker)   # amended M7, OQ-31
        for row in test sorted by (ts, trade_id):
            pred = predict(row); band_split = band(scores, tracker=None); band_trk = band(scores, tracker)
            record row, pred, band_split, band_trk, B0/B1/B2, cell, step
            tracker = tracker.update(row.cell, pred.lo, pred.hi, row.y, alpha)  # after recording
    cache: per test row the raw (lo, med, hi, y, A, Δt, rating, cell) so warm changes re-bucket without refit
```
Refit count is the budget driver; `backtest.refit_freq` is config.

### `stats.py` [core]
```
coverage(hits) = mean; clopper_pearson(k, n, 0.95) via beta.ppf
kupiec(miss, alpha): x = Σ miss, n; p̂ = x/n
    LR = −2[ (n−x) ln(1−α) + x ln α − (n−x) ln(1−p̂) − x ln p̂ ]  (0·ln0 = 0);  p = χ²₁ sf
christoffersen(miss sequence):  transition counts n00 n01 n10 n11; π01, π11, π
    LR_ind = −2[ln L(π) − ln L(π01, π11)] ~ χ²₁;   LR_cc = LR_uc + LR_ind ~ χ²₂
dm(e_model, e_base, lag): d = |e_model| − |e_base|; var = Newey–West(d, lag)/n; stat = mean(d)/sqrt(var); p two-sided normal
winkler(L, U, y, alpha) = (U − L) + (2/α)(L − y)·[y < L] + (2/α)(y − U)·[y > U]
reliability: for each α in eval.alphas: (1 − α, empirical coverage, CP CI)
worst_cell_gap = max over cells of (1 − α) − coverage
```
I11: on the backtest, every cell and union has coverage ≥ 1 − α within its Clopper–Pearson bound (computed from the recorded split-conformal bands).
I19: on i.i.d. Bernoulli(α) misses (seeded), Kupiec and Christoffersen reject ≈ 5% (within binomial tolerance).

### `crisis.py` [orch]
```
rows = backtest predictions around scenarios.ilfs.start_date (same run, both bands recorded)
rolling coverage over crisis.window_trades for split and tracker; widths
min coverage of each
observed recovery = trades after shock until tracker rolling coverage ≥ target − 2 pp, after it first fell below; None if never fell
predicted = Δq / (η (1 − α/2))   with Δq = tracker q jump needed (post-shock calibrated quantile − pre-shock q)
    ⚠ DECISION D-8: Δq measured as (95th-pct |score| over the first window after shock) − q at shock.
write artifacts/crisis.json (CrisisReplay schema)
```
Honesty rule: if split min ≥ tracker min, report it; never tune the generator.

---

## M8 · State, config, API, portfolio, quotes, live feed

### `state.py` [orch]
```
@dataclass(frozen) class Snapshot: cfg, hash, models, scores, tracker, matrix, pit (daily, index, ratings), cache, calib_summary, crisis, history
_current: Snapshot;  _lock = threading.Lock()       # module state allowed here (orchestration layer)
def get() → Snapshot: return _current               # lock-free read
def swap(builder: Callable[[Snapshot], Snapshot]) → Snapshot:
    with _lock: new = builder(_current); _current = new; CURRENT_HASH_CTX.set(new.hash); return new

def preview(changes) → ConfigPreview:
    new_cfg = with_changes(cur.cfg, changes); cls = max(reload_class(k) for k in changes)
    if cls == cold: raise ColdChange(command=f"make run YUBI__{...}={...}")   # 409
    after = recompute(cur, new_cfg, cls)          # hot: re-read quantiles + tiers; warm: re-bucket cached eval
    return before/after coverage, mean width, tier counts, elapsed_ms
def apply(changes) → swap(lambda s: recompute(s, new_cfg, cls) + history.append("apply", hash, changes)); log config_apply(old, new, keys)
def rollback() → swap(previous snapshot from history stack); log config_rollback; I18: hash equals previous exactly
```

### Live trade ingest (`state.ingest`)
```
def ingest(t: TradeIn) → TradeIngested:
    with _lock:
        if t.trade_id in cur.seen: return cached response with duplicate=True        # idempotent
        if t.trade_ts < cur.last_ts: raise OutOfOrder → 409
        z = zspread(t); eligible = rule(t, z) (same §store rule, trailing window from pit)
        cell = f.cell for (isin, trade date)
        if eligible:
            band_before = engine.value(isin, trade_date)   # band issued from data < trade date
            covered = band_before.L ≤ z ≤ band_before.U (None if insufficient)
            new = snapshot with: daily row added/re-aggregated for (isin, date), tracker.update(cell, ...)
        else: covered = None; new = same data + seen/last_ts updated (ineligible never moves a band)
        log trade_ingested / trade_rejected(reason)
        valuation = engine.value(isin, next_working(trade_date)) on new       # ⚠ DECISION D-9
        return {trade_id, duplicate:False, eligible, covered, cell, tracker_q_lo/hi, valuation}
```
I17: N concurrent ingests = the same trades ingested sequentially (sorted by ts), duplicates idempotent, out-of-order 409.

### `portfolio.py` [core]
```
def batch(holdings, d, alpha, value_fn) → BatchResponse:
    rows = []; total = 0; lo_sum = hi_sum = 0
    for h in holdings (any order):
        if isin unknown: row(status=unknown_isin, nulls); continue
        v = value_fn(isin, d, alpha)
        value = h.face/100 · v.point.clean
        if v.status == ok: band_inr = [h.face/100 · v.band.price[0], h.face/100 · v.band.price[1]]; lo_sum += …; hi_sum += …; total += value
        else excluded += 1    # listed, excluded from total and range
        rows.append(...)
    nav = {value_inr: total, range_inr: [lo_sum, hi_sum], n_valued, n_excluded}
    (Decimal throughout; round once)
⚠ DECISION D-10: is an insufficient bond's point value included in NAV total? Proposed: excluded from
   both total and range (consistent, simpler to explain), and listed. The spec only says "excluded from the range".

def quote_check(isin, d, alpha, clean_price | yield_pct, value_fn) → QuoteCheck:
    exactly one of price/yield else 422
    v = value_fn(isin, d, alpha); settle as in valuation
    if yield given: dirty = dirty_from_yield(due-date flows, y, m=pricing.compounding_per_year); clean = dirty − accrued
    z_quote = zspread(clean + accrued) on the same curve           # one conversion path → I21
    if v.status insufficient: verdict no_band, gap None, band_position None
    else:
        L, U = v.band.spread
        if z_quote < L: verdict rich,  gap = z_quote − L   (negative)
        elif z_quote > U: verdict cheap, gap = z_quote − U  (positive)
        else: inside, gap 0, band_position = (z_quote − L)/(U − L)
    priced_like = engine.priced_like(z_quote, bond, d, matrix, flags)
    return with v.tier, v.tier_reason
```
I14 (batch row = single valuation; order irrelevant), I21 (price and equivalent YTM give same verdict and gap < 1e-6 bp; inside ⇔ P(z_hi) ≤ quote ≤ P(z_lo); no_band ⇔ insufficient).

### `api/routes.py` [api] (thin: parse → state/engine → schema)
```
every handler: snap = state.get(); compute; return Model(meta=Meta(config_hash=snap.hash, as_of=...), ...)
errors: DataContractError → 422; UnknownIsin → 404; ColdChange/OutOfOrder → 409 {code, message, command?}; anything else → 500 logged once
GET  /market/overview   curve (today, d−20 working), heatmap I_g(d) by sector × rating bucket, traded today/universe, top movers by |s − s_prev|
GET  /bonds             filter q/rating/sector, page; latest tier from cached daily valuations
GET  /bonds/{isin}/valuation, /history, /calibration/summary (?alpha → hot recompute without apply), /crisis/replay
POST /valuations/batch, /quotes/check, /trades, /config/preview|apply|rollback; GET /config, /config/history
StaticFiles(src/web/dist, html=True) mounted at "/" only if the folder exists
```

---

## M9 · Adversary, stress, benchmarks

### `agents/adversary.py` [orch]
```
def run(base_url, cfg, seed) → Report:
    rng = default_rng(seed); pick target bonds from GET /bonds
    snapshot_before = { isin: GET valuation band }
    send in a shuffled-but-seeded order:
        off-market prints (price ±k σ beyond band) with valid lot → expect eligible False (outlier) once history exists
        sub-₹5 cr lots; inter-scheme transfers                  → eligible False
        duplicate trade_ids (resend)                              → duplicate True, identical body
        out-of-order ts (older than last)                         → 409
        a burst of eligible in-band/out-band trades in one bond   → tracker moves by η(err − α/2) each
    assert: bands of bonds hit only by ineligible prints unchanged; zero 5xx; latency recorded
    return Report (printed as JSON log + exit code)
```

### Benchmarks
```
test_bench_single: p50/p95/p99 of engine.value, ≥ 5 repeats, 95% CI (bootstrap over repeats)
test_bench_batch: bonds/s for 1k holdings
test_bench_alpha: α switch latency (< 1 s, I9)
test_load.py: httpx.AsyncClient, C concurrent valuation requests for S seconds while adversary ingests; report p50/p95/p99, errors (== 0), throughput
test_latency_guard: p99 < bench.p99_guard_ms
make stress: config/stress10x.yaml → pipeline must finish, invariants hold, record seconds; record the bottleneck stage from stage logs
OOS: different seed + different scenario, nothing retuned; coverage reported with CP CI
```

---

## W · Web app logic (Codex; components follow the approved mockups)

```
api/client.ts
    mode = import.meta.env.VITE_API_MODE ("fixtures" | "live")
    get<T>(path): fixtures → import contracts/fixtures/<name>.json by route table; live → fetch("/v1"+path)
    on !ok: throw ApiError({code, message, status}) from body
    every response: update store.meta (config_hash, as_of) → status bar

hooks (TanStack-free; small useQuery-like hook): {data, error, loading, refetch}; key includes config_hash so an apply refetches every visible panel

LiveConfigPanel
    open → GET /config, GET /config/history
    preset click → set pending changes (e.g. {"conformal.alpha": 0.05})
    edit field: cold → disabled, show the command text; hot/warm → editable with min/max
    Preview → POST /config/preview → show before/after (coverage, width, tier counts); 409 → show command
    Apply → POST /config/apply → new hash in store → all hooks refetch; toast "Applied in <elapsed_ms> ms"
    Rollback → POST /config/rollback → same
    Esc closes; focus trap; history list (newest first, "older" expander)

QuoteChecker
    input mode toggle price | yield; validate number; submit → POST /quotes/check
    render the marker on the price interval strip (inside: at 1 − band_position, since price falls as spread rises;
    rich = price above the band → right of the strip; cheap → left; see W2.5), verdict chip, |gap_bp| text, template sentence:
        rich:   "This quote is {|gap|} bp rich: you would overpay."
        cheap:  "This quote is {gap} bp cheap versus the 90% interval."
        inside: "This quote is inside the 90% interval."
        no_band:"Not enough comparable trades to judge this quote."
    priced_like differs from rating → extra line "This quote prices a {actual} bond like {implied}."

Tour
    steps[] = {route, targetSelector, caption, action?}; step index in URL ?tour=n
    show TourStep popover anchored to target rect; Next/Back/Exit; one step runs action "apply preset 95%"
    if target missing (loading) → wait for it (MutationObserver, timeout → skip with a note)

CrisisReplay animation
    data = GET /crisis/replay; frame index i advances by speed × dt / frameMs in requestAnimationFrame
    chart.setOption({series data: slice(0, i)}) without full re-render (ECharts appendData or replace with notMerge=false)
    captions fire when i crosses shock index, split-min index, recovery index
    controls: play/pause, speed {1,2,4}, scrubber (sets i), jump-to-shock
    prefers-reduced-motion → i = full length, static chart + scrubber only

Batch
    parse pasted/dropped CSV `isin,face` client-side; bad rows (missing/invalid ISIN format, face ≤ 0) highlighted, not sent
    POST /valuations/batch; table with tier chips + priced-like icon; NAV total + range; excluded list; export CSV of rows
```

---

## W2 · Web app pages and components (Codex)

**Source of truth for looks.** Positions, sizes and spacing come from the approved Figma handoff (`docs/design/*.png`, `tokens.md`, `FIGMA.md`). This section fixes *what* each page contains, which contract field feeds each element, its states and its interactions, and is the same whichever Figma direction (A/B/C) is chosen. If the handoff and this section disagree on content, the contract wins, then this section; on looks, the handoff wins.

### W2.0 Files, routes, global state
```
src/web/src/
  main.tsx  App.tsx  routes.tsx
  theme/tokens.ts (from tokens.md)   theme/echarts.ts (one ECharts theme)
  api/client.ts  api/types.gen.ts (generated, never edited)  api/fixtures.ts (route → fixture file)
  state/store.ts            # tiny store (React context + useReducer), no new library
  hooks/useApi.ts           # {data, error, loading, refetch}
  lib/format.ts             # all number formatting lives here
  components/               # the C1 kit (W2.3)
  shell/{Sidebar, TopBar, StatusBar, ConfigPanel, Tour}.tsx
  pages/{Home, Bond, Calibration, Crisis, Batch}.tsx

routes: "/" Home · "/bond/:isin" Bond Valuation · "/calibration" · "/crisis" · "/batch"
        query params kept across pages: ?asof=YYYY-MM-DD &tour=n
        unknown route → Home with a toast "Page not found"

store = { meta: {config_hash, as_of, api_mode, pipeline_seconds}, asof, alpha (from /config conformal.alpha),
          configOpen: bool, tourStep: int|null, lastIsin: string|null }
useApi(key, fetcher): key = [path, params, meta.config_hash]  → a config apply changes the hash → every mounted panel refetches
    keep previous data visible while refetching (no flash to skeleton); skeleton only on first load
```

### W2.1 Formatting (`lib/format.ts`; the only place numbers become text)
```
price(dec: string)       → as given, 2 dp in tables, 2 dp in hero (e.g. "98.12"); never float-round a Decimal string for display: round the string
range(lo, hi)            → "97.41 – 98.86"
yieldPct(x)              → x.toFixed(2) + "%"
bp(x, signed=false)      → Math.round(x) + " bp" (signed → "+12 bp" / "−38 bp", true minus sign U+2212)
inr(dec, unit="cr")      → "₹ 12.4 cr" (crore = 1e7) for NAV; full rupees in tooltips with Indian grouping (en-IN)
pct(x)                   → (100x).toFixed(1) + "%"
days(n|null)             → null → "never traded" ; 0 → "today" ; n → `${n} days`
date(iso)                → "28 Jun 2019"
all numbers render inside <Num> (JetBrains Mono, tabular-nums)
```

### W2.2 Shell
```
<AppShell>
  <Sidebar expanded=216px | rail=64px, persisted in localStorage>
      DrishtiMark · NavItem×5 (icon + label; active = coral-text #C2391F + left bar) · collapse toggle
  <TopBar>
      BondSearch: "/" or Ctrl+K focuses; debounced 200 ms GET /bonds?q=&limit=8
                  list shows isin · issuer · rating · TierBadge(sm); Enter/click → /bond/:isin; Esc closes
                  empty → "No bonds match '<q>'"; error → inline message, never a modal
      AsOfPicker: date input bounded by /model/info data range; change → store.asof → refetch
      Button(secondary) "⚙ Live config" → store.configOpen = true
      Button(primary) "Start guided demo" → tourStep = 0
  <Stripe/>  3 px gradient #FE5104 → #2B7EF7
  <main max-w-[1440px]> <Outlet/> </main>
  <StatusBar> api_mode chip (live | fixtures) · config_hash (mono, copy on click) · as_of · pipeline_seconds "s" </StatusBar>
  <ConfigPanel/>  (W logic above; slide-in 480 px, overlay keeps the page visible)
  <Tour/>
</AppShell>
Primary button = coral fill + ink label (white on coral fails AA); links/active nav use #C2391F.
```

### W2.3 Component kit (C1; local typed props, no API calls inside)
```
TierBadge {tier: "auto"|"review"|"challenge", size?: "sm"|"md"}   icon (check | eye | flag) + word + colour; never coral
PricedLikeBadge {pl: PricedLike|null}   pl null → muted "n/a" with tooltip "Too few comparable trades to judge";
                                        pl.flag false → render nothing; true → amber "Priced like {implied_grade}" + info tooltip
                                        "Its spread matches {implied_grade}-rated bonds of the same tenor, {gap_grades} grade(s) worse than its {actual_grade} rating."
PriceHero {point, band|null, tier, tier_reason, pricedLike, bond, status}
    price (32–40 px, counts up on change), "90% interval" label = `${band.level*100}% interval`, range, yield, TierBadge + reason
    status insufficient → hero shows point price muted + "No interval: not enough comparable trades" (never an empty band)
IntervalStrip {lo, hi, point, marker?: {position|side: "left"|"right", label}}   used by hero and quote checker
FanChart {fan: {horizon_days, band|null}[], point}   x = horizon, y = clean price; null band → gap + note
WaterfallBar {explanation}   bars: last_spread_bp → +index_move_bp → +residual_bp → final (= anchor + residual)
    has_anchor false → first bar is "cohort median" and labelled so; then ContributionList(top 3 contributions, signed bp)
EvidenceList {evidence, cell}   4 rows: "Own trades" · "Days since trade" · "Issuer trades" · "Calibration sample (cell n)"
    plus cell id; merged_into → "merged into {merged_into}"; no score, no bar, no word "confidence"
TradeHistoryChart {history}   scatter of trades (eligible = filled, ineligible = hollow) over band area (lower/upper bp) and median line
Heatmap {cells, onCell}   rows sector, cols rating bucket, colour = spread_bp (sequential tint), label = change_bp signed
CurveMini {curve, curve_prev}   two lines, legend "today" / "20 days ago", rmse in caption
ReliabilityChart {reliability}   x nominal, y empirical, diagonal, CP error bars
CoverageTable {rows: CoverageStat[], target}   sortable n, coverage, CI, width; status = within_target → "OK ✓" green | "Below" red ✗
TestCard {result: TestResult, meaning}   pass = !reject_at_5pct (for DM: model better when statistic < 0 → see W2.5)
CoverageRace {series, target, shockDate, frame}   W logic above
KpiTile {label, value, sub?}   ProofTile {label, value, caption, to: route}
DataTable {columns, rows, rowHeight=48}   Skeleton {lines|block}   ErrorPanel {code, message, onRetry}
EmptyState {title, body, action?}   Toast   TourStep {target rect, caption, step, total, onNext/Back/Exit}
```
Every kit component has a vitest render test with fixture-shaped props, including the null/insufficient variants.

### W2.4 Pages

**Home** (`/`)
```
data: summary = GET /calibration/summary ; crisis = GET /crisis/replay ; market = GET /market/overview?date=asof ;
      health = GET /health ; info = GET /model/info
left column:
    Hero h1 "A fair price for every bond, and a range you can check." + one-line problem
    ProofTiles (order fixed):
      1 coverage: pct(summary.overall.coverage) vs target pct(1 − summary.alpha); caption "CI {ci_low}–{ci_high}" → /calibration
      2 beats AMFI: from summary.tests dm_vs_B2 (+ B0, B1 counts "beats 3 of 3 baselines" = count of dm tests with reject and statistic < 0) → /calibration
      3 crisis recovery: crisis.summary.recovery_trades_observed trades ("predicted {recovery_trades_predicted}") ; null → "did not drop below target" → /crisis
    HowItWorks: 4 static steps (last trade → market move → model → proven range)
    Button "Start the 3-minute tour" → tourStep = 0
right column "Market today":
    Heatmap(market.spread_heatmap) onCell(sector, bucket) → BondListDrawer: GET /bonds?sector=&rating=… → row click → /bond/:isin
    CurveMini(market.curve, market.curve_prev)
    KpiTile "Traded today" `${traded_today} / ${universe_size}`
states: each tile/card loads independently (skeleton per card); one failing card shows ErrorPanel in place, others still render
```

**Bond Valuation** (`/bond/:isin`; no isin → last viewed or the first top mover; none → EmptyState with search)
```
data: v = GET /bonds/:isin/valuation?date=asof&alpha=store.alpha ; h = GET /bonds/:isin/history
404 → EmptyState "No bond {isin}" + search
header: isin (mono, copy) · issuer · sector · rating + PricedLikeBadge(v.priced_like) · days(v.evidence.days_since_trade)
PriceHero(v)
FanChart(v.fan)                         hidden horizons with null band show the "no interval" note
WaterfallBar(v.explanation) + ContributionList
EvidenceList(v.evidence, v.cell)
TradeHistoryChart(h)
QuoteChecker (W logic) — preset its date/alpha from the page
insufficient: hero muted point, fan notes, waterfall still shown (anchor exists), tier challenge with reason, quote checker returns no_band
tour anchors: data-tour="price-hero" "fan" "waterfall" "evidence" "quote"
```

**Calibration Lab** (`/calibration`)
```
data: s = GET /calibration/summary?alpha=store.alpha
ReliabilityChart(s.reliability)
CoverageTable(s.cells) with a toggle cells | unions (s.unions) ; default sort: coverage gap ascending (worst first)
TestCards from s.tests, each with a fixed plain meaning:
    kupiec             "Misses happen at the promised rate."
    christoffersen_ind "Misses don't cluster in time."
    christoffersen_cc  "Both of the above together."
    dm_vs_B0/B1/B2     "Our median is more accurate than {last trade | rating-matrix roll | AMFI rulebook}."
ScoresTable(s.scores): method, MAE, RMSE, interval score (model only)
AlphaPreview slider over [0.20, 0.10, 0.05] (eval.alphas from /config): on change → POST /config/preview {"conformal.alpha": a}
    → show before/after coverage, width, tier counts; button "Apply in Live config" opens ConfigPanel prefilled (never applies here)
```

**Crisis Replay** (`/crisis`) — W logic (animation) plus:
```
data: c = GET /crisis/replay
CoverageRace(c) full width; target line at c.target; shock marker at c.shock_date
WidthChart below (split_width_bp vs tracker_width_bp), x-axis shared with the race (one ECharts instance, two grids)
RecoveryCounter: observed (counts up as the frame passes the recovery point) vs predicted
Captions (fire once per play-through, re-fire after scrub back):
    at shock            "IL&FS-style shock hits NBFC spreads."
    at split minimum    "The static method's coverage falls to {pct(split_min_coverage)}."
    at tracker recovery "Ours is back near target after {recovery_trades_observed} trades."
honesty: if tracker_min ≤ split_min, the caption states it plainly; no special styling hides it
```

**Batch Valuation** (`/batch`)
```
input: DropZone (.csv) + textarea; header optional; columns isin,face_inr
parse (client): trim; skip blank lines; row errors: ISIN not 12 chars [A-Z0-9] | face not a positive number | > 5000 rows
    bad rows listed with line number + reason; "Value N holdings" disabled while N = 0
"Load sample portfolio" → contracts batch_request fixture contents (fixtures mode) or the same 12 ISINs from /bonds (live)
POST /valuations/batch {date: asof, alpha, holdings}
results: DataTable rows: isin · issuer (from /bonds cache) · face · value · value range · TierBadge · ⚠ if priced_like_flag
    status insufficient_evidence → value "—", "Excluded: not enough data"; unknown_isin → "Unknown ISIN"
NAV card: total inr(nav.value_inr) · range inr(range_inr[0]) – inr(range_inr[1]) with the label "range if every bond sat at its band edge"
          · "{n_valued} valued, {n_excluded} excluded"
Export CSV: rows as shown + nav line, file name drishti-batch-{as_of}.csv (client-side Blob, no new library)
```

### W2.5 Rules that are easy to get wrong
```
DM test pass/fail: the model wins only when reject_at_5pct is true AND statistic < 0 (loss differential |e_model| − |e_base|).
    reject with statistic > 0 = baseline wins → card shows "Baseline more accurate" honestly.
Prices vs spreads: higher spread = lower price. Interval strip in price terms puts band.clean_price[0] on the left.
    Quote checker "rich" = quoted spread below the band = price ABOVE the band → marker to the right of the price strip.
Tier colours never coral; coral never a status.
Decimal strings: parse to Number only for chart geometry; display the string via format.price.
Every page reads alpha from the store, so the Live config 95% preset changes labels to "95% interval" everywhere.
```

### W2.6 Guided tour steps (data-tour anchors; URL ?tour=n)
```
0 Home hero            "Drishti prices bonds that rarely trade, with a range you can check."
1 Home proof tiles     "Three claims, each linked to its proof."
2 Home heatmap         "Today's market by sector and rating. Click a cell to drill in."      → navigates to the stale BBB NBFC bond
3 Bond price hero      "Fair price, 90% interval and an action tier with its reason."
4 Bond priced-like     "Rated BBB, but the market prices it like BB: an early warning."
5 Bond waterfall       "Why this price: last trade, market move, model adjustment."
6 Bond quote checker   "Paste a platform's quote: this one is 38 bp rich."                    action: submit the fixture quote
7 Calibration chart    "Promised vs delivered coverage, with error bars."
8 Crisis race          "In a crisis, the static method breaks; ours recovers in N trades."   action: play from shock
9 Live config          "Change a setting live: switch to 95% coverage."                       action: open panel, apply 95% preset
end → toast "Tour finished" and rollback offer ("Undo the 95% change")
```

### W2.7 Tests (vitest + Testing Library; fixtures mode)
```
each page: renders from fixtures; skeleton on first load; ErrorPanel on a 500 fixture; empty/insufficient variants
Bond: insufficient fixture → no band drawn, "No interval" text present, tier challenge
QuoteChecker: rich fixture → marker right of strip, text contains "38 bp rich"; no_band fixture → no marker
Batch: bad rows flagged with line numbers; unknown_isin row shown; NAV range label present
Config: cold field disabled + command shown; apply → config_hash changes → a mounted page refetches (mock counter)
format.ts: unit tests for every formatter incl. negative bp minus sign and null days
a11y: axe on each page (no violations), keyboard: tab order reaches search, config, tour; Esc closes panel/tour
```

---

## Z · Decisions for the owner

**Status: all 11 APPROVED by the owner on 2026-12-03.** Build them exactly as proposed below; the ⚠ markers above stay only as pointers to where each decision applies.

| ID | Module | Proposed default | Why it needs you |
|---|---|---|---|
| D-1 | schedule | Short stub coupon pro-rata by Act/Act-SEBI fraction | Spec silent; affects golden tests (OQ-1) |
| D-2 | generator | Daily rating matrix = I + (P_year − I)/252, clipped and renormalised | True matrix root can go negative |
| D-3 | store | New key `eligibility.outlier_window_days = 60`; < 3 points → not an outlier | Spec says "trailing window" with no length |
| D-4 | features | Empty cell index → rating-bucket index → all-bond index | Anchor undefined otherwise |
| D-5 | conformal | On α change with the tracker on, re-init trackers and replay cached errors | Keeps tracker meaningful after a live α change |
| D-6 | conformal | Enforce nesting across α levels by per-tail max | Tracker alone can break I9 |
| D-7 | engine | Waterfall step numbering same_isin=1 … matrix=4 | `auto_max_step` = 2 needs an order |
| D-8 | crisis | Δq for predicted recovery = post-shock calibrated quantile − pre-shock q | Spec gives the formula, not Δq's measurement |
| D-9 | live feed | Ingest response values the bond as of the next working day | Strict "< d" means a trade only affects later days |
| D-10 | portfolio | Insufficient bonds excluded from NAV total as well as range | Spec says only "excluded from the range" |
| D-11 | features | Evidence lookback = `waterfall.same_isin_days` (no new key) | Spec says "in the lookback" with no length |

Approving these adds the new key in D-3 to `config/default.yaml` (warm class) and records each decision in an ADR or in the relevant §3 line of CLAUDE.md.
