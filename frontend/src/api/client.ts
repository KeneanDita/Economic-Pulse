import type { ErrorResponse } from './types'

/** Empty by default: same origin (Vite proxy in dev, FastAPI serving the build in prod). */
export const API_BASE = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')

export type Params = Record<string, string | number | boolean | (string | number)[] | null | undefined>

export class ApiError extends Error {
  readonly code: string
  readonly status: number

  constructor(status: number, code: string, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

export function buildUrl(path: string, params?: Params): string {
  const qs = new URLSearchParams()
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value === null || value === undefined) continue
    for (const v of Array.isArray(value) ? value : [value]) qs.append(key, String(v))
  }
  const query = qs.toString()
  return `${API_BASE}${path}${query ? `?${query}` : ''}`
}

/** GET a JSON endpoint. Non-2xx responses become ApiError with the API's error code. */
export async function apiGet<T>(path: string, params?: Params, signal?: AbortSignal): Promise<T> {
  let response: Response
  try {
    response = await fetch(buildUrl(path, params), { signal, headers: { accept: 'application/json' } })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err
    throw new ApiError(0, 'unreachable', `Cannot reach the API${API_BASE ? ` at ${API_BASE}` : ''}. Is it running?`)
  }
  if (!response.ok) {
    let body: Partial<ErrorResponse> | undefined
    try {
      body = await response.json()
    } catch {
      body = undefined
    }
    throw new ApiError(
      response.status,
      body?.error?.code ?? 'http_error',
      body?.error?.message ?? `Request failed with status ${response.status}`,
    )
  }
  return (await response.json()) as T
}
