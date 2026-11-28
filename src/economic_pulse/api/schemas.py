"""Request and response models. These also generate the OpenAPI schema at /docs."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class Transform(StrEnum):
    level = "level"
    yoy = "yoy"  # year-over-year % change (monthly series only)
    mom = "mom"  # month-over-month % change (monthly series only)


class ModelName(StrEnum):
    naive = "naive"
    seasonal_naive = "seasonal_naive"
    historical_mean = "historical_mean"


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


class Health(BaseModel):
    status: str
    version: str
    data_loaded: bool
    n_series: int
    latest_observation: date | None
    data_version: str | None


class Indicator(BaseModel):
    slug: str
    name: str
    source: str
    source_name: str
    unit: str
    frequency: str
    country: str | None
    publication_lag_months: int
    is_target: bool
    description: str
    start: date | None = None
    end: date | None = None
    n_obs: int = 0


class Point(BaseModel):
    date: date
    value: float | None


class SeriesResponse(BaseModel):
    indicator: Indicator
    transform: Transform
    unit: str
    points: list[Point]


class TargetPoint(BaseModel):
    date: date
    value: float
    split: str = Field(description="train | validation | test")


class TargetResponse(BaseModel):
    name: str
    unit: str
    source_series: str
    publication_lag_months: int
    points: list[TargetPoint]


class ForecastPoint(BaseModel):
    horizon: int
    period: date
    steps_beyond_last_observation: int
    forecast: float
    lower_80: float | None = None
    upper_80: float | None = None
    lower_95: float | None = None
    upper_95: float | None = None


class ForecastResponse(BaseModel):
    model: ModelName
    model_description: str
    origin: date = Field(description="Month the forecast is made, when the latest CPI became available")
    last_observed_period: date
    last_observed_value: float
    interval_method: str
    points: list[ForecastPoint]


class ModelInfo(BaseModel):
    name: ModelName
    description: str
    kind: str


class Score(BaseModel):
    model: str
    horizon: int
    n_forecasts: int
    MAE: float
    RMSE: float
    MASE: float


class BacktestPoint(BaseModel):
    model: str
    horizon: int
    origin: date
    period: date
    forecast: float
    actual: float


class EvaluationResponse(BaseModel):
    evaluation_window: list[str]
    publication_lag_months: int
    scores: list[Score]
    best_by_horizon: dict[int, str]
    backtest: list[BacktestPoint] | None = None


class Anomaly(BaseModel):
    series: str
    series_name: str
    date: date
    value: float | None
    method: str
    score: float | None
    detail: str
    known_event: str | None
    status: str = Field(description="'consistent with known event' or 'unconfirmed'")


class QualitySeries(BaseModel):
    series: str
    source: str
    frequency: str
    start: date | None
    end: date | None
    n_obs: int
    n_missing: int
    missing_pct: float | None
    n_errors: int
    n_flagged: int


class QualityResponse(BaseModel):
    generated_at: datetime
    checks: dict[str, int]
    series: list[QualitySeries]


class NewsSummary(BaseModel):
    n_articles: int
    first: datetime | None
    last: datetime | None
    by_month: list[Point]
    by_query: dict[str, int]
    by_language: dict[str, int]
    sentiment_available: bool
    note: str
