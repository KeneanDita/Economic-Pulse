import { Link } from 'react-router-dom'
import { useAnomalies, useEvaluation, useForecast, useTarget } from '../api/hooks'
import type { Anomaly } from '../api/types'
import { ForecastChart } from '../components/charts/ForecastChart'
import { Card, DataTable, ErrorNotice, Loaded, Notice, PageHeader, Skeleton, StatTile, StatusBadge } from '../components/ui'
import { month, num, pct, pp } from '../lib/format'

const HORIZONS = [1, 3, 6]

export function OverviewPage() {
  const target = useTarget()
  const forecast = useForecast('naive', HORIZONS)
  const evaluation = useEvaluation()
  const recent = useAnomalies({ since: '2020-01-01' })

  return (
    <div className="page">
      <PageHeader title="Ethiopian inflation at a glance">
        Year-over-year consumer price inflation, the naive baseline forecast, and recent unusual movements
        across indicators.
      </PageHeader>

      <Loaded query={target} height={110}>
        {(t) => {
          const pts = t.points
          const latest = pts.at(-1)!
          const prev = pts.length > 3 ? pts.at(-4)! : pts[0]
          const delta = latest.value - prev.value
          const byH = new Map(forecast.data?.points.map((p) => [p.horizon, p]))
          const mae1 = evaluation.data?.scores.find((s) => s.model === 'naive' && s.horizon === 1)?.MAE
          return (
            <div className="tiles">
              <StatTile
                label={`Inflation, ${month(latest.date)}`}
                value={pct(latest.value)}
                title="Year-over-year change in the consumer price index (IMF)."
                sub={
                  <>
                    <span className={delta > 0 ? 'delta-up-bad' : 'delta-down-good'}>
                      {delta > 0 ? '▲' : '▼'} {pp(delta)}
                    </span>{' '}
                    vs {month(prev.date)}
                  </>
                }
              />
              {[1, 6].map((h) => {
                const p = byH.get(h)
                return (
                  <StatTile
                    key={h}
                    label={p ? `Forecast for ${month(p.period)}` : `${h}-month forecast`}
                    value={p ? pct(p.forecast) : '…'}
                    title="Naive baseline forecast."
                    sub={
                      p?.lower_80 != null && p.upper_80 != null
                        ? `80% range ${num(p.lower_80, 0)}% to ${num(p.upper_80, 0)}%`
                        : `${h} month${h > 1 ? 's' : ''} ahead of the origin`
                    }
                  />
                )
              })}
              <StatTile
                label="Typical 1-month error"
                value={mae1 !== undefined ? `±${num(mae1)} pp` : '…'}
                title="Validation MAE of the naive baseline."
                sub="Naive baseline, validation window"
              />
            </div>
          )
        }}
      </Loaded>

      <Card title="Year-over-year inflation: observed and forecast" sub="Naive baseline, since 2015">
        {target.isError || forecast.isError ? (
          <ErrorNotice error={target.error ?? forecast.error} />
        ) : target.data && forecast.data ? (
          <>
            <ForecastChart history={target.data.points.filter((p) => p.date >= '2015-01-01')} forecast={forecast.data} />
            <p className="caption">
              CPI is published about {target.data.publication_lag_months} months late: the latest figure is for{' '}
              <strong>{month(forecast.data.last_observed_period)}</strong>, so forecasts are made from{' '}
              <strong>{month(forecast.data.origin)}</strong>. The naive baseline (the last published value) is the
              benchmark every later model must beat. Shaded bands show how wrong it has actually been in the past.{' '}
              <Link to="/forecasts">Explore other models →</Link>
            </p>
          </>
        ) : (
          <Skeleton height={400} />
        )}
      </Card>

      <Card title="Recent unusual movements" sub="Flagged since 2020" actions={<Link to="/anomalies">All flags →</Link>}>
        <Loaded query={recent}>
          {(rows) =>
            rows.length === 0 ? (
              <Notice>No unusual movements flagged since 2020.</Notice>
            ) : (
              <AnomalyTable rows={rows} />
            )
          }
        </Loaded>
      </Card>
    </div>
  )
}

export function AnomalyTable({ rows, showScore = false }: { rows: Anomaly[]; showScore?: boolean }) {
  return (
    <DataTable
      rows={rows}
      rowKey={(r) => `${r.series}-${r.date}`}
      caption="Flagged observations"
      columns={[
        { key: 'date', label: 'Date', render: (r) => month(r.date) },
        { key: 'series_name', label: 'Indicator' },
        { key: 'value', label: 'Value', numeric: true, render: (r) => num(r.value, 2) },
        ...(showScore
          ? [{ key: 'score', label: 'Robust z', numeric: true, render: (r: Anomaly) => num(r.score, 1) }]
          : []),
        { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
        { key: 'known_event', label: 'Nearby known event', wrap: true, render: (r) => r.known_event ?? '—' },
      ]}
    />
  )
}
