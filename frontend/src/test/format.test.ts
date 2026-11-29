import { describe, expect, it } from 'vitest'
import { yearTicks } from '../components/charts/axes'
import { month, pp, toCsv, toTime, year } from '../lib/format'

describe('format', () => {
  it('formats months without timezone drift', () => {
    expect(month('2024-06-01')).toBe('Jun 2024')
    expect(month('2024-01-01T00:00:00')).toBe('Jan 2024')
    expect(month(null)).toBe('—')
    expect(year('1999-01-01')).toBe('1999')
  })

  it('formats percentage-point deltas with a sign', () => {
    expect(pp(1.234)).toBe('+1.2 pp')
    expect(pp(-0.5)).toBe('−0.5 pp')
  })

  it('escapes CSV cells', () => {
    expect(toCsv([{ a: 'x,y', b: 'say "hi"', c: null }])).toBe('a,b,c\n"x,y","say ""hi""",')
    expect(toCsv([])).toBe('')
  })

  it('picks year ticks that stay readable', () => {
    const ticks = yearTicks(toTime('2001-01-01'), toTime('2024-06-01'))
    expect(ticks.length).toBeLessThanOrEqual(9)
    expect(new Date(ticks[0]).getUTCFullYear() % 5).toBe(0)
  })
})
