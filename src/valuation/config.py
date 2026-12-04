"""Typed, frozen configuration loaded from YAML, env overrides and an optional extra file.

Every tunable lives here and in config/default.yaml. Each leaf field declares its reload
class ("hot", "warm" or "cold") so the live-config API knows what a change costs.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_CONFIG = Path("config/default.yaml")
ENV_PREFIX = "YUBI__"

RATING_SCALE = (
    "AAA",
    "AA+",
    "AA",
    "AA-",
    "A+",
    "A",
    "A-",
    "BBB+",
    "BBB",
    "BBB-",
    "BB",
    "B",
    "C",
    "D",
)
DEFAULT_RATING = RATING_SCALE[-1]
LIVE_RATINGS = RATING_SCALE[:-1]
SECTORS = ("PSU", "NBFC", "HFC", "CORP")
SHARE_SUM_TOL = 1e-9


class ConfigError(ValueError):
    pass


def _hot() -> dict[str, Any]:
    return {"reload": "hot"}


def _warm() -> dict[str, Any]:
    return {"reload": "warm"}


def _cold() -> dict[str, Any]:
    return {"reload": "cold"}


class Section(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RuntimeCfg(Section):
    serve: bool = Field(json_schema_extra=_cold())
    host: str = Field(json_schema_extra=_cold())
    port: int = Field(ge=1, le=65535, json_schema_extra=_cold())
    web_dir: Path = Field(json_schema_extra=_cold())


class DataCfg(Section):
    source: Literal["dir", "synthetic"] = Field(json_schema_extra=_cold())
    dir: Path = Field(json_schema_extra=_cold())
    max_coupon_rate: float = Field(gt=0, lt=1, json_schema_extra=_cold())
    max_price: float = Field(gt=0, json_schema_extra=_cold())
    max_notional_cr: float = Field(gt=0, json_schema_extra=_cold())

    @field_serializer("dir")
    def _posix_dir(self, value: Path) -> str:
        return value.as_posix()


class LoggingCfg(Section):
    format: Literal["json", "text"] = Field(json_schema_extra=_cold())
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(json_schema_extra=_cold())


class PricingCfg(Section):
    compounding_per_year: int = Field(ge=1, le=12, json_schema_extra=_cold())
    settlement_lag_days: int = Field(ge=0, le=5, json_schema_extra=_cold())
    decimal_prec: int = Field(ge=15, le=60, json_schema_extra=_cold())
    round_dp: int = Field(ge=0, le=10, json_schema_extra=_cold())
    pre_aug2025_use_payment_date: bool = Field(json_schema_extra=_cold())
    due_date_rule_from: date = Field(json_schema_extra=_cold())


class SolverCfg(Section):
    lo: float = Field(json_schema_extra=_cold())
    hi: float = Field(json_schema_extra=_cold())
    price_tol: float = Field(gt=0, json_schema_extra=_cold())
    max_iter: int = Field(ge=1, le=500, json_schema_extra=_cold())

    @model_validator(mode="after")
    def _bracket_is_ordered(self) -> SolverCfg:
        if not self.lo < self.hi:
            raise ValueError("solver.lo must be below solver.hi")
        return self


def _check_shares(name: str, shares: Mapping[str, float], keys: tuple[str, ...]) -> None:
    if set(shares) != set(keys):
        raise ValueError(f"{name} must have exactly the keys {list(keys)}")
    if any(value < 0 for value in shares.values()) or not math.isclose(
        sum(shares.values()), 1.0, abs_tol=SHARE_SUM_TOL
    ):
        raise ValueError(f"{name} must be non-negative and sum to 1")


class MarketCfg(Section):
    n_issuers: int = Field(ge=1, le=40000, json_schema_extra=_cold())
    bonds_per_issuer_mean: float = Field(gt=0, json_schema_extra=_cold())
    start: date = Field(json_schema_extra=_cold())
    end: date = Field(json_schema_extra=_cold())
    holidays_file: Path = Field(json_schema_extra=_cold())
    sector_shares: dict[str, float] = Field(json_schema_extra=_cold())
    rating_shares: dict[str, float] = Field(json_schema_extra=_cold())
    tenor_min_years: int = Field(ge=1, json_schema_extra=_cold())
    tenor_max_years: int = Field(ge=1, json_schema_extra=_cold())
    semiannual_share: float = Field(ge=0, le=1, json_schema_extra=_cold())
    coupon_noise_bp: float = Field(ge=0, json_schema_extra=_cold())
    coupon_step: float = Field(gt=0, json_schema_extra=_cold())
    issue_lookback_days: int = Field(ge=0, json_schema_extra=_cold())
    min_residual_days: int = Field(ge=1, json_schema_extra=_cold())
    min_life_days: int = Field(ge=1, json_schema_extra=_cold())
    gsec_maturities: list[date] = Field(min_length=3, json_schema_extra=_cold())
    gsec_coupon_rate: float = Field(gt=0, lt=1, json_schema_extra=_cold())
    session_open_minute: int = Field(ge=0, le=1439, json_schema_extra=_cold())
    session_close_minute: int = Field(ge=1, le=1440, json_schema_extra=_cold())

    @field_serializer("holidays_file")
    def _posix_holidays(self, value: Path) -> str:
        return value.as_posix()

    @model_validator(mode="after")
    def _consistent(self) -> MarketCfg:
        if not self.start < self.end:
            raise ValueError("market.start must be before market.end")
        if self.tenor_min_years > self.tenor_max_years:
            raise ValueError("market.tenor_min_years must not exceed tenor_max_years")
        if not self.session_open_minute < self.session_close_minute:
            raise ValueError("market session must open before it closes")
        _check_shares("market.sector_shares", self.sector_shares, SECTORS)
        _check_shares("market.rating_shares", self.rating_shares, LIVE_RATINGS)
        return self


class RatesCfg(Section):
    tau_years: float = Field(gt=0, json_schema_extra=_cold())
    beta_mean: list[float] = Field(min_length=3, max_length=3, json_schema_extra=_cold())
    ar_phi: list[float] = Field(min_length=3, max_length=3, json_schema_extra=_cold())
    sigma_bp: list[float] = Field(min_length=3, max_length=3, json_schema_extra=_cold())
    hump_bp: float = Field(json_schema_extra=_cold())
    hump_tau_years: float = Field(gt=0, json_schema_extra=_cold())
    gsec_noise_bp: float = Field(ge=0, json_schema_extra=_cold())

    @model_validator(mode="after")
    def _stationary(self) -> RatesCfg:
        if any(abs(phi) >= 1 for phi in self.ar_phi):
            raise ValueError("rates.ar_phi needs |phi| < 1")
        if any(sigma < 0 for sigma in self.sigma_bp):
            raise ValueError("rates.sigma_bp must be non-negative")
        return self


class SpreadsCfg(Section):
    base_bp: dict[str, float] = Field(json_schema_extra=_cold())
    ou_kappa: float = Field(gt=0, lt=1, json_schema_extra=_cold())
    ou_sigma_bp: float = Field(ge=0, json_schema_extra=_cold())
    issuer_re_bp: float = Field(ge=0, json_schema_extra=_cold())
    bond_sd_bp: float = Field(ge=0, json_schema_extra=_cold())
    tenor_slope_bp: float = Field(json_schema_extra=_cold())
    tenor_ref_years: float = Field(ge=0, json_schema_extra=_cold())
    sector_rho: float = Field(ge=0, lt=1, json_schema_extra=_cold())
    floor_bp: float = Field(gt=0, json_schema_extra=_cold())

    @model_validator(mode="after")
    def _levels_cover_every_live_rating(self) -> SpreadsCfg:
        if set(self.base_bp) != set(LIVE_RATINGS):
            raise ValueError(f"spreads.base_bp must have exactly the keys {list(LIVE_RATINGS)}")
        if any(level <= 0 for level in self.base_bp.values()):
            raise ValueError("spreads.base_bp must be positive")
        return self


class RegimeCfg(Section):
    p_enter: float = Field(ge=0, le=1, json_schema_extra=_cold())
    p_exit: float = Field(gt=0, le=1, json_schema_extra=_cold())
    spread_mult: float = Field(ge=1, json_schema_extra=_cold())
    arrival_mult: float = Field(ge=1, json_schema_extra=_cold())


class IlfsCfg(Section):
    start_date: date = Field(json_schema_extra=_cold())
    ramp_days: int = Field(ge=1, json_schema_extra=_cold())
    persist_days: int = Field(ge=1, json_schema_extra=_cold())
    decay_days: int = Field(ge=1, json_schema_extra=_cold())
    nbfc_mult: float = Field(ge=1, json_schema_extra=_cold())
    psu_mult: float = Field(ge=1, json_schema_extra=_cold())
    corp_mult: float = Field(ge=1, json_schema_extra=_cold())
    gsec_shift_bp: float = Field(json_schema_extra=_cold())

    @model_validator(mode="after")
    def _ramp_fits_in_plateau(self) -> IlfsCfg:
        if self.ramp_days > self.persist_days:
            raise ValueError("scenarios.ilfs.ramp_days must not exceed persist_days")
        return self


class ScenariosCfg(Section):
    ilfs: IlfsCfg


class RatingsCfg(Section):
    transition_matrix: list[list[float]] = Field(json_schema_extra=_cold())
    working_days_per_year: int = Field(ge=1, json_schema_extra=_cold())
    publication_lag_days: int = Field(ge=0, json_schema_extra=_cold())
    publication_minute: int = Field(ge=0, le=1439, json_schema_extra=_cold())

    @model_validator(mode="after")
    def _is_a_stochastic_matrix_with_absorbing_default(self) -> RatingsCfg:
        size = len(RATING_SCALE)
        rows = self.transition_matrix
        if len(rows) != size or any(len(row) != size for row in rows):
            raise ValueError(f"ratings.transition_matrix must be {size} x {size}")
        for row in rows:
            if any(p < 0 for p in row) or not math.isclose(sum(row), 1.0, abs_tol=SHARE_SUM_TOL):
                raise ValueError("every transition_matrix row must be >= 0 and sum to 1")
        if rows[-1][-1] != 1.0:
            raise ValueError("default (D) must be absorbing")
        return self


class ArrivalsCfg(Section):
    alpha: float = Field(ge=0, lt=1, json_schema_extra=_cold())
    beta: float = Field(ge=0, lt=1, json_schema_extra=_cold())
    traded_fraction: float = Field(gt=0, lt=1, json_schema_extra=_cold())
    mu_sigma: float = Field(ge=0, json_schema_extra=_cold())
    notch_decay: float = Field(ge=0, json_schema_extra=_cold())
    scale_low: float = Field(gt=0, json_schema_extra=_cold())
    scale_high: float = Field(gt=0, json_schema_extra=_cold())
    bisect_iters: int = Field(ge=1, le=200, json_schema_extra=_cold())

    @model_validator(mode="after")
    def _stationary(self) -> ArrivalsCfg:
        if self.alpha + self.beta >= 1:
            raise ValueError("arrivals.alpha + arrivals.beta must be below 1")
        if self.scale_low >= self.scale_high:
            raise ValueError("arrivals.scale_low must be below scale_high")
        return self


class NoiseCfg(Section):
    sigma_bp_at_5cr: float = Field(ge=0, json_schema_extra=_cold())
    size_exponent: float = Field(ge=0, json_schema_extra=_cold())
    reference_lot_cr: float = Field(gt=0, json_schema_extra=_cold())
    size_sigma: float = Field(ge=0, json_schema_extra=_cold())
    small_lot_share: float = Field(ge=0, le=1, json_schema_extra=_cold())
    small_lot_min_fraction: float = Field(gt=0, lt=1, json_schema_extra=_cold())
    inter_scheme_share: float = Field(ge=0, le=1, json_schema_extra=_cold())
    outlier_share: float = Field(ge=0, le=1, json_schema_extra=_cold())
    outlier_mult: float = Field(ge=1, json_schema_extra=_cold())


class CurveCfg(Section):
    tau_min: float = Field(gt=0, json_schema_extra=_cold())
    tau_max: float = Field(gt=0, json_schema_extra=_cold())
    tau_points: int = Field(ge=2, json_schema_extra=_cold())
    gn_iters: int = Field(ge=1, le=50, json_schema_extra=_cold())
    ridge: float = Field(ge=0, json_schema_extra=_cold())
    cond_penalty: float = Field(ge=0, json_schema_extra=_cold())
    weighting: Literal["inverse_duration"] = Field(json_schema_extra=_cold())
    min_quotes: int = Field(ge=3, json_schema_extra=_cold())
    gsec_lookback_days: int = Field(ge=366, json_schema_extra=_cold())

    @model_validator(mode="after")
    def _grid_is_ordered(self) -> CurveCfg:
        if not self.tau_min < self.tau_max:
            raise ValueError("curve.tau_min must be below curve.tau_max")
        return self


class EligibilityCfg(Section):
    min_lot_cr: float = Field(gt=0, json_schema_extra=_cold())
    outlier_sd: float = Field(gt=0, json_schema_extra=_cold())
    outlier_window_days: int = Field(ge=1, json_schema_extra=_cold())
    outlier_min_points: int = Field(ge=2, json_schema_extra=_cold())


class IndexCfg(Section):
    window_days: int = Field(ge=1, json_schema_extra=_cold())


class IssuerCfg(Section):
    shrink_k: float = Field(gt=0, json_schema_extra=_cold())


class EventsCfg(Section):
    window_days: int = Field(ge=1, json_schema_extra=_cold())


class FeaturesCfg(Section):
    notional_edges_cr: tuple[float, ...] = Field(json_schema_extra=_cold())

    @model_validator(mode="after")
    def _edges_increase(self) -> FeaturesCfg:
        if any(
            b <= a for a, b in zip(self.notional_edges_cr, self.notional_edges_cr[1:], strict=False)
        ):
            raise ValueError("features.notional_edges_cr must increase")
        return self


class TrackerCfg(Section):
    enabled: bool = Field(json_schema_extra=_hot())
    eta_factor: float = Field(gt=0, json_schema_extra=_hot())
    carry_over: bool = Field(json_schema_extra=_cold())


class ConformalCfg(Section):
    alpha: float = Field(gt=0, lt=0.5, json_schema_extra=_hot())
    min_cell: int = Field(ge=1, json_schema_extra=_hot())
    staleness_edges_days: tuple[int, ...] = Field(min_length=1, json_schema_extra=_warm())
    calibration_days: int = Field(ge=1, json_schema_extra=_cold())
    tracker: TrackerCfg
    rating_buckets: dict[str, tuple[str, ...]] = Field(json_schema_extra=_cold())

    @model_validator(mode="after")
    def _staleness_edges_start_at_zero_and_increase(self) -> ConformalCfg:
        edges = self.staleness_edges_days
        if edges[0] != 0 or any(b <= a for a, b in zip(edges, edges[1:], strict=False)):
            raise ValueError("conformal.staleness_edges_days must start at 0 and increase")
        return self

    @model_validator(mode="after")
    def _buckets_partition_the_scale(self) -> ConformalCfg:
        listed = [name for names in self.rating_buckets.values() for name in names]
        if sorted(listed) != sorted(RATING_SCALE):
            raise ValueError("conformal.rating_buckets must list every rating exactly once")
        return self


class EvalCfg(Section):
    alphas: tuple[float, ...] = Field(min_length=1, json_schema_extra=_warm())
    dm_lag: int = Field(ge=0, json_schema_extra=_warm())
    significance: float = Field(gt=0, lt=0.5, json_schema_extra=_warm())
    min_cell_trades: int = Field(ge=1, json_schema_extra=_warm())

    @model_validator(mode="after")
    def _levels_are_ordered(self) -> EvalCfg:
        levels = self.alphas
        if any(not 0 < a < 0.5 for a in levels) or any(
            b >= a for a, b in zip(levels, levels[1:], strict=False)
        ):
            raise ValueError("eval.alphas must decrease and lie in (0, 0.5)")
        return self


class TiersCfg(Section):
    challenge_bp: float = Field(gt=0, json_schema_extra=_hot())
    auto_bp: float = Field(gt=0, json_schema_extra=_hot())
    auto_max_step: int = Field(ge=1, le=4, json_schema_extra=_hot())

    @model_validator(mode="after")
    def _auto_is_tighter_than_challenge(self) -> TiersCfg:
        if not self.auto_bp < self.challenge_bp:
            raise ValueError("tiers.auto_bp must be below tiers.challenge_bp")
        return self


class FlagsCfg(Section):
    min_matrix_trades: int = Field(ge=1, json_schema_extra=_hot())
    priced_like_min_grades: int = Field(ge=1, json_schema_extra=_hot())


class FanCfg(Section):
    horizons_days: tuple[int, ...] = Field(min_length=1, json_schema_extra=_warm())

    @model_validator(mode="after")
    def _horizons_start_at_zero_and_increase(self) -> FanCfg:
        days = self.horizons_days
        if days[0] != 0 or any(b <= a for a, b in zip(days, days[1:], strict=False)):
            raise ValueError("fan.horizons_days must start at 0 and increase")
        return self


class WaterfallCfg(Section):
    same_isin_days: int = Field(ge=1, json_schema_extra=_cold())
    grades: tuple[str, ...] = Field(json_schema_extra=_cold())
    maturity_buckets: tuple[float, ...] = Field(json_schema_extra=_cold())
    outlier_day_edges: tuple[int, ...] = Field(json_schema_extra=_cold())
    liquidity_window_days: int = Field(ge=1, json_schema_extra=_cold())
    liquid_share: float = Field(gt=0, le=1, json_schema_extra=_cold())
    semi_share: float = Field(gt=0, le=1, json_schema_extra=_cold())
    outlier_bp: dict[Literal["liquid", "semi", "illiquid"], tuple[float, ...]] = Field(
        json_schema_extra=_cold()
    )

    @model_validator(mode="after")
    def _shapes_agree(self) -> WaterfallCfg:
        if not self.semi_share < self.liquid_share:
            raise ValueError("waterfall.semi_share must be below waterfall.liquid_share")
        for name, edges in (
            ("maturity_buckets", self.maturity_buckets),
            ("outlier_day_edges", self.outlier_day_edges),
        ):
            if any(b <= a for a, b in zip(edges, edges[1:], strict=False)):
                raise ValueError(f"waterfall.{name} must increase")
        width = len(self.outlier_day_edges) + 1
        if set(self.outlier_bp) != {"liquid", "semi", "illiquid"} or any(
            len(row) != width or any(v <= 0 for v in row) for row in self.outlier_bp.values()
        ):
            raise ValueError(
                "waterfall.outlier_bp needs liquid, semi and illiquid rows of positive values, "
                "one per residual-maturity bucket"
            )
        return self


class LgbmCfg(Section):
    num_leaves: int = Field(ge=2, json_schema_extra=_cold())
    learning_rate: float = Field(gt=0, le=1, json_schema_extra=_cold())
    num_boost_round: int = Field(ge=1, json_schema_extra=_cold())
    min_data_in_leaf: int = Field(ge=1, json_schema_extra=_cold())
    lambda_l2: float = Field(ge=0, json_schema_extra=_cold())
    max_bin: int = Field(ge=2, json_schema_extra=_cold())


class ModelCfg(Section):
    quantiles: tuple[float, float, float] = Field(json_schema_extra=_cold())
    num_threads: int = Field(ge=1, json_schema_extra=_cold())
    learn_move_weight: bool = Field(json_schema_extra=_cold())
    top_contributions: int = Field(ge=1, json_schema_extra=_cold())
    lgbm: LgbmCfg

    @model_validator(mode="after")
    def _quantiles_are_ordered(self) -> ModelCfg:
        low, mid, high = self.quantiles
        if not 0 < low < mid < high < 1:
            raise ValueError("model.quantiles must be three increasing values in (0, 1)")
        return self


class BacktestCfg(Section):
    start: date = Field(json_schema_extra=_cold())
    refit_freq: str = Field(pattern=r"^[1-9]?[0-9]?(MS|QS)$", json_schema_extra=_cold())
    embargo_days: int = Field(ge=0, json_schema_extra=_cold())


class CrisisCfg(Section):
    window_trades: int = Field(ge=2, json_schema_extra=_warm())
    recovery_tol: float = Field(ge=0, lt=1, json_schema_extra=_warm())
    tail_percentile: float = Field(gt=50, lt=100, json_schema_extra=_warm())


class LiveCfg(Section):
    extra_days: int = Field(ge=1, json_schema_extra=_cold())
    lookahead_calendar_days: int = Field(ge=1, json_schema_extra=_cold())


class AdversaryCfg(Section):
    candidates: int = Field(ge=1, json_schema_extra=_cold())
    off_market_fraction: float = Field(gt=0, lt=1, json_schema_extra=_cold())
    burst_size: int = Field(ge=2, json_schema_extra=_cold())
    burst_shifts: tuple[float, ...] = Field(min_length=1, json_schema_extra=_cold())
    notional_cr: float = Field(gt=0, json_schema_extra=_cold())
    small_lot_fraction: float = Field(gt=0, lt=1, json_schema_extra=_cold())
    stale_days: int = Field(ge=1, json_schema_extra=_cold())
    start_back_minutes: int = Field(ge=1, json_schema_extra=_cold())
    timeout_seconds: int = Field(ge=1, json_schema_extra=_cold())


class BenchCfg(Section):
    p99_guard_ms: float = Field(gt=0, json_schema_extra=_cold())
    repeats: int = Field(ge=5, json_schema_extra=_cold())
    requests_per_repeat: int = Field(ge=20, json_schema_extra=_cold())
    batch_bonds: int = Field(ge=1, json_schema_extra=_cold())
    load_clients: int = Field(ge=1, json_schema_extra=_cold())
    load_requests_per_client: int = Field(ge=1, json_schema_extra=_cold())
    confidence: float = Field(gt=0.5, lt=1, json_schema_extra=_cold())


class ApiCfg(Section):
    default_page: int = Field(ge=1, json_schema_extra=_cold())
    max_page: int = Field(ge=1, json_schema_extra=_cold())
    top_movers: int = Field(ge=1, json_schema_extra=_cold())
    curve_tenors_years: tuple[float, ...] = Field(min_length=2, json_schema_extra=_cold())
    overview_lookback_days: int = Field(ge=1, json_schema_extra=_cold())
    alpha_cache_size: int = Field(ge=1, json_schema_extra=_cold())


class StylizedCfg(Section):
    traded_fraction_tol: float = Field(gt=0, json_schema_extra=_cold())
    rho_tol: float = Field(gt=0, json_schema_extra=_cold())
    crisis_ratio_rel_tol: float = Field(gt=0, json_schema_extra=_cold())
    dispersion_min: float = Field(ge=1, json_schema_extra=_cold())
    chi2_level: float = Field(gt=0, lt=1, json_schema_extra=_cold())
    chi2_min_expected: float = Field(gt=0, json_schema_extra=_cold())


class Settings(BaseSettings):
    model_config = SettingsConfigDict(frozen=True, extra="forbid")

    seed: int = Field(ge=0, json_schema_extra=_cold())
    runtime: RuntimeCfg
    data: DataCfg
    logging: LoggingCfg
    pricing: PricingCfg
    solver: SolverCfg
    market: MarketCfg
    rates: RatesCfg
    spreads: SpreadsCfg
    regime: RegimeCfg
    scenarios: ScenariosCfg
    ratings: RatingsCfg
    arrivals: ArrivalsCfg
    noise: NoiseCfg
    curve: CurveCfg
    eligibility: EligibilityCfg
    index: IndexCfg
    issuer: IssuerCfg
    events: EventsCfg
    features: FeaturesCfg
    conformal: ConformalCfg
    eval: EvalCfg
    tiers: TiersCfg
    flags: FlagsCfg
    fan: FanCfg
    waterfall: WaterfallCfg
    model: ModelCfg
    backtest: BacktestCfg
    crisis: CrisisCfg
    live: LiveCfg
    api: ApiCfg
    bench: BenchCfg
    adversary: AdversaryCfg
    stylized: StylizedCfg

    @model_validator(mode="after")
    def _bracket_keeps_prices_defined(self) -> Settings:
        if self.solver.lo <= -self.pricing.compounding_per_year:
            raise ValueError("solver.lo must exceed -pricing.compounding_per_year")
        return self


def deep_merge(base: Mapping[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, Mapping) and isinstance(merged.get(key), Mapping):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _set_path(tree: dict[str, Any], path: tuple[str, ...], value: Any) -> None:
    node = tree
    for part in path[:-1]:
        node = node.setdefault(part, {})
        if not isinstance(node, dict):
            raise ConfigError(f"config path {'.'.join(path)} crosses a non-section value")
    node[path[-1]] = value


def env_overrides(env: Mapping[str, str]) -> dict[str, Any]:
    """`YUBI__section__key=value` as a nested dict, plus the DATA_DIR and PORT shortcuts.

    YUBI__ values are parsed as YAML scalars so "0.05" becomes a float and "[0, 5]" a list;
    Names are lowercased because Windows upper-cases environment variables; every key is
    lowercase. DATA_DIR stays a plain string and PORT an int.
    """
    tree: dict[str, Any] = {}
    if env.get("DATA_DIR"):
        _set_path(tree, ("data", "dir"), env["DATA_DIR"])
    if env.get("PORT"):
        _set_path(tree, ("runtime", "port"), int(env["PORT"]))
    for name in sorted(env):
        if name.startswith(ENV_PREFIX):
            parts = tuple(name[len(ENV_PREFIX) :].lower().split("__"))
            if not all(parts):
                raise ConfigError(f"malformed env override {name}")
            _set_path(tree, parts, yaml.safe_load(env[name]))
    return tree


def _read_yaml(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ConfigError(f"{path} must hold a mapping at the top level")
    return loaded


def load_settings(
    yaml_path: Path, env: Mapping[str, str], config_file: Path | None = None
) -> Settings:
    """Load order (last wins): default YAML, env overrides, then CONFIG_FILE."""
    raw = deep_merge(_read_yaml(yaml_path), env_overrides(env))
    if config_file is not None:
        raw = deep_merge(raw, _read_yaml(config_file))
    return Settings.model_validate(raw)


def config_hash(settings: Settings) -> str:
    canonical = json.dumps(settings.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()[:12]


def settings_from_env(env: Mapping[str, str]) -> Settings:
    config_file = env.get("CONFIG_FILE")
    return load_settings(DEFAULT_CONFIG, env, Path(config_file) if config_file else None)
