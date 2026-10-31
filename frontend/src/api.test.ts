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

test('loads completed quiz ids across pages and excludes non-quiz assessments', async () => {
  vi.stubEnv('VITE_AUTH_API_MODE', 'api')
  const pages = [
    { items: [{ assessment_id: 10, assessment_kind: 'quiz' }, { assessment_id: 11, assessment_kind: 'assignment' }], page: 1, page_size: 100, total: 4 },
    { items: [{ assessment_id: 12, assessment_kind: 'quiz' }, { assessment_id: 13, assessment_kind: 'assignment' }], page: 2, page_size: 100, total: 4 },
  ]
  const fetchMock = vi.fn()
    .mockResolvedValueOnce({ ok: true, json: async () => pages[0] })
    .mockResolvedValueOnce({ ok: true, json: async () => pages[1] })
  vi.stubGlobal('fetch', fetchMock)

  const { fetchCompletedQuizIds } = await import('./learnerData')
  await expect(fetchCompletedQuizIds(7, [10, 11, 12])).resolves.toEqual([10, 12])
  expect(fetchMock).toHaveBeenCalledTimes(2)
  expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
    '/api/me/attempts?course_id=7&status=graded&page=1&page_size=100',
    '/api/me/attempts?course_id=7&status=graded&page=2&page_size=100',
  ])
})
