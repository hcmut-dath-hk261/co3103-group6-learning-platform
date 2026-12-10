import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'

afterEach(() => {
  cleanup()
  localStorage.clear()
  vi.restoreAllMocks()
  vi.unstubAllEnvs()
  vi.resetModules()
})

async function renderAt(path: string) {
  const [{ default: LearnerScreens }, { Router }, { AuthProvider }] = await Promise.all([
    import('./LearnerScreens'), import('./router'), import('./auth'),
  ])
  window.history.replaceState(null, '', path)
  render(<Router><AuthProvider><LearnerScreens /></AuthProvider></Router>)
}

const emptyPage = { items: [], total: 0, page: 1, page_size: 1 }

test('the notification bell refreshes its unread count when the tab regains focus', async () => {
  vi.stubEnv('VITE_AUTH_API_MODE', 'mock')
  const interaction = await import('./services/interactionService')
  const fetchNotifications = vi.spyOn(interaction, 'fetchNotifications')
    .mockResolvedValueOnce(emptyPage)
    .mockResolvedValue({ ...emptyPage, total: 2 })

  await renderAt('/catalog')
  expect(await screen.findByRole('button', { name: 'Notifications' })).toBeInTheDocument()

  fireEvent(window, new Event('focus'))

  expect(await screen.findByRole('button', { name: 'Notifications, 2 unread' })).toBeInTheDocument()
  expect(fetchNotifications).toHaveBeenCalledWith(1, 1, true)
})

test('the bell stops refreshing after the page unmounts', async () => {
  vi.stubEnv('VITE_AUTH_API_MODE', 'mock')
  const interaction = await import('./services/interactionService')
  const fetchNotifications = vi.spyOn(interaction, 'fetchNotifications').mockResolvedValue(emptyPage)

  await renderAt('/catalog')
  await waitFor(() => expect(fetchNotifications).toHaveBeenCalledTimes(1))
  cleanup()

  fireEvent(window, new Event('focus'))
  expect(fetchNotifications).toHaveBeenCalledTimes(1)
})

test('a learner can report a lesson from the lesson page', async () => {
  vi.stubEnv('VITE_AUTH_API_MODE', 'mock')
  const learnerData = await import('./learnerData')
  const course = await learnerData.fetchCourse(1)
  await learnerData.enrolInCourse(course)
  const interaction = await import('./services/interactionService')
  const report = vi.spyOn(interaction, 'createContentReport').mockResolvedValue({
    id: 1, reporter_id: 1, target_type: 'lesson', target_id: 101, reason: 'Broken example',
    status: 'open', resolved_by_id: null, resolved_at: null, created_at: new Date().toISOString(),
  })

  await renderAt('/courses/1/lessons/101')
  await screen.findByRole('heading', { level: 1 })
  fireEvent.click(screen.getAllByRole('button', { name: 'Report' })[0])
  fireEvent.change(screen.getByLabelText('Why are you reporting this lesson?'), { target: { value: 'Broken example' } })
  fireEvent.click(screen.getByRole('button', { name: 'Submit report' }))

  await waitFor(() => expect(report).toHaveBeenCalledWith({ target_type: 'lesson', target_id: 101, reason: 'Broken example' }))
  expect(await screen.findByText('Report submitted for lesson.')).toBeInTheDocument()
})

test('a learner can report a course from the course page', async () => {
  vi.stubEnv('VITE_AUTH_API_MODE', 'mock')
  const interaction = await import('./services/interactionService')
  const report = vi.spyOn(interaction, 'createContentReport').mockResolvedValue({
    id: 2, reporter_id: 1, target_type: 'course', target_id: 1, reason: 'Misleading title',
    status: 'open', resolved_by_id: null, resolved_at: null, created_at: new Date().toISOString(),
  })

  await renderAt('/courses/1')
  fireEvent.click(await screen.findByRole('button', { name: 'Report' }))
  fireEvent.change(screen.getByLabelText('Why are you reporting this course?'), { target: { value: 'Misleading title' } })
  fireEvent.click(screen.getByRole('button', { name: 'Submit report' }))

  await waitFor(() => expect(report).toHaveBeenCalledWith({ target_type: 'course', target_id: 1, reason: 'Misleading title' }))
})
