import { useNews } from '../api/hooks'
import { CountBars } from '../components/charts/BarCharts'
import { Card, DataTable, Loaded, Notice, PageHeader, StatTile } from '../components/ui'
import { month } from '../lib/format'

const toRows = (counts: Record<string, number>) =>
  Object.entries(counts)
    .map(([key, articles]) => ({ key, articles }))
    .sort((a, b) => b.articles - a.articles)

export function NewsPage() {
  const news = useNews()
  return (
    <div className="page">
      <PageHeader title="News coverage">Articles about the Ethiopian economy collected from GDELT.</PageHeader>
      <Loaded query={news} height={110}>
        {(n) => (
          <>
            <Notice>{n.note}</Notice>
            {n.n_articles === 0 ? (
              <Notice kind="warn">
                No articles ingested yet. Run <code>uv run economic-pulse ingest --source gdelt</code> (slow: about 5 s per
                request).
              </Notice>
            ) : (
              <>
                <div className="tiles">
                  <StatTile label="Articles" value={n.n_articles.toLocaleString()} />
                  <StatTile label="First seen" value={month(n.first)} />
                  <StatTile label="Latest" value={month(n.last)} />
                </div>
                <Card title="Articles per month">
                  <CountBars points={n.by_month} unit="Articles" />
                </Card>
                <div className="grid-2">
                  <Card title="By query">
                    <DataTable
                      rows={toRows(n.by_query)}
                      rowKey={(r) => r.key}
                      columns={[{ key: 'key', label: 'Query' }, { key: 'articles', label: 'Articles', numeric: true }]}
                    />
                  </Card>
                  <Card title="By language">
                    <DataTable
                      rows={toRows(n.by_language)}
                      rowKey={(r) => r.key}
                      columns={[{ key: 'key', label: 'Language' }, { key: 'articles', label: 'Articles', numeric: true }]}
                    />
                  </Card>
                </div>
              </>
            )}
          </>
        )}
      </Loaded>
    </div>
  )
}
