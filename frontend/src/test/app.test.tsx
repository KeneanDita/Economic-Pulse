import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { DataTable } from '../components/ui'
import { makeQueryClient } from '../lib/queryClient'
import { ThemeProvider } from '../lib/theme'

const target = {
  name: 'CPI',
  unit: '%',
  source_series: 'imf_cpi',
  publication_lag_months: 3,
  points: [
    { date: '2024-03-01', value: 25, split: 'test' },
    { date: '2024-04-01', value: 24, split: 'test' },
    { date: '2024-05-01', value: 23, split: 'test' },
    { date: '2024-06-01', value: 21.5, split: 'test' },
  ],
}
const forecast = {
  model: 'naive',
  model_description: 'Last value.',
  origin: '2024-09-01',
  last_observed_period: '2024-06-01',
  last_observed_value: 21.5,
  interval_method: 'Empirical.',
  points: [1, 3, 6].map((h) => ({
    horizon: h,
    period: `2024-${String(9 + h).padStart(2, '0')}-01`.replace('2024-15', '2025-03'),
    steps_beyond_last_observation: h + 3,
    forecast: 21.5,
    lower_80: 15,
    upper_80: 28,
    lower_95: 10,
    upper_95: 33,
  })),
}
const routes: Record<string, unknown> = {
  '/health': { status: 'ok', version: '0.1.0', data_loaded: true, n_series: 2, latest_observation: '2024-06-01', data_version: 'v1' },
  '/api/v1/target': target,
  '/api/v1/forecasts': forecast,
  '/api/v1/evaluation': { evaluation_window: ['2017-01', '2021-12'], publication_lag_months: 3, scores: [{ model: 'naive', horizon: 1, n_forecasts: 60, MAE: 2.3, RMSE: 3, MASE: 1 }], best_by_horizon: { 1: 'naive' }, backtest: null },
  '/api/v1/anomalies': [
    { series: 'imf_cpi', series_name: 'Consumer prices', date: '2022-03-01', value: 140.2, method: 'z', score: 7.1, detail: '', known_event: null, status: 'unconfirmed' },
  ],
}

function mockApi(overrides: Record<string, Response> = {}) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const path = new URL(String(input), 'http://x').pathname
    if (overrides[path]) return overrides[path].clone()
    return path in routes ? Response.json(routes[path]) : Response.json({ error: { code: 'not_found', message: 'nope' } }, { status: 404 })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function renderAt(path: string) {
  return render(
    <QueryClientProvider client={makeQueryClient()}>
      <ThemeProvider>
        <MemoryRouter initialEntries={[path]}>
          <AppRoutes />
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>,
  )
}

describe('app', () => {
  it('renders the overview from API data', async () => {
    const fetchMock = mockApi()
    renderAt('/')
    expect(await screen.findByText('Inflation, Jun 2024')).toBeInTheDocument()
    expect(screen.getAllByText('21.5%')).toHaveLength(3) // latest value + two naive forecast tiles
    expect(await screen.findByText('Consumer prices')).toBeInTheDocument()
    expect(screen.getByText(/API online · 2 series/)).toBeInTheDocument()
    expect(screen.getByText('±2.3 pp')).toBeInTheDocument()
    const forecastCall = fetchMock.mock.calls.map(([u]) => String(u)).find((u) => u.includes('/forecasts'))
    expect(forecastCall).toContain('horizons=1&horizons=3&horizons=6')
  })

  it('shows a readable error when there is no data', async () => {
    mockApi({ '/api/v1/target': Response.json({ error: { code: 'no_data', message: 'Target not ingested' } }, { status: 503 }) })
    renderAt('/')
    expect((await screen.findAllByText(/Target not ingested/)).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/economic-pulse ingest/).length).toBeGreaterThan(0)
  })

  it('shows the API as offline when unreachable', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))))
    renderAt('/quality')
    expect(await screen.findByText('API offline', {}, { timeout: 4000 })).toBeInTheDocument()
  })

  it('renders a not-found page for unknown routes', () => {
    mockApi()
    renderAt('/nowhere')
    expect(screen.getByText('Page not found')).toBeInTheDocument()
  })
})

describe('DataTable', () => {
  it('sorts by a column and toggles direction', () => {
    render(
      <DataTable
        rows={[{ n: 2 }, { n: 10 }, { n: 1 }]}
        rowKey={(r) => String(r.n)}
        columns={[{ key: 'n', label: 'N', numeric: true }]}
      />,
    )
    const values = () => screen.getAllByRole('row').slice(1).map((r) => within(r).getByRole('cell').textContent)
    expect(values()).toEqual(['2', '10', '1'])
    fireEvent.click(screen.getByRole('button', { name: /N/ }))
    expect(values()).toEqual(['1', '2', '10'])
    fireEvent.click(screen.getByRole('button', { name: /N/ }))
    expect(values()).toEqual(['10', '2', '1'])
  })
})
