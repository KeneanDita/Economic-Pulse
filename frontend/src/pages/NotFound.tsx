import { Link } from 'react-router-dom'
import { PageHeader } from '../components/ui'

export function NotFoundPage() {
  return (
    <div className="page">
      <PageHeader title="Page not found">That page doesn't exist.</PageHeader>
      <p>
        <Link to="/">Back to the overview</Link>
      </p>
    </div>
  )
}
