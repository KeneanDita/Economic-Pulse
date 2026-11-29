import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useHealth } from '../api/hooks'
import { month } from '../lib/format'
import { useTheme, type ThemeChoice } from '../lib/theme'
import { Icon } from './icons'

const NAV = [
  { to: '/', label: 'Overview', icon: 'overview' },
  { to: '/forecasts', label: 'Forecasts', icon: 'forecasts' },
  { to: '/indicators', label: 'Indicators', icon: 'indicators' },
  { to: '/anomalies', label: 'Unusual movements', icon: 'anomalies' },
  { to: '/evaluation', label: 'Model evaluation', icon: 'evaluation' },
  { to: '/quality', label: 'Data quality', icon: 'quality' },
  { to: '/news', label: 'News', icon: 'news' },
]

function ApiStatus() {
  const health = useHealth()
  if (health.isPending) return <div className="status-pill">Checking API…</div>
  if (health.isError) {
    const offline = health.error instanceof ApiError && health.error.code === 'unreachable'
    return (
      <div className="status-pill" role="status">
        <span className="dot down" />
        {offline ? 'API offline' : 'API error'}
      </div>
    )
  }
  const h = health.data
  return (
    <>
      <div className="status-pill" role="status">
        <span className={`dot ${h.data_loaded ? 'ok' : 'warn'}`} />
        {h.data_loaded ? `API online · ${h.n_series} series` : 'Online, no data loaded'}
      </div>
      <div className="meta-line">
        Latest data: {month(h.latest_observation)}
        <br />
        API v{h.version}
        <br />
        Data version <code>{h.data_version ?? '—'}</code>
      </div>
    </>
  )
}

const THEMES: { value: ThemeChoice; icon: string; label: string }[] = [
  { value: 'system', icon: 'monitor', label: 'Match system theme' },
  { value: 'light', icon: 'sun', label: 'Light theme' },
  { value: 'dark', icon: 'moon', label: 'Dark theme' },
]

export function Layout() {
  const queryClient = useQueryClient()
  const { choice, setChoice } = useTheme()
  const [open, setOpen] = useState(false)

  return (
    <div className={`shell ${open ? 'nav-open' : ''}`}>
      <aside className="sidebar" aria-label="Main navigation">
        <div className="brand">
          <div className="brand-mark">
            <Icon name="pulse" />
          </div>
          <div>
            <div className="brand-name">EconomicPulse</div>
            <div className="brand-sub">Ethiopian macro monitoring</div>
          </div>
        </div>
        <nav className="nav">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === '/'} onClick={() => setOpen(false)}>
              <Icon name={n.icon} />
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <ApiStatus />
          <div className="row-buttons">
            <button type="button" className="btn" onClick={() => queryClient.invalidateQueries()}>
              <Icon name="refresh" size={15} /> Refresh
            </button>
            <div className="segmented" role="group" aria-label="Theme">
              {THEMES.map((t) => (
                <button
                  key={t.value}
                  type="button"
                  aria-pressed={choice === t.value}
                  aria-label={t.label}
                  title={t.label}
                  onClick={() => setChoice(t.value)}
                >
                  <Icon name={t.icon} size={14} />
                </button>
              ))}
            </div>
          </div>
          <a href="/docs" target="_blank" rel="noreferrer" className="meta-line">
            API docs ↗
          </a>
        </div>
      </aside>
      <div>
        <div className="mobile-bar">
          <button type="button" className="btn icon" aria-label="Open navigation" onClick={() => setOpen(!open)}>
            <Icon name="menu" />
          </button>
          <strong>EconomicPulse</strong>
        </div>
        <main className="main">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
