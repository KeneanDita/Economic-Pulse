import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { apiGet, type Params } from './client'
import type {
  Anomaly,
  EvaluationResponse,
  ForecastResponse,
  Health,
  Indicator,
  ModelInfo,
  ModelName,
  NewsSummary,
  QualityResponse,
  SeriesResponse,
  TargetResponse,
  Transform,
} from './types'

function useApi<T>(path: string, params?: Params, enabled = true) {
  return useQuery<T>({
    queryKey: [path, params ?? {}],
    queryFn: ({ signal }) => apiGet<T>(path, params, signal),
    enabled,
    placeholderData: keepPreviousData,
  })
}

export const useHealth = () =>
  useQuery<Health>({
    queryKey: ['/health'],
    queryFn: ({ signal }) => apiGet<Health>('/health', undefined, signal),
    refetchInterval: 30_000,
    retry: false,
  })

export const useTarget = () => useApi<TargetResponse>('/api/v1/target')
export const useModels = () => useApi<ModelInfo[]>('/api/v1/models')
export const useIndicators = () => useApi<Indicator[]>('/api/v1/indicators')
export const useQuality = () => useApi<QualityResponse>('/api/v1/quality')
export const useNews = () => useApi<NewsSummary>('/api/v1/news/summary')

export const useForecast = (model: ModelName, horizons: number[]) =>
  useApi<ForecastResponse>('/api/v1/forecasts', { model, horizons }, horizons.length > 0)

export const useEvaluation = (includeBacktest = false) =>
  useApi<EvaluationResponse>('/api/v1/evaluation', { include_backtest: includeBacktest })

export const useAnomalies = (params?: { series?: string; since?: string; status?: string }) =>
  useApi<Anomaly[]>('/api/v1/anomalies', params)

export const useSeries = (slug: string | undefined, transform: Transform, start?: string) =>
  useApi<SeriesResponse>(`/api/v1/indicators/${slug}`, { transform, start }, Boolean(slug))
