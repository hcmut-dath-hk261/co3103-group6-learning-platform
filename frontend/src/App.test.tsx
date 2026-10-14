import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App'

afterEach(() => vi.unstubAllGlobals())

test('shows backend and database status', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: 'ok', database: 'ok' }) }),
  )
  render(<App />)
  expect(await screen.findByText('API: ok, database: ok')).toBeInTheDocument()
})

test('does not show a backend failure message when the backend is down', async () => {
  const fetchMock = vi.fn().mockRejectedValue(new Error('down'))
  vi.stubGlobal('fetch', fetchMock)
  render(<App />)
  await waitFor(() => expect(fetchMock).toHaveBeenCalled())
  expect(screen.queryByText('Backend unreachable')).not.toBeInTheDocument()
})
