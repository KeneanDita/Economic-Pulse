import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { ForecastResponse, TargetPoint } from '../../api/types'
import { toTime } from '../../lib/format'
import { buildForecastRows, type Row } from '../../lib/forecastRows'
import { useTheme } from '../../lib/theme'
import { Legend, TooltipBox, TooltipRow } from './common'
import { MARGIN, axisProps, fmt, monthTitle, yAxisProps, yearLabel, yearTicks } from './axes'

export function ForecastChart({
  history,
  forecast,
  showSplits = false,
  height = 400,
}: {
  history: TargetPoint[]
  forecast: ForecastResponse
  showSplits?: boolean
  height?: number
}) {
  const { palette: p } = useTheme()
  const rows = buildForecastRows(history, forecast)
  const [obs, fc] = [p.series[0], p.series[1]]
  const min = rows[0]?.t ?? 0
  const max = rows.at(-1)?.t ?? 0
  const hasBands = forecast.points.some((pt) => pt.lower_80 !== null)

  const splitRange = (split: string) => {
    const pts = history.filter((h) => h.split === split)
    return pts.length ? [toTime(pts[0].date), toTime(pts.at(-1)!.date)] : null
  }
  const validation = showSplits ? splitRange('validation') : null
  const test = showSplits ? splitRange('test') : null
  const origin = toTime(forecast.origin)

  return (
    <div className="chart">
      <Legend
        items={[
          { label: 'Observed', color: obs, kind: 'line' },
          { label: 'Forecast', color: fc, kind: 'dashed' },
          ...(hasBands
            ? [
                { label: '80% interval', color: fc, kind: 'band' as const, opacity: 0.3 },
                { label: '95% interval', color: fc, kind: 'band' as const, opacity: 0.13 },
              ]
            : []),
        ]}
      />
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={rows} margin={MARGIN}>
          <CartesianGrid vertical={false} stroke={p.grid} />
          {validation && (
            <ReferenceArea
              x1={validation[0]}
              x2={validation[1]}
              fill={p.splitValidation}
              label={{ value: 'validation', position: 'insideTopLeft', fill: p.text2, fontSize: 11 }}
            />
          )}
          {test && (
            <ReferenceArea
              x1={test[0]}
              x2={test[1]}
              fill={p.splitTest}
              label={{ value: 'test (held out)', position: 'insideTopLeft', fill: p.text2, fontSize: 11 }}
            />
          )}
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
          <Area dataKey="band95" stroke="none" fill={fc} fillOpacity={0.13} isAnimationActive={false} activeDot={false} />
          <Area dataKey="band80" stroke="none" fill={fc} fillOpacity={0.3} isAnimationActive={false} activeDot={false} />
          <ReferenceLine
            x={origin}
            stroke={p.text2}
            strokeDasharray="2 3"
            label={{ value: 'forecast origin', position: 'insideTopRight', fill: p.text2, fontSize: 11 }}
          />
          <Line
            dataKey="observed"
            stroke={obs}
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4, stroke: p.surface, strokeWidth: 2 }}
            isAnimationActive={false}
          />
          <Line
            dataKey="forecast"
            stroke={fc}
            strokeWidth={2}
            strokeDasharray="6 4"
            connectNulls
            isAnimationActive={false}
            activeDot={false}
            dot={(props: { cx?: number; cy?: number; payload?: Row; index?: number }) =>
              props.payload?.isForecast && props.cx !== undefined && props.cy !== undefined ? (
                <circle
                  key={props.index}
                  cx={props.cx}
                  cy={props.cy}
                  r={4.5}
                  fill={p.surface}
                  stroke={fc}
                  strokeWidth={2}
                />
              ) : (
                <g key={props.index} />
              )
            }
          />
          <Tooltip
            cursor={{ stroke: p.axis }}
            content={({ active, payload, label }) => {
              const row = payload?.[0]?.payload as Row | undefined
              if (!active || !row) return null
              return (
                <TooltipBox title={monthTitle(label as number)}>
                  {row.observed !== undefined && (
                    <TooltipRow label="Observed" value={fmt(row.observed, 1, '%')} color={obs} />
                  )}
                  {row.isForecast && (
                    <>
                      <TooltipRow
                        label={`Forecast (${row.horizon} mo)`}
                        value={fmt(row.forecast, 1, '%')}
                        color={fc}
                        kind="dashed"
                      />
                      {row.band80 && (
                        <TooltipRow label="80% range" value={`${fmt(row.band80[0])} to ${fmt(row.band80[1])}%`} />
                      )}
                      {row.band95 && (
                        <TooltipRow label="95% range" value={`${fmt(row.band95[0])} to ${fmt(row.band95[1])}%`} />
                      )}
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
