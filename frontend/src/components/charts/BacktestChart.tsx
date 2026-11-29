import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { BacktestPoint } from '../../api/types'
import { modelLabel, toTime } from '../../lib/format'
import { useTheme } from '../../lib/theme'
import { Legend, TooltipBox, TooltipRow } from './common'
import { MARGIN, axisProps, fmt, monthTitle, yAxisProps, yearLabel, yearTicks } from './axes'

export function BacktestChart({ rows, model, horizon }: { rows: BacktestPoint[]; model: string; horizon: number }) {
  const { palette: p } = useTheme()
  const data = rows
    .filter((r) => r.model === model && r.horizon === horizon)
    .map((r) => ({ t: toTime(r.period), actual: r.actual, forecast: r.forecast, origin: r.origin }))
    .sort((a, b) => a.t - b.t)
  if (data.length === 0) return <div className="empty">No backtest forecasts for this selection.</div>
  const min = data[0].t
  const max = data.at(-1)!.t
  const [act, fc] = [p.series[0], p.series[1]]
  return (
    <div className="chart">
      <Legend
        items={[
          { label: 'Actual', color: act, kind: 'line' },
          { label: `${modelLabel(model)}, ${horizon}-month forecast`, color: fc, kind: 'dashed' },
        ]}
      />
      <ResponsiveContainer width="100%" height={340}>
        <LineChart data={data} margin={MARGIN}>
          <CartesianGrid vertical={false} stroke={p.grid} />
          <XAxis
            dataKey="t"
            type="number"
            scale="time"
            domain={[min, max]}
            ticks={yearTicks(min, max)}
            tickFormatter={yearLabel}
            {...axisProps(p)}
          />
          <YAxis {...yAxisProps(p)} tickFormatter={(v: number) => `${v}%`} />
          <ReferenceLine y={0} stroke={p.axis} />
          <Line dataKey="actual" stroke={act} strokeWidth={2} dot={false} isAnimationActive={false} activeDot={{ r: 4, stroke: p.surface, strokeWidth: 2 }} />
          <Line
            dataKey="forecast"
            stroke={fc}
            strokeWidth={2}
            strokeDasharray="6 4"
            dot={false}
            isAnimationActive={false}
            activeDot={{ r: 4, fill: p.surface, stroke: fc, strokeWidth: 2 }}
          />
          <Tooltip
            cursor={{ stroke: p.axis }}
            content={({ active, payload, label }) => {
              const r = payload?.[0]?.payload as (typeof data)[number] | undefined
              if (!active || !r) return null
              return (
                <TooltipBox title={monthTitle(label as number)}>
                  <TooltipRow label="Actual" value={fmt(r.actual, 1, '%')} color={act} />
                  <TooltipRow label="Forecast" value={fmt(r.forecast, 1, '%')} color={fc} kind="dashed" />
                  <TooltipRow label="Error" value={`${fmt(r.forecast - r.actual, 1)} pp`} />
                </TooltipBox>
              )
            }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
