// Mirrors src/economic_pulse/api/schemas.py. Dates are ISO strings (YYYY-MM-DD).

export type Transform = 'level' | 'yoy' | 'mom'
export type ModelName = 'naive' | 'seasonal_naive' | 'historical_mean'
export type Split = 'train' | 'validation' | 'test'
export type AnomalyStatus = 'consistent with known event' | 'unconfirmed'

export interface ErrorResponse {
  error: { code: string; message: string }
}

export interface Health {
  status: string
  version: string
  data_loaded: boolean
  n_series: number
  latest_observation: string | null
  data_version: string | null
}

export interface Indicator {
  slug: string
  name: string
  source: string
  source_name: string
  unit: string
  frequency: 'annual' | 'monthly' | 'daily' | string
  country: string | null
  publication_lag_months: number
  is_target: boolean
  description: string
  start: string | null
  end: string | null
  n_obs: number
}

export interface Point {
  date: string
  value: number | null
}

export interface SeriesResponse {
  indicator: Indicator
  transform: Transform
  unit: string
  points: Point[]
}

export interface TargetPoint {
  date: string
  value: number
  split: Split
}

export interface TargetResponse {
  name: string
  unit: string
  source_series: string
  publication_lag_months: number
  points: TargetPoint[]
}

export interface ForecastPoint {
  horizon: number
  period: string
  steps_beyond_last_observation: number
  forecast: number
  lower_80: number | null
  upper_80: number | null
  lower_95: number | null
  upper_95: number | null
}

export interface ForecastResponse {
  model: ModelName
  model_description: string
  origin: string
  last_observed_period: string
  last_observed_value: number
  interval_method: string
  points: ForecastPoint[]
}

export interface ModelInfo {
  name: ModelName
  description: string
  kind: string
}

export interface Score {
  model: string
  horizon: number
  n_forecasts: number
  MAE: number
  RMSE: number
  MASE: number
}

export interface BacktestPoint {
  model: string
  horizon: number
  origin: string
  period: string
  forecast: number
  actual: number
}

export interface EvaluationResponse {
  evaluation_window: [string, string]
  publication_lag_months: number
  scores: Score[]
  best_by_horizon: Record<string, string>
  backtest: BacktestPoint[] | null
}

export interface Anomaly {
  series: string
  series_name: string
  date: string
  value: number | null
  method: string
  score: number | null
  detail: string
  known_event: string | null
  status: AnomalyStatus
}

export interface QualitySeries {
  series: string
  source: string
  frequency: string
  start: string | null
  end: string | null
  n_obs: number
  n_missing: number
  missing_pct: number | null
  n_errors: number
  n_flagged: number
}

export interface QualityResponse {
  generated_at: string
  checks: Record<string, number>
  series: QualitySeries[]
}

export interface NewsSummary {
  n_articles: number
  first: string | null
  last: string | null
  by_month: Point[]
  by_query: Record<string, number>
  by_language: Record<string, number>
  sentiment_available: boolean
  note: string
}
