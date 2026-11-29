import type { ChartPalette } from '../../lib/theme'
import { num, timeToMonth, toTime } from '../../lib/format'

export const MARGIN = { top: 12, right: 16, bottom: 4, left: 0 }

/** Jan-1 ticks every N years so the axis never gets crowded. */
export function yearTicks(min: number, max: number, maxTicks = 9): number[] {
  const y0 = new Date(min).getUTCFullYear()
  const y1 = new Date(max).getUTCFullYear()
  const step = [1, 2, 5, 10, 20].find((s) => (y1 - y0) / s <= maxTicks) ?? 25
  const ticks: number[] = []
  for (let y = Math.ceil(y0 / step) * step; y <= y1; y += step) {
    const t = toTime(`${y}-01-01`)
    if (t >= min && t <= max) ticks.push(t)
  }
  return ticks
}

export const yearLabel = (t: number) => String(new Date(t).getUTCFullYear())

export function axisProps(p: ChartPalette) {
  return {
    stroke: p.axis,
    tick: { fill: p.text2, fontSize: 12 },
    tickLine: { stroke: p.axis },
  }
}

export function yAxisProps(p: ChartPalette) {
  return {
    axisLine: false,
    tickLine: false,
    tick: { fill: p.text2, fontSize: 12 },
    width: 48,
  }
}

export const monthTitle = (t: number | string | undefined) => (typeof t === 'number' ? timeToMonth(t) : '')
export const fmt = (v: unknown, digits = 1, suffix = '') =>
  typeof v === 'number' ? `${num(v, digits)}${suffix}` : '—'
