import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'

export type ThemeChoice = 'system' | 'light' | 'dark'
type Resolved = 'light' | 'dark'

/** Chart colours. Categorical slots 1-3 validated all-pairs (CVD + normal vision) in both modes. */
const PALETTES = {
  light: {
    series: ['#257de0', '#f47230', '#00b894', '#f2a600'],
    surface: '#ffffff',
    text: '#191919',
    text2: '#666666',
    grid: '#e7e7e7',
    axis: '#c2c2c2',
    splitValidation: 'rgba(37,125,224,0.07)',
    splitTest: 'rgba(102,102,102,0.08)',
  },
  dark: {
    series: ['#338ced', '#e76624', '#00a888', '#d28e05'],
    surface: '#191919',
    text: '#efefef',
    text2: '#9c9c9c',
    grid: '#303030',
    axis: '#474747',
    splitValidation: 'rgba(51,140,237,0.10)',
    splitTest: 'rgba(255,255,255,0.06)',
  },
} as const

export type ChartPalette = (typeof PALETTES)[Resolved]

interface ThemeState {
  choice: ThemeChoice
  resolved: Resolved
  palette: ChartPalette
  setChoice: (c: ThemeChoice) => void
}

const ThemeContext = createContext<ThemeState | null>(null)
const STORAGE_KEY = 'economic-pulse-theme'
const media = () => window.matchMedia('(prefers-color-scheme: dark)')

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [choice, setChoice] = useState<ThemeChoice>(
    () => (localStorage.getItem(STORAGE_KEY) as ThemeChoice | null) ?? 'system',
  )
  const [systemDark, setSystemDark] = useState(() => media().matches)

  useEffect(() => {
    const mq = media()
    const onChange = () => setSystemDark(mq.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])

  useEffect(() => {
    const root = document.documentElement
    if (choice === 'system') {
      delete root.dataset.theme
      localStorage.removeItem(STORAGE_KEY)
    } else {
      root.dataset.theme = choice
      localStorage.setItem(STORAGE_KEY, choice)
    }
  }, [choice])

  const resolved: Resolved = choice === 'system' ? (systemDark ? 'dark' : 'light') : choice
  const value = useMemo(
    () => ({ choice, resolved, palette: PALETTES[resolved], setChoice }),
    [choice, resolved],
  )
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

// oxlint-disable-next-line react/only-export-components -- the provider and its hook belong together
export function useTheme(): ThemeState {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme must be used inside ThemeProvider')
  return ctx
}
