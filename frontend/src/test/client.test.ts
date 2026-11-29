import { describe, expect, it, vi } from 'vitest'
import { ApiError, apiGet, buildUrl } from '../api/client'

describe('api client', () => {
  it('builds repeated query params for lists and skips empty values', () => {
    expect(buildUrl('/api/v1/forecasts', { model: 'naive', horizons: [1, 6], since: undefined })).toBe(
      '/api/v1/forecasts?model=naive&horizons=1&horizons=6',
    )
    expect(buildUrl('/health')).toBe('/health')
  })

  it('turns API error bodies into ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(JSON.stringify({ error: { code: 'no_data', message: 'nothing' } }), { status: 503 })),
    )
    await expect(apiGet('/api/v1/target')).rejects.toMatchObject({ status: 503, code: 'no_data', message: 'nothing' })
  })

  it('reports an unreachable API distinctly', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))))
    const err = (await apiGet("/health").catch((e: unknown) => e)) as ApiError
    expect(err).toBeInstanceOf(ApiError)
    expect(err.code).toBe('unreachable')
  })
})
