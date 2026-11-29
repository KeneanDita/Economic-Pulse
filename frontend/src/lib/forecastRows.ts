import type { ForecastResponse, TargetPoint } from '../api/types'
import { toTime } from './format'

export interface Row {
  t: number
  observed?: number
  forecast?: number
  band80?: [number, number]
  band95?: [number, number]
  horizon?: number
  isForecast?: boolean
}

export function buildForecastRows(history: TargetPoint[], fc: ForecastResponse): Row[] {
  const rows = new Map<number, Row>()
  for (const p of history) rows.set(toTime(p.date), { t: toTime(p.date), observed: p.value })
  // Bridge from the last observation so the fan visibly starts from known data.
  const anchorT = toTime(fc.last_observed_period)
  const v = fc.last_observed_value
  rows.set(anchorT, { ...rows.get(anchorT), t: anchorT, observed: v, forecast: v, band80: [v, v], band95: [v, v] })
  for (const p of fc.points) {
    const t = toTime(p.period)
    rows.set(t, {
      t,
      forecast: p.forecast,
      horizon: p.horizon,
      isForecast: true,
      band80: p.lower_80 !== null && p.upper_80 !== null ? [p.lower_80, p.upper_80] : undefined,
      band95: p.lower_95 !== null && p.upper_95 !== null ? [p.lower_95, p.upper_95] : undefined,
    })
  }
  return [...rows.values()].sort((a, b) => a.t - b.t)
}
