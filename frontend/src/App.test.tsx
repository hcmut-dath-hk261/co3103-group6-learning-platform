import { render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App'

afterEach(() => vi.unstubAllGlobals())

test('shows backend and database status', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({ json: async () => ({ status: 'ok', database: 'ok' }) }),
  )
  render(<App />)
  expect(await screen.findByText('API: ok, database: ok')).toBeInTheDocument()
})

test('shows an error when the backend is down', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('down')))
  render(<App />)
  expect(await screen.findByText('Backend unreachable')).toBeInTheDocument()
})
