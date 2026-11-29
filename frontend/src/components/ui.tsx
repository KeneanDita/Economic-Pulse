import type { UseQueryResult } from '@tanstack/react-query'
import { useMemo, useState, type ReactNode } from 'react'
import { ApiError } from '../api/client'
import type { AnomalyStatus } from '../api/types'
import { useTheme } from '../lib/theme'

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="page-head">
      <h1>{title}</h1>
      {children && <p>{children}</p>}
    </header>
  )
}

export function Card({
  title,
  sub,
  actions,
  children,
}: {
  title?: string
  sub?: ReactNode
  actions?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="card">
      {(title || actions) && (
        <div className="card-head">
          <div>
            {title && <h2>{title}</h2>}
            {sub && <div className="sub">{sub}</div>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  )
}

export function StatTile({
  label,
  value,
  sub,
  title,
}: {
  label: string
  value: ReactNode
  sub?: ReactNode
  title?: string
}) {
  return (
    <div className="card tile" title={title}>
      <span className="tile-label">{label}</span>
      <span className="tile-value">{value}</span>
      {sub && <span className="tile-sub">{sub}</span>}
    </div>
  )
}

export function Notice({ kind = 'info', children }: { kind?: 'info' | 'warn' | 'error'; children: ReactNode }) {
  const icon = kind === 'info' ? 'ℹ' : '⚠'
  return (
    <div className={`notice ${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      <span aria-hidden="true">{icon}</span>
      <div>{children}</div>
    </div>
  )
}

export function ErrorNotice({ error }: { error: unknown }) {
  const e = error instanceof ApiError ? error : null
  const hint =
    e?.code === 'no_data'
      ? 'Run `uv run economic-pulse ingest` to load data, then refresh.'
      : e?.code === 'unreachable'
        ? 'Start it with `uv run uvicorn economic_pulse.api.main:app`.'
        : null
  return (
    <Notice kind="error">
      <strong>{e ? `API error (${e.code})` : 'Something went wrong'}</strong>
      {error instanceof Error ? error.message : String(error)}
      {hint && <div className="caption">{hint}</div>}
    </Notice>
  )
}

export function Skeleton({ height = 120 }: { height?: number }) {
  return <div className="skeleton" style={{ height }} aria-busy="true" aria-label="Loading" />
}

/** Render a query: skeleton while loading, a readable error on failure, children on success. */
export function Loaded<T>({
  query,
  height,
  children,
}: {
  query: UseQueryResult<T>
  height?: number
  children: (data: T) => ReactNode
}) {
  if (query.isError) return <ErrorNotice error={query.error} />
  if (query.data === undefined) return <Skeleton height={height} />
  return <>{children(query.data)}</>
}

export interface Option<V extends string | number> {
  value: V
  label: string
  disabled?: boolean
}

export function Segmented<V extends string | number>({
  label,
  options,
  value,
  onChange,
}: {
  label: string
  options: Option<V>[]
  value: V
  onChange: (v: V) => void
}) {
  return (
    <div className="field">
      <span>{label}</span>
      <div className="segmented" role="group" aria-label={label}>
        {options.map((o) => (
          <button
            key={o.value}
            type="button"
            aria-pressed={o.value === value}
            disabled={o.disabled}
            onClick={() => onChange(o.value)}
          >
            {o.label}
          </button>
        ))}
      </div>
    </div>
  )
}

/** Multi-select as toggle chips (e.g. forecast horizons). */
export function Chips({
  label,
  options,
  values,
  onChange,
}: {
  label: string
  options: Option<number>[]
  values: number[]
  onChange: (v: number[]) => void
}) {
  const toggle = (v: number) =>
    onChange(values.includes(v) ? values.filter((x) => x !== v) : [...values, v].sort((a, b) => a - b))
  return (
    <div className="field">
      <span>{label}</span>
      <div className="segmented chips" role="group" aria-label={label}>
        {options.map((o) => (
          <button key={o.value} type="button" aria-pressed={values.includes(o.value)} onClick={() => toggle(o.value)}>
            {o.label}
          </button>
        ))}
      </div>
    </div>
  )
}

export function Select<V extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string
  options: Option<V>[]
  value: V
  onChange: (v: V) => void
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value as V)}>
        {options.map((o) => (
          <option key={o.value} value={o.value} disabled={o.disabled}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  )
}

/** Status is carried by shape + label, never colour alone. */
export function StatusBadge({ status }: { status: AnomalyStatus }) {
  const { palette } = useTheme()
  const known = status === 'consistent with known event'
  return (
    <span className="badge">
      <svg className="mark" viewBox="0 0 10 10" aria-hidden="true">
        {known ? (
          <rect x="1.5" y="1.5" width="7" height="7" transform="rotate(45 5 5)" fill={palette.series[2]} />
        ) : (
          <circle cx="5" cy="5" r="4.5" fill={palette.series[1]} />
        )}
      </svg>
      {known ? 'Consistent with known event' : 'Unconfirmed'}
    </span>
  )
}

// ── sortable table ─────────────────────────────────────────────────────────
export interface Column<T> {
  key: string
  label: string
  render?: (row: T) => ReactNode
  sortValue?: (row: T) => string | number | null
  numeric?: boolean
  wrap?: boolean
}

export function DataTable<T>({
  rows,
  columns,
  rowKey,
  caption,
  maxHeight = true,
}: {
  rows: T[]
  columns: Column<T>[]
  rowKey: (row: T, i: number) => string
  caption?: string
  maxHeight?: boolean
}) {
  const [sort, setSort] = useState<{ key: string; dir: 1 | -1 } | null>(null)
  const sorted = useMemo(() => {
    if (!sort) return rows
    const col = columns.find((c) => c.key === sort.key)
    const get = col?.sortValue ?? ((r: T) => (r as Record<string, unknown>)[sort.key] as string | number | null)
    return [...rows].sort((a, b) => {
      const x = get(a)
      const y = get(b)
      if (x === y) return 0
      if (x === null || x === undefined) return 1
      if (y === null || y === undefined) return -1
      return (x < y ? -1 : 1) * sort.dir
    })
  }, [rows, columns, sort])

  if (rows.length === 0) return <div className="empty">No rows to show.</div>
  return (
    <div className={`table-wrap ${maxHeight ? 'table-scroll' : ''}`}>
      <table>
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead>
          <tr>
            {columns.map((c) => {
              const active = sort?.key === c.key
              return (
                <th
                  key={c.key}
                  className={c.numeric ? 'num' : undefined}
                  aria-sort={active ? (sort.dir === 1 ? 'ascending' : 'descending') : 'none'}
                >
                  <button
                    type="button"
                    onClick={() =>
                      setSort(active ? (sort.dir === 1 ? { key: c.key, dir: -1 } : null) : { key: c.key, dir: 1 })
                    }
                  >
                    {c.label}
                    <span aria-hidden="true">{active ? (sort.dir === 1 ? '▲' : '▼') : ''}</span>
                  </button>
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>
          {sorted.map((row, i) => (
            <tr key={rowKey(row, i)}>
              {columns.map((c) => (
                <td key={c.key} className={c.numeric ? 'num' : c.wrap ? 'wrap' : undefined}>
                  {c.render ? c.render(row) : String((row as Record<string, unknown>)[c.key] ?? '—')}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
