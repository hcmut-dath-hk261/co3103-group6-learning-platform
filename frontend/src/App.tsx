import { useEffect, useState } from 'react'
import { fetchHealth, type Health } from './api'

function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setError(true))
  }, [])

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
