import { useState } from 'react'
import { useEvaluation } from '../api/hooks'
import { BacktestChart } from '../components/charts/BacktestChart'
import { ScoreBars } from '../components/charts/BarCharts'
import { Card, DataTable, Loaded, PageHeader, Segmented, Select } from '../components/ui'
import { modelLabel, num } from '../lib/format'

type Metric = 'MAE' | 'RMSE' | 'MASE'

export function EvaluationPage() {
  const ev = useEvaluation(true)
  const [metric, setMetric] = useState<Metric>('MAE')
  const [model, setModel] = useState('naive')
  const [horizon, setHorizon] = useState('1')

  return (
    <div className="page">
      <PageHeader title="Model evaluation">
        Rolling-origin backtest: each forecast only used data published by its origin. The 2022+ test period is
        held out and not shown.
      </PageHeader>
      <Loaded query={ev} height={360}>
        {(e) => {
          const models = [...new Set(e.scores.map((s) => s.model))]
          const horizons = [...new Set(e.scores.map((s) => s.horizon))].sort((a, b) => a - b)
          return (
            <>
              <Card
                title={`${metric} by forecast horizon`}
                sub={`Validation window ${e.evaluation_window[0]} to ${e.evaluation_window[1]} · ${
                  metric === 'MASE' ? 'relative to in-sample naive (below 1 is better)' : 'percentage points, lower is better'
                }`}
                actions={
                  <Segmented
                    label="Metric"
                    value={metric}
                    onChange={setMetric}
                    options={(['MAE', 'RMSE', 'MASE'] as const).map((m) => ({ value: m, label: m }))}
                  />
                }
              >
                <ScoreBars scores={e.scores} metric={metric} />
                <p className="caption">
                  Best by horizon (lowest MAE):{' '}
                  {Object.entries(e.best_by_horizon)
                    .sort(([a], [b]) => Number(a) - Number(b))
                    .map(([h, m], i) => (
                      <span key={h}>
                        {i > 0 && ', '}
                        {h} mo: <strong>{modelLabel(m)}</strong>
                      </span>
                    ))}
                </p>
                <div style={{ marginTop: 14 }}>
                  <DataTable
                    rows={e.scores}
                    rowKey={(r) => `${r.model}-${r.horizon}`}
                    caption="Scores by model and horizon"
                    columns={[
                      { key: 'model', label: 'Model', render: (r) => modelLabel(r.model) },
                      { key: 'horizon', label: 'Horizon (months)', numeric: true },
                      { key: 'n_forecasts', label: 'Forecasts', numeric: true },
                      { key: 'MAE', label: 'MAE', numeric: true, render: (r) => num(r.MAE, 2) },
                      { key: 'RMSE', label: 'RMSE', numeric: true, render: (r) => num(r.RMSE, 2) },
                      { key: 'MASE', label: 'MASE', numeric: true, render: (r) => num(r.MASE, 2) },
                    ]}
                  />
                </div>
              </Card>

              <Card
                title="Backtest detail"
                sub={`What ${modelLabel(model)} would have forecast ${horizon} month${horizon === '1' ? '' : 's'} ahead`}
              >
                <div className="controls" style={{ marginBottom: 14 }}>
                  <Select label="Model" value={model} onChange={setModel} options={models.map((m) => ({ value: m, label: modelLabel(m) }))} />
                  <Select
                    label="Horizon (months)"
                    value={horizon}
                    onChange={setHorizon}
                    options={horizons.map((h) => ({ value: String(h), label: String(h) }))}
                  />
                </div>
                <BacktestChart rows={e.backtest ?? []} model={model} horizon={Number(horizon)} />
              </Card>
            </>
          )
        }}
      </Loaded>
    </div>
  )
}
