import { useQuality } from '../api/hooks'
import { CoverageChart } from '../components/charts/BarCharts'
import { Card, DataTable, Loaded, PageHeader, StatTile } from '../components/ui'
import { SOURCE_LABELS, month, num, year } from '../lib/format'

export function QualityPage() {
  const q = useQuality()
  return (
    <div className="page">
      <PageHeader title="Data quality">
        Automated checks over every ingested series: missing values, stale series, structural errors, and
        suspicious period-over-period changes.
      </PageHeader>
      <Loaded query={q} height={110}>
        {(data) => (
          <>
            <div className="tiles">
              <StatTile label="Missing values" value={data.checks.missing_value ?? 0} />
              <StatTile label="Flagged changes" value={data.checks.suspicious_change ?? 0} />
              <StatTile label="Stale series" value={data.checks.stale ?? 0} />
              <StatTile
                label="Structural errors"
                value={data.series.reduce((a, s) => a + s.n_errors, 0)}
                sub="Duplicates, invalid or future dates, impossible values"
              />
            </div>
            <Card title="Coverage" sub="When each series has data">
              <CoverageChart series={data.series} />
            </Card>
            <Card title="Per-series summary">
              <DataTable
                rows={data.series}
                rowKey={(r) => r.series}
                caption="Data quality by series"
                columns={[
                  { key: 'series', label: 'Series' },
                  { key: 'source', label: 'Source', render: (r) => SOURCE_LABELS[r.source] ?? r.source },
                  { key: 'frequency', label: 'Frequency' },
                  { key: 'start', label: 'Start', render: (r) => (r.frequency === 'annual' ? year : month)(r.start) },
                  { key: 'end', label: 'End', render: (r) => (r.frequency === 'annual' ? year : month)(r.end) },
                  { key: 'n_obs', label: 'Observations', numeric: true },
                  { key: 'n_missing', label: 'Missing', numeric: true },
                  { key: 'missing_pct', label: 'Missing %', numeric: true, render: (r) => num(r.missing_pct) },
                  { key: 'n_errors', label: 'Errors', numeric: true },
                  { key: 'n_flagged', label: 'Flagged', numeric: true },
                ]}
              />
            </Card>
          </>
        )}
      </Loaded>
    </div>
  )
}
