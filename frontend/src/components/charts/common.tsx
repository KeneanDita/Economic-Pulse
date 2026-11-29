import type { ReactNode } from 'react'

export type LegendKey = 'line' | 'dashed' | 'band' | 'dot' | 'diamond' | 'bar'

export function Legend({ items }: { items: { label: string; color: string; kind: LegendKey; opacity?: number }[] }) {
  return (
    <div className="legend" aria-hidden="true">
      {items.map((it) => (
        <span className="legend-item" key={it.label}>
          <Key color={it.color} kind={it.kind} opacity={it.opacity} />
          {it.label}
        </span>
      ))}
    </div>
  )
}

export function Key({ color, kind, opacity = 1 }: { color: string; kind: LegendKey; opacity?: number }) {
  return (
    <svg width="18" height="10" viewBox="0 0 18 10">
      {kind === 'line' && <line x1="1" y1="5" x2="17" y2="5" stroke={color} strokeWidth="2" strokeLinecap="round" />}
      {kind === 'dashed' && (
        <>
          <line x1="1" y1="5" x2="17" y2="5" stroke={color} strokeWidth="2" strokeDasharray="4 3" />
          <circle cx="9" cy="5" r="3" fill="var(--surface)" stroke={color} strokeWidth="2" />
        </>
      )}
      {kind === 'band' && <rect x="1" y="1" width="16" height="8" rx="2" fill={color} opacity={opacity} />}
      {kind === 'bar' && <rect x="4" y="0" width="10" height="10" rx="2" fill={color} />}
      {kind === 'dot' && <circle cx="9" cy="5" r="4" fill={color} />}
      {kind === 'diamond' && <rect x="5.5" y="1.5" width="7" height="7" transform="rotate(45 9 5)" fill={color} />}
    </svg>
  )
}

export function TooltipBox({ title, children }: { title: ReactNode; children: ReactNode }) {
  return (
    <div className="tooltip">
      <div className="tooltip-title">{title}</div>
      {children}
    </div>
  )
}

export function TooltipRow({
  label,
  value,
  color,
  kind = 'line',
}: {
  label: string
  value: ReactNode
  color?: string
  kind?: LegendKey
}) {
  return (
    <div className="tooltip-row">
      <span className="k">
        {color && <Key color={color} kind={kind} />}
        {label}
      </span>
      <span className="v">{value}</span>
    </div>
  )
}

