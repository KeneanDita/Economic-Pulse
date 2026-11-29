const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/** "2024-06-01" -> "Jun 2024". Parsed by hand so the browser's timezone can't shift the month. */
export function month(iso: string | null | undefined): string {
  if (!iso) return '—'
  const [y, m] = iso.slice(0, 10).split('-').map(Number)
  return `${MONTHS[m - 1]} ${y}`
}

export function year(iso: string | null | undefined): string {
  return iso ? iso.slice(0, 4) : '—'
}

/** ISO date -> epoch ms at UTC midnight, for numeric time axes. */
export function toTime(iso: string): number {
  return Date.parse(`${iso.slice(0, 10)}T00:00:00Z`)
}

export function timeToMonth(t: number): string {
  return month(new Date(t).toISOString())
}

export function num(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  return v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
}

export function pct(v: number | null | undefined, digits = 1): string {
  return v === null || v === undefined ? '—' : `${num(v, digits)}%`
}

export function pp(v: number): string {
  return `${v >= 0 ? '+' : '−'}${num(Math.abs(v), 1)} pp`
}

export const MODEL_LABELS: Record<string, string> = {
  naive: 'Naive',
  seasonal_naive: 'Seasonal naive',
  historical_mean: 'Historical mean',
}

export const SOURCE_LABELS: Record<string, string> = {
  world_bank: 'World Bank',
  fred: 'FRED',
  imf: 'IMF',
  local: 'Local (NBE)',
}

export const modelLabel = (m: string) => MODEL_LABELS[m] ?? m

export function toCsv(rows: Record<string, unknown>[]): string {
  if (rows.length === 0) return ''
  const cols = Object.keys(rows[0])
  const cell = (v: unknown) => {
    const s = v === null || v === undefined ? '' : String(v)
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
  }
  return [cols.join(','), ...rows.map((r) => cols.map((c) => cell(r[c])).join(','))].join('\n')
}

export function downloadCsv(filename: string, rows: Record<string, unknown>[]): void {
  const blob = new Blob([toCsv(rows)], { type: 'text/csv' })
  const url = URL.createObjectURL(blob)
  const a = Object.assign(document.createElement('a'), { href: url, download: filename })
  a.click()
  URL.revokeObjectURL(url)
}
