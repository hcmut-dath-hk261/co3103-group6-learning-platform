import { useEffect, useState } from 'react'
import { fetchHealth, type Health } from './api'
import { Link, useRouter } from './router'

function App() {
  const { pathname } = useRouter()
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setError(true))
  }, [])

  if (pathname !== '/' && pathname !== '') {
    return (
      <main>
        <h1>Page not found</h1>
        <p>The address you entered does not match a page.</p>
        <Link to="/">Return home</Link>
      </main>
    )
  }

  return (
    <main>
      <h1>CO3103 Group 6</h1>
      {error && <p>Backend unreachable</p>}
      {!error && !health && <p>Checking backend…</p>}
      {health && (
        <p>
          API: {health.status}, database: {health.database}
        </p>
      )}
    </main>
  )
}

export default App
