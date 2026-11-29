import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Point, QualitySeries, Score } from '../../api/types'
import { SOURCE_LABELS, modelLabel, month, toTime, year } from '../../lib/format'
import { useTheme } from '../../lib/theme'
import { Legend, TooltipBox, TooltipRow } from './common'
import { MARGIN, axisProps, fmt, yAxisProps, yearLabel, yearTicks } from './axes'

const BAR = { maxBarSize: 24, radius: [4, 4, 0, 0] as [number, number, number, number], isAnimationActive: false }

/** Grouped columns: one group per horizon, one column per model (colour follows the model). */
export function ScoreBars({ scores, metric }: { scores: Score[]; metric: 'MAE' | 'RMSE' | 'MASE' }) {
  const { palette: p } = useTheme()
  const models = [...new Set(scores.map((s) => s.model))]
  const horizons = [...new Set(scores.map((s) => s.horizon))].sort((a, b) => a - b)
  const rows = horizons.map((h) => ({
    h: `${h} mo`,
    ...Object.fromEntries(scores.filter((s) => s.horizon === h).map((s) => [s.model, s[metric]])),
  }))
  const color = (m: string) => p.series[models.indexOf(m) % p.series.length]
  return (
    <div className="chart">
      <Legend items={models.map((m) => ({ label: modelLabel(m), color: color(m), kind: 'bar' as const }))} />
      <ResponsiveContainer width="100%" height={320}>
        <BarChart data={rows} margin={MARGIN} barGap={2} barCategoryGap="25%">
          <CartesianGrid vertical={false} stroke={p.grid} />
          <XAxis dataKey="h" {...axisProps(p)} />
          <YAxis {...yAxisProps(p)} />
          {models.map((m) => (
            <Bar key={m} dataKey={m} name={modelLabel(m)} fill={color(m)} stroke={p.surface} strokeWidth={2} {...BAR} />
          ))}
          <Tooltip
            cursor={{ fill: p.grid, opacity: 0.4 }}
            content={({ active, payload, label }) =>
              active && payload?.length ? (
                <TooltipBox title={`${label} ahead · ${metric}`}>
                  {payload.map((it) => (
                    <TooltipRow
                      key={String(it.dataKey)}
                      label={modelLabel(String(it.dataKey))}
                      value={fmt(it.value, 2)}
                      color={color(String(it.dataKey))}
                      kind="bar"
                    />
                  ))}
                </TooltipBox>
              ) : null
            }
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

/** Monthly counts (single series: the card title names it, so no legend). */
export function CountBars({ points, unit }: { points: Point[]; unit: string }) {
  const { palette: p } = useTheme()
  const rows = points.map((pt) => ({ label: month(pt.date), value: pt.value }))
  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart data={rows} margin={MARGIN}>
        <CartesianGrid vertical={false} stroke={p.grid} />
        <XAxis dataKey="label" {...axisProps(p)} interval="preserveStartEnd" minTickGap={24} />
        <YAxis {...yAxisProps(p)} allowDecimals={false} />
        <Bar dataKey="value" fill={p.series[0]} {...BAR} />
        <Tooltip
          cursor={{ fill: p.grid, opacity: 0.4 }}
          content={({ active, payload, label }) =>
            active && payload?.length ? (
              <TooltipBox title={label}>
                <TooltipRow label={unit} value={fmt(payload[0].value, 0)} color={p.series[0]} kind="bar" />
              </TooltipBox>
            ) : null
          }
        />
      </BarChart>
    </ResponsiveContainer>
  )
}

/** Horizontal range bars: when each series has data. Colour follows the source. */
export function CoverageChart({ series }: { series: QualitySeries[] }) {
  const { palette: p } = useTheme()
  const rows = series
    .filter((s) => s.start && s.end)
    .map((s) => ({ ...s, range: [toTime(s.start!), toTime(s.end!)] as [number, number] }))
    .sort((a, b) => a.source.localeCompare(b.source) || a.range[0] - b.range[0])
  if (rows.length === 0) return <div className="empty">No series have data yet.</div>
  const sources = [...new Set(rows.map((r) => r.source))].sort()
  const color = (src: string) => p.series[sources.indexOf(src) % p.series.length]
  const min = Math.min(...rows.map((r) => r.range[0]))
  const max = Math.max(...rows.map((r) => r.range[1]))
  return (
    <div className="chart">
      <Legend items={sources.map((s) => ({ label: SOURCE_LABELS[s] ?? s, color: color(s), kind: 'bar' as const }))} />
      <ResponsiveContainer width="100%" height={rows.length * 28 + 40}>
        <BarChart data={rows} layout="vertical" margin={{ ...MARGIN, left: 8 }} barCategoryGap={4}>
          <CartesianGrid horizontal={false} stroke={p.grid} />
          <XAxis
            type="number"
            scale="time"
            domain={[min, max]}
            ticks={yearTicks(min, max)}
            tickFormatter={yearLabel}
            {...axisProps(p)}
          />
          <YAxis type="category" dataKey="series" {...yAxisProps(p)} width={190} />
          <Bar dataKey="range" maxBarSize={16} radius={4} isAnimationActive={false}>
            {rows.map((r) => (
              <Cell key={r.series} fill={color(r.source)} />
            ))}
          </Bar>
          <Tooltip
            cursor={{ fill: p.grid, opacity: 0.4 }}
            content={({ active, payload }) => {
              const r = payload?.[0]?.payload as (typeof rows)[number] | undefined
              if (!active || !r) return null
              const f = r.frequency === 'annual' ? year : month
              return (
                <TooltipBox title={r.series}>
                  <TooltipRow label="Source" value={SOURCE_LABELS[r.source] ?? r.source} color={color(r.source)} kind="bar" />
                  <TooltipRow label="Coverage" value={`${f(r.start)} – ${f(r.end)}`} />
                  <TooltipRow label="Observations" value={r.n_obs} />
                  <TooltipRow label="Missing" value={r.missing_pct === null ? '—' : `${fmt(r.missing_pct)}%`} />
                </TooltipBox>
              )
            }}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
