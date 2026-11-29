import { useSearchParams } from 'react-router-dom'
import { useForecast, useModels, useTarget } from '../api/hooks'
import type { ModelName } from '../api/types'
import { ForecastChart } from '../components/charts/ForecastChart'
import { Card, Chips, DataTable, ErrorNotice, Notice, PageHeader, Segmented, Select, Skeleton } from '../components/ui'
import { modelLabel, month, num } from '../lib/format'

const WINDOWS = [
  { value: '5', label: '5 years' },
  { value: '10', label: '10 years' },
  { value: 'all', label: 'All' },
]

export function ForecastsPage() {
  const [params, setParams] = useSearchParams()
  const model = (params.get('model') ?? 'naive') as ModelName
  const horizons = (params.get('h') ?? '1,3,6')
    .split(',')
    .map(Number)
    .filter((h) => h >= 1 && h <= 12)
  const window = params.get('window') ?? '10'
  const update = (patch: Record<string, string>) => setParams({ ...Object.fromEntries(params), ...patch }, { replace: true })

  const models = useModels()
  const target = useTarget()
  const forecast = useForecast(model, horizons)

  return (
    <div className="page">
      <PageHeader title="Forecasts">
        Choose a baseline model and horizons. Forecasts are made from the month the latest CPI figure became
        available, with empirical prediction intervals from each model's own past errors.
      </PageHeader>

      <div className="controls">
        <Select
          label="Model"
          value={model}
          onChange={(v) => update({ model: v })}
          options={(models.data ?? [{ name: 'naive' as ModelName }]).map((m) => ({ value: m.name, label: modelLabel(m.name) }))}
        />
        <Chips
          label="Horizons (months ahead of the origin)"
          values={horizons}
          onChange={(v) => update({ h: v.join(',') })}
          options={Array.from({ length: 12 }, (_, i) => ({ value: i + 1, label: String(i + 1) }))}
        />
        <Segmented label="History shown" value={window} onChange={(v) => update({ window: v })} options={WINDOWS} />
      </div>

      {horizons.length === 0 ? (
        <Notice>Choose at least one horizon.</Notice>
      ) : (
        <Card title={`${modelLabel(model)} forecast`} sub="Shaded backgrounds mark the validation and held-out test periods">
          {target.isError || forecast.isError ? (
            <ErrorNotice error={target.error ?? forecast.error} />
          ) : target.data && forecast.data ? (
            (() => {
              const fc = forecast.data
              const years = window === 'all' ? null : Number(window)
              const cutoff = years ? `${Number(fc.last_observed_period.slice(0, 4)) - years}-01-01` : ''
              return (
                <>
                  <ForecastChart
                    history={target.data.points.filter((p) => p.date >= cutoff)}
                    forecast={fc}
                    showSplits
                    height={420}
                  />
                  <p className="caption">{fc.model_description}</p>
                  <p className="caption">{fc.interval_method}</p>
                  <h2 style={{ margin: '18px 0 10px' }}>Forecast values</h2>
                  <DataTable
                    rows={fc.points}
                    rowKey={(r) => String(r.horizon)}
                    maxHeight={false}
                    caption="Forecast values by horizon"
                    columns={[
                      { key: 'horizon', label: 'Horizon (months)', numeric: true },
                      { key: 'period', label: 'For', render: (r) => month(r.period) },
                      { key: 'steps_beyond_last_observation', label: 'Months past last data', numeric: true },
                      { key: 'forecast', label: 'Forecast %', numeric: true, render: (r) => num(r.forecast) },
                      { key: 'lower_80', label: '80% low', numeric: true, render: (r) => num(r.lower_80) },
                      { key: 'upper_80', label: '80% high', numeric: true, render: (r) => num(r.upper_80) },
                      { key: 'lower_95', label: '95% low', numeric: true, render: (r) => num(r.lower_95) },
                      { key: 'upper_95', label: '95% high', numeric: true, render: (r) => num(r.upper_95) },
                    ]}
                  />
                  <details className="explain">
                    <summary>How to read this</summary>
                    <ul>
                      <li>
                        <strong>Origin {month(fc.origin)}</strong> is when the latest CPI ({month(fc.last_observed_period)})
                        became available, so a 1-month forecast is {fc.points[0]?.steps_beyond_last_observation ?? 4}{' '}
                        months past the last real data point.
                      </li>
                      <li>Solid line: published data. Dashed line, hollow markers and shading: forecasts.</li>
                      <li>These are baselines. Machine-learning models are judged by whether they beat them.</li>
                    </ul>
                  </details>
                </>
              )
            })()
          ) : (
            <Skeleton height={420} />
          )}
        </Card>
      )}
    </div>
  )
}
