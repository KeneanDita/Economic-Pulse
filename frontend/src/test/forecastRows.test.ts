import { describe, expect, it } from 'vitest'
import type { ForecastResponse } from '../api/types'
import { buildForecastRows } from '../lib/forecastRows'

const fc: ForecastResponse = {
  model: 'naive',
  model_description: '',
  origin: '2024-09-01',
  last_observed_period: '2024-06-01',
  last_observed_value: 20,
  interval_method: '',
  points: [
    { horizon: 1, period: '2024-10-01', steps_beyond_last_observation: 4, forecast: 20, lower_80: 15, upper_80: 25, lower_95: 10, upper_95: 30 },
  ],
}

describe('buildForecastRows', () => {
  it('anchors the forecast path and bands at the last observation', () => {
    const rows = buildForecastRows(
      [
        { date: '2024-05-01', value: 19, split: 'test' },
        { date: '2024-06-01', value: 20, split: 'test' },
      ],
      fc,
    )
    expect(rows).toHaveLength(3)
    const anchor = rows[1]
    expect(anchor).toMatchObject({ observed: 20, forecast: 20, band80: [20, 20] })
    expect(anchor.isForecast).toBeUndefined()
    expect(rows[2]).toMatchObject({ forecast: 20, band80: [15, 25], band95: [10, 30], horizon: 1, isForecast: true })
  })
})
