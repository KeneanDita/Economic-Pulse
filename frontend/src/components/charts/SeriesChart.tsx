import {
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { Anomaly, Point } from '../../api/types'
import { toTime, year } from '../../lib/format'
import { useTheme } from '../../lib/theme'
import { Legend, TooltipBox, TooltipRow } from './common'
import { MARGIN, axisProps, fmt, monthTitle, yAxisProps, yearLabel, yearTicks } from './axes'

interface Row {
  t: number
  value: number | null
  known?: number
  unconfirmed?: number
  flag?: Anomaly
}

type DotProps = { cx?: number; cy?: number; index?: number; value?: unknown }

/** One series over time, optionally with flagged observations (shape + colour encode status). */
export function SeriesChart({
  points,
  unit,
  annual = false,
  zeroLine = false,
  flags,
  height = 360,
}: {
  points: Point[]
  unit: string
  annual?: boolean
  zeroLine?: boolean
  flags?: Anomaly[]
  height?: number
}) {
  const { palette: p } = useTheme()
  const byDate = new Map((flags ?? []).map((f) => [toTime(f.date), f]))
  const rows: Row[] = points.map((pt) => {
    const t = toTime(pt.date)
    const f = byDate.get(t)
    return {
      t,
      value: pt.value,
      flag: f,
      known: f?.status === 'consistent with known event' ? (pt.value ?? undefined) : undefined,
      unconfirmed: f?.status === 'unconfirmed' ? (pt.value ?? undefined) : undefined,
    }
  })
  if (rows.length === 0) return <div className="empty">No observations in this range.</div>
  const min = rows[0].t
  const max = rows.at(-1)!.t
  const [line, unconf, known] = [p.series[0], p.series[1], p.series[2]]
  const hasFlags = Boolean(flags?.length)

  const marker =
    (kind: 'diamond' | 'circle', color: string) =>
    ({ cx, cy, index, value }: DotProps) =>
      value === undefined || value === null || cx === undefined || cy === undefined ? (
        <g key={index} />
      ) : kind === 'diamond' ? (
        <rect
          key={index}
          x={cx - 5}
          y={cy - 5}
          width={10}
          height={10}
          transform={`rotate(45 ${cx} ${cy})`}
          fill={color}
          stroke={p.surface}
          strokeWidth={2}
        />
      ) : (
        <circle key={index} cx={cx} cy={cy} r={5.5} fill={color} stroke={p.surface} strokeWidth={2} />
      )

  return (
    <div className="chart">
      {hasFlags && (
        <Legend
          items={[
            { label: 'Value', color: line, kind: 'line' },
            { label: 'Consistent with known event', color: known, kind: 'diamond' },
            { label: 'Unconfirmed', color: unconf, kind: 'dot' },
          ]}
        />
      )}
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={rows} margin={MARGIN}>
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
          <YAxis {...yAxisProps(p)} domain={['auto', 'auto']} tickFormatter={(v: number) => compact(v)} />
          {zeroLine && <ReferenceLine y={0} stroke={p.axis} />}
          <Line
            dataKey="value"
            stroke={line}
            strokeWidth={2}
            dot={annual && rows.length < 40 ? { r: 3, fill: line, stroke: p.surface, strokeWidth: 1 } : false}
            activeDot={{ r: 4, stroke: p.surface, strokeWidth: 2 }}
            isAnimationActive={false}
          />
          {hasFlags && (
            <>
              <Line dataKey="known" stroke="none" dot={marker('diamond', known)} activeDot={false} isAnimationActive={false} />
              <Line dataKey="unconfirmed" stroke="none" dot={marker('circle', unconf)} activeDot={false} isAnimationActive={false} />
            </>
          )}
          <Tooltip
            cursor={{ stroke: p.axis }}
            content={({ active, payload, label }) => {
              const row = payload?.[0]?.payload as Row | undefined
              if (!active || !row) return null
              return (
                <TooltipBox title={annual ? year(new Date(label as number).toISOString()) : monthTitle(label as number)}>
                  <TooltipRow label={unit} value={fmt(row.value, 2)} color={line} />
                  {row.flag && (
                    <>
                      <TooltipRow label="Robust z" value={fmt(row.flag.score, 1)} />
                      <div className="tooltip-note">
                        {row.flag.known_event ? `Near: ${row.flag.known_event}` : 'No known event nearby (unconfirmed)'}
                      </div>
                    </>
                  )}
                </TooltipBox>
              )
            }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  )
}

function compact(v: number): string {
  const a = Math.abs(v)
  if (a >= 1e9) return `${+(v / 1e9).toFixed(1)}B`
  if (a >= 1e6) return `${+(v / 1e6).toFixed(1)}M`
  if (a >= 1e4) return `${+(v / 1e3).toFixed(0)}K`
  return String(+v.toFixed(2))
}
