import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'

afterEach(() => {
  cleanup()
  localStorage.clear()
  vi.unstubAllEnvs()
  vi.resetModules()
})

test('quiz result returns to the saved lesson position', async () => {
  vi.stubEnv('VITE_AUTH_API_MODE', 'mock')
  const learnerData = await import('./learnerData')
  const course = await learnerData.fetchCourse(1)
  await learnerData.enrolInCourse(course)
  await learnerData.updateLastLesson(course.id, 102)

  const [{ default: LearnerScreens }, { Router }, { AuthProvider }] = await Promise.all([
    import('./LearnerScreens'),
    import('./router'),
    import('./auth'),
  ])
  window.history.replaceState(null, '', '/courses/1/quiz/9001')
  render(<Router><AuthProvider><LearnerScreens /></AuthProvider></Router>)

  expect(await screen.findByText('Which element is best for the main content of a page?')).toBeInTheDocument()
  fireEvent.click(screen.getAllByRole('radio')[0])
  fireEvent.click(screen.getByRole('button', { name: 'Question 2, unanswered' }))
  fireEvent.click(screen.getAllByRole('radio')[0])
  fireEvent.click(screen.getByRole('button', { name: 'Submit quiz' }))

  expect(await screen.findByRole('heading', { name: 'Review your answers' })).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Back to course' }))

  await waitFor(() => expect(window.location.pathname).toBe('/courses/1/lessons/102'))
  expect(await screen.findByRole('heading', { level: 1, name: 'Style with CSS' })).toBeInTheDocument()
})
