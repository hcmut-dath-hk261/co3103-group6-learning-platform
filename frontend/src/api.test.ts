import { afterEach, expect, test, vi } from 'vitest'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  vi.resetModules()
})

test('signs in through the backend when no auth mode is set', async () => {
  const session = { access_token: 'jwt', token_type: 'bearer', user: { id: 1 } }
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => session })
  vi.stubGlobal('fetch', fetchMock)
  const { login } = await import('./api')
  await expect(login({ email: 'learner@example.com', password: 'password1' })).resolves.toEqual(session)
  expect(fetchMock).toHaveBeenCalledWith('/api/auth/login', expect.objectContaining({ method: 'POST' }))
})

test('keeps the local mock only when VITE_AUTH_API_MODE is mock', async () => {
  vi.stubEnv('VITE_AUTH_API_MODE', 'mock')
  const fetchMock = vi.fn()
  vi.stubGlobal('fetch', fetchMock)
  const { login } = await import('./api')
  await expect(login({ email: 'nobody@example.com', password: 'password1' })).rejects.toMatchObject({ code: 'wrong_credentials' })
  expect(fetchMock).not.toHaveBeenCalled()
})
