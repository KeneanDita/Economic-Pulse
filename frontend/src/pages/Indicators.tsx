import { useSearchParams } from 'react-router-dom'
import { useIndicators, useSeries } from '../api/hooks'
import type { Indicator, Transform } from '../api/types'
import { SeriesChart } from '../components/charts/SeriesChart'
import { Icon } from '../components/icons'
import { Card, DataTable, ErrorNotice, Loaded, Notice, PageHeader, Segmented, Select, Skeleton } from '../components/ui'
import { downloadCsv, month, num, year } from '../lib/format'

const TRANSFORMS: { value: Transform; label: string }[] = [
  { value: 'level', label: 'Level' },
  { value: 'yoy', label: 'Year-over-year %' },
  { value: 'mom', label: 'Month-over-month %' },
]

export function IndicatorsPage() {
  const indicators = useIndicators()
  return (
    <div className="page">
      <PageHeader title="Indicators">
        Every ingested series from the World Bank, FRED and the IMF, as published or as percent changes.
      </PageHeader>
      <Loaded query={indicators}>
        {(all) => {
          const available = all.filter((i) => i.n_obs > 0)
          return available.length === 0 ? (
            <Notice kind="warn">No indicators have data yet. Run <code>uv run economic-pulse ingest</code>.</Notice>
          ) : (
            <Explorer available={available} />
          )
        }}
      </Loaded>
    </div>
  )
}

function Explorer({ available }: { available: Indicator[] }) {
  const [params, setParams] = useSearchParams()
  const update = (patch: Record<string, string>) => setParams({ ...Object.fromEntries(params), ...patch }, { replace: true })

  const sources = [...new Set(available.map((i) => i.source_name))].sort()
  const source = params.get('source') ?? 'all'
  const options = available.filter((i) => source === 'all' || i.source_name === source)
  const ind = options.find((i) => i.slug === params.get('series')) ?? options.find((i) => i.is_target) ?? options[0]
  const monthly = ind.frequency === 'monthly'
  const requested = (params.get('transform') ?? 'level') as Transform
  const transform: Transform = monthly ? requested : 'level'
  const firstYear = Number(year(ind.start))
  const lastYear = Number(year(ind.end))
  const from = Math.min(Math.max(Number(params.get('from') ?? Math.max(firstYear, 2000)), firstYear), lastYear)

  const series = useSeries(ind.slug, transform, `${from}-01-01`)
  const fmtDate = ind.frequency === 'annual' ? year : month

  return (
    <>
      <div className="controls">
        <Select
          label="Source"
          value={source}
          onChange={(v) => update({ source: v, series: '' })}
          options={[{ value: 'all', label: 'All sources' }, ...sources.map((s) => ({ value: s, label: s }))]}
        />
        <Select
          label="Indicator"
          value={ind.slug}
          onChange={(v) => update({ series: v })}
          options={options.map((i) => ({ value: i.slug, label: `${i.name} (${i.country ?? 'global'})` }))}
        />
        <Segmented
          label="Show"
          value={transform}
          onChange={(v) => update({ transform: v })}
          options={TRANSFORMS.map((t) => ({ ...t, disabled: !monthly && t.value !== 'level' }))}
        />
        <label className="field">
          <span>From year</span>
          <input
            type="number"
            min={firstYear}
            max={lastYear}
            value={from}
            onChange={(e) => e.target.value && update({ from: e.target.value })}
            style={{ minWidth: 110 }}
          />
        </label>
      </div>

      <Card
        title={ind.name}
        sub={series.data?.unit ?? ind.unit}
        actions={
          series.data && (
            <button
              type="button"
              className="btn"
              onClick={() => downloadCsv(`${ind.slug}_${transform}.csv`, series.data.points as unknown as Record<string, unknown>[])}
            >
              <Icon name="download" size={15} /> Download CSV
            </button>
          )
        }
      >
        {series.isError ? (
          <ErrorNotice error={series.error} />
        ) : series.data ? (
          <>
            <SeriesChart
              points={series.data.points}
              unit={series.data.unit}
              annual={ind.frequency === 'annual'}
              zeroLine={transform !== 'level'}
            />
            <p className="caption">
              <strong>Source:</strong> {ind.source_name} · <strong>Frequency:</strong> {ind.frequency} ·{' '}
              <strong>Coverage:</strong> {fmtDate(ind.start)} to {fmtDate(ind.end)} ({ind.n_obs} observations) ·{' '}
              <strong>Published</strong> about {ind.publication_lag_months} months after the period it describes.
            </p>
            {ind.description && <p className="caption">{ind.description}</p>}
            <details className="explain">
              <summary>Data table ({series.data.points.length} rows)</summary>
              <div style={{ marginTop: 10 }}>
                <DataTable
                  rows={[...series.data.points].reverse()}
                  rowKey={(r) => r.date}
                  caption={`${ind.name} values`}
                  columns={[
                    { key: 'date', label: 'Period', render: (r) => fmtDate(r.date) },
                    { key: 'value', label: series.data.unit, numeric: true, render: (r) => num(r.value, 2) },
                  ]}
                />
              </div>
            </details>
          </>
        ) : (
          <Skeleton height={360} />
        )}
      </Card>
    </>
  )
}
