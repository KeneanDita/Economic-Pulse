import { QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { makeQueryClient } from './lib/queryClient'
import { ThemeProvider } from './lib/theme'
import { AnomaliesPage } from './pages/Anomalies'
import { EvaluationPage } from './pages/Evaluation'
import { ForecastsPage } from './pages/Forecasts'
import { IndicatorsPage } from './pages/Indicators'
import { NewsPage } from './pages/News'
import { NotFoundPage } from './pages/NotFound'
import { OverviewPage } from './pages/Overview'
import { QualityPage } from './pages/Quality'

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<OverviewPage />} />
        <Route path="forecasts" element={<ForecastsPage />} />
        <Route path="indicators" element={<IndicatorsPage />} />
        <Route path="anomalies" element={<AnomaliesPage />} />
        <Route path="evaluation" element={<EvaluationPage />} />
        <Route path="quality" element={<QualityPage />} />
        <Route path="news" element={<NewsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}

const queryClient = makeQueryClient()

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </ThemeProvider>
    </QueryClientProvider>
  )
}
