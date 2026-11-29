import { useSearchParams } from 'react-router-dom'
import { useAnomalies, useSeries } from '../api/hooks'
import type { Anomaly } from '../api/types'
import { SeriesChart } from '../components/charts/SeriesChart'
import { Card, ErrorNotice, Loaded, Notice, PageHeader, Select, Skeleton, StatTile } from '../components/ui'
import { AnomalyTable } from './Overview'

const KNOWN = 'consistent with known event'

export function AnomaliesPage() {
  const all = useAnomalies()
  return (
    <div className="page">
      <PageHeader title="Unusual movements">
        Observations whose period-over-period change is extreme for that series (robust z-score above 6). A flag
        is a statistical signal, not a confirmed event: flags within a few months of a documented event are
        marked "consistent with known event", the rest stay "unconfirmed" until someone investigates.
      </PageHeader>
      <Loaded query={all}>
        {(rows) => (rows.length === 0 ? <Notice>No unusual movements flagged.</Notice> : <Flags rows={rows} />)}
      </Loaded>
    </div>
  )
}

function Flags({ rows }: { rows: Anomaly[] }) {
  const [params, setParams] = useSearchParams()
  const update = (patch: Record<string, string>) => setParams({ ...Object.fromEntries(params), ...patch }, { replace: true })
  const names = new Map(rows.map((r) => [r.series, r.series_name]))
  const series = names.has(params.get('series') ?? '') ? params.get('series')! : ''
  const status = params.get('status') ?? ''
  const shown = rows.filter((r) => (!series || r.series === series) && (!status || r.status === status))
  const known = shown.filter((r) => r.status === KNOWN).length

  return (
    <>
      <div className="controls">
        <Select
          label="Indicator"
          value={series}
          onChange={(v) => update({ series: v })}
          options={[{ value: '', label: 'All indicators' }, ...[...names].map(([value, label]) => ({ value, label }))]}
        />
        <Select
          label="Status"
          value={status}
          onChange={(v) => update({ status: v })}
          options={[
            { value: '', label: 'Any status' },
            { value: KNOWN, label: 'Consistent with known event' },
            { value: 'unconfirmed', label: 'Unconfirmed' },
          ]}
        />
      </div>
      <div className="tiles">
        <StatTile label="Flags shown" value={shown.length} />
        <StatTile label="Consistent with known event" value={known} />
        <StatTile label="Unconfirmed" value={shown.length - known} />
      </div>
      {series ? (
        <FlagChart slug={series} name={names.get(series)!} flags={shown} />
      ) : (
        <Notice>Pick an indicator to see its flags on a chart.</Notice>
      )}
      <Card title="Flagged observations">
        <AnomalyTable rows={shown} showScore />
      </Card>
    </>
  )
}

function FlagChart({ slug, name, flags }: { slug: string; name: string; flags: Anomaly[] }) {
  const series = useSeries(slug, 'level')
  return (
    <Card title={name} sub={series.data?.unit}>
      {series.isError ? (
        <ErrorNotice error={series.error} />
      ) : series.data ? (
        <SeriesChart
          points={series.data.points}
          unit={series.data.unit}
          annual={series.data.indicator.frequency === 'annual'}
          flags={flags}
        />
      ) : (
        <Skeleton height={360} />
      )}
    </Card>
  )
}
