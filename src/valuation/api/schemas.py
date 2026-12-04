"""Pydantic models for every /v1 endpoint. `make openapi` exports contracts/openapi.yaml from here.

Units: spreads in bp, yields in percent, prices clean per 100 face, money in INR as decimal strings.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Day = date
DecimalStr = Annotated[str, StringConstraints(pattern=r"^-?[0-9]+(\.[0-9]+)?$")]
Pair = tuple[float, float]
DecimalPair = tuple[DecimalStr, DecimalStr]

Rating = Literal[
    "AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-", "BB", "B", "C", "D"
]
Sector = Literal["PSU", "NBFC", "HFC", "CORP"]
Tier = Literal["auto", "review", "challenge"]
Grade = Literal["AAA", "AA", "A", "BBB", "BB", "B", "C", "D"]
ValuationStatus = Literal["ok", "insufficient_evidence"]
WaterfallStep = Literal["same_isin", "same_issuer", "similar_issuer", "matrix"]
Verdict = Literal["inside", "rich", "cheap", "no_band"]
Reload = Literal["hot", "warm", "cold"]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Meta(Body):
    config_hash: str = Field(pattern=r"^[0-9a-f]{12}$")
    as_of: Day


class Error(Body):
    code: str = Field(
        examples=["not_found", "invalid_input", "cold_change", "out_of_order", "data_contract"]
    )
    message: str
    detail: Any = None


class PricedLike(Body):
    """Grade implied by the spread against the B1 rating x tenor matrix (dates < valuation date).

    The field is null when the tenor bucket has fewer than two usable grades.
    """

    actual_grade: Grade
    implied_grade: Grade
    gap_grades: int = Field(
        description="implied minus actual in letter grades; positive = priced worse than rated"
    )
    flag: bool


class Health(Body):
    meta: Meta
    status: Literal["ok", "degraded"]
    version: str
    pipeline_seconds: float


class ModelInfo(Body):
    meta: Meta
    seed: int
    data_sha256: str
    library_versions: dict[str, str]
    n_bonds: int
    n_trades: int
    n_eligible_trades: int
    train_end: Day
    metrics: dict[str, float]


class CurvePoint(Body):
    tenor_years: float
    zero_pct: float


class Curve(Body):
    date: Day
    model: Literal["NS"]
    rmse_bp: float
    points: list[CurvePoint]


class HeatmapCell(Body):
    sector: Sector
    rating_bucket: str
    spread_bp: float
    change_bp: float
    n_bonds: int


class Mover(Body):
    isin: str
    issuer: str
    rating: Rating
    sector: Sector
    spread_bp: float
    change_bp: float
    tier: Tier


class MarketOverview(Body):
    meta: Meta
    curve: Curve
    curve_prev: Curve
    spread_heatmap: list[HeatmapCell]
    traded_today: int
    universe_size: int
    top_movers: list[Mover]


class BondSummary(Body):
    isin: str
    issuer: str
    sector: Sector
    rating: Rating
    maturity_date: Day
    coupon_pct: float
    days_since_trade: int | None
    tier: Tier


class BondList(Body):
    meta: Meta
    total: int
    items: list[BondSummary]


class Band(Body):
    level: float = Field(description="1 - alpha")
    spread_bp: Pair
    yield_pct: Pair
    clean_price: DecimalPair


class Point(Body):
    spread_bp: float
    yield_pct: float
    clean_price: DecimalStr
    dirty_price: DecimalStr
    accrued: DecimalStr


class FanPoint(Body):
    horizon_days: int
    band: Band | None


class Contribution(Body):
    feature: str
    value_bp: float


class Explanation(Body):
    anchor_bp: float
    last_spread_bp: float | None
    index_move_bp: float
    has_anchor: bool
    waterfall_step: WaterfallStep
    residual_bp: float
    contributions: list[Contribution]


class Evidence(Body):
    """Plain counts from dates < valuation date; never combined into a score."""

    own_trades: int
    days_since_trade: int | None
    issuer_trades: int
    cell_n: int


class CellInfo(Body):
    rating_bucket: str
    staleness_bucket: str
    merged_into: str | None
    n_calibration: int


class Valuation(Body):
    meta: Meta
    bond: BondSummary
    status: ValuationStatus
    point: Point
    band: Band | None
    fan: list[FanPoint]
    explanation: Explanation
    tier: Tier
    tier_reason: str
    priced_like: PricedLike | None
    evidence: Evidence
    cell: CellInfo


class HistoryTrade(Body):
    trade_ts: datetime
    clean_price: DecimalStr
    spread_bp: float
    notional_cr: float
    eligible: bool


class HistoryBand(Body):
    date: Day
    median_bp: float
    lower_bp: float
    upper_bp: float


class BondHistory(Body):
    meta: Meta
    isin: str
    trades: list[HistoryTrade]
    bands: list[HistoryBand]


class CoverageStat(Body):
    group: str = Field(description="cell id, union id (e.g. rating:AA) or 'all'")
    n: int
    covered: int
    coverage: float
    ci_low: float
    ci_high: float
    mean_width_bp: float
    within_target: bool


class TestResult(Body):
    __test__ = False

    name: str = Field(
        examples=[
            "kupiec",
            "christoffersen_ind",
            "christoffersen_cc",
            "dm_vs_B0",
            "dm_vs_B1",
            "dm_vs_B2",
        ]
    )
    statistic: float
    p_value: float
    reject_at_5pct: bool


class ReliabilityPoint(Body):
    nominal: float
    empirical: float
    ci_low: float
    ci_high: float


class Score(Body):
    method: Literal["model", "B0", "B1", "B2"]
    mae_bp: float
    rmse_bp: float
    interval_score: float | None = None


class CalibrationSummary(Body):
    meta: Meta
    alpha: float
    overall: CoverageStat
    cells: list[CoverageStat]
    unions: list[CoverageStat]
    reliability: list[ReliabilityPoint]
    tests: list[TestResult]
    scores: list[Score]


class CrisisPoint(Body):
    date: Day
    split_coverage: float | None
    tracker_coverage: float | None
    split_width_bp: float
    tracker_width_bp: float


class CrisisSummary(Body):
    split_min_coverage: float
    tracker_min_coverage: float
    recovery_trades_observed: int | None
    recovery_trades_predicted: float
    recovery_trades_split_observed: int | None


class CrisisReplay(Body):
    meta: Meta
    target: float
    window_trades: int
    shock_date: Day
    series: list[CrisisPoint]
    summary: CrisisSummary


class Holding(Body):
    isin: str
    face_inr: DecimalStr


class BatchRequest(Body):
    date: Day | None = None
    alpha: float | None = Field(default=None, gt=0, lt=0.5)
    holdings: list[Holding] = Field(min_length=1, max_length=5000)


class BatchRow(Body):
    isin: str
    face_inr: DecimalStr
    status: Literal["ok", "insufficient_evidence", "unknown_isin"]
    value_inr: DecimalStr | None
    value_band_inr: DecimalPair | None
    tier: Tier | None
    priced_like_flag: bool | None = None


class Nav(Body):
    value_inr: DecimalStr
    range_inr: DecimalPair = Field(
        description=(
            "sum of each valued bond's band edges (range if every bond sat at its band edge); "
            "no coverage claim"
        )
    )
    n_valued: int
    n_excluded: int


class BatchResponse(Body):
    meta: Meta
    rows: list[BatchRow]
    nav: Nav
    elapsed_ms: float = Field(description="server time to value the whole portfolio")


class ConfigField(Body):
    key: str = Field(examples=["conformal.alpha"])
    value: Any
    type: Literal["number", "integer", "boolean", "string", "array"]
    reload: Reload
    min: float | None = None
    max: float | None = None
    description: str


class ConfigView(Body):
    meta: Meta
    fields: list[ConfigField]


class ConfigChange(Body):
    changes: dict[str, Any] = Field(description="dotted key -> new value")


class ConfigPreview(Body):
    meta: Meta
    new_config_hash: str
    reload: Literal["hot", "warm"]
    coverage_before: float
    coverage_after: float
    width_bp_before: float
    width_bp_after: float
    tier_counts_before: dict[str, int]
    tier_counts_after: dict[str, int]
    elapsed_ms: float


class ConfigApplied(Body):
    meta: Meta
    previous_hash: str
    elapsed_ms: float


class ConfigHistoryEntry(Body):
    ts: datetime
    action: Literal["initial", "apply", "rollback"]
    config_hash: str
    changes: dict[str, Any]


class ConfigHistory(Body):
    meta: Meta
    entries: list[ConfigHistoryEntry]


class TradeIn(Body):
    trade_id: str
    isin: str
    trade_ts: datetime
    clean_price: DecimalStr
    notional_cr: float = Field(gt=0)
    is_inter_scheme: bool = False


class TradeIngested(Body):
    meta: Meta
    trade_id: str
    duplicate: bool
    eligible: bool
    covered: bool | None = Field(description="was the trade inside the band issued before it")
    cell: str
    tracker_q_lo: float
    tracker_q_hi: float
    valuation: Valuation


class QuoteCheckIn(Body):
    isin: str
    date: Day | None = None
    alpha: float | None = Field(default=None, gt=0, lt=0.5)
    clean_price: DecimalStr | None = None
    yield_pct: float | None = None

    @model_validator(mode="after")
    def _exactly_one_quote(self) -> QuoteCheckIn:
        if (self.clean_price is None) == (self.yield_pct is None):
            raise ValueError("give exactly one of clean_price or yield_pct")
        return self


class QuoteInput(Body):
    input: Literal["clean_price", "yield_pct"]
    clean_price: DecimalStr
    yield_pct: float
    spread_bp: float


class QuotePoint(Body):
    clean_price: DecimalStr
    yield_pct: float
    spread_bp: float


class QuoteCheck(Body):
    meta: Meta
    isin: str
    status: ValuationStatus
    quote: QuoteInput
    point: QuotePoint
    band: Band | None
    verdict: Verdict
    gap_bp: float | None = Field(
        description="signed quote spread minus nearest band edge; 0 inside; null for no_band"
    )
    band_position: float | None = Field(
        ge=0, le=1, description="0 = lower spread edge, 1 = upper; null unless inside"
    )
    priced_like: PricedLike | None
    tier: Tier
    tier_reason: str
