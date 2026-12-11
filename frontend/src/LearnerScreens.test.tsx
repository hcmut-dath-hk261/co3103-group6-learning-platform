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

test('reuses the open assignment attempt after a file upload fails', async () => {
  vi.stubEnv('VITE_AUTH_API_MODE', 'mock')
  const learnerData = await import('./learnerData')
  const attempt = {
    id: 123, assessment_id: 9901, user_id: 1, status: 'in_progress' as const,
    started_at: new Date().toISOString(), submitted_at: null, score: null, max_score: null,
    file_key: null, feedback: null, graded_by_id: null, graded_at: null, answers: [],
  }
  vi.spyOn(learnerData, 'fetchAssessment').mockResolvedValue({
    id: 9901, course_id: 1, chapter_id: 1, kind: 'assignment', title: 'Assignment', instructions: '',
    due_at: null, max_attempts: null, is_published: true, created_at: new Date().toISOString(), updated_at: new Date().toISOString(), questions: [],
  })
  vi.spyOn(learnerData, 'fetchAssignmentAttempt').mockResolvedValue(null)
  const start = vi.spyOn(learnerData, 'startAssignmentAttempt').mockResolvedValue(attempt)
  const upload = vi.spyOn(learnerData, 'uploadAssignmentFile')
    .mockRejectedValueOnce(new Error('File exceeds 20 MB'))
    .mockResolvedValueOnce({ ...attempt, file_key: 'assignments/answer.zip' })
  vi.spyOn(learnerData, 'submitAssignmentAttempt').mockResolvedValue({ ...attempt, status: 'submitted', file_key: 'assignments/answer.zip', submitted_at: new Date().toISOString() })

  const [{ default: LearnerScreens }, { Router }, { AuthProvider }] = await Promise.all([
    import('./LearnerScreens'), import('./router'), import('./auth'),
  ])
  window.history.replaceState(null, '', '/courses/1/assignments/9901')
  render(<Router><AuthProvider><LearnerScreens /></AuthProvider></Router>)

  const firstFile = new File(['large'], 'large.zip')
  fireEvent.change(await screen.findByLabelText('Choose a file'), { target: { files: [firstFile] } })
  fireEvent.click(screen.getByRole('button', { name: 'Submit assignment' }))
  expect(await screen.findByText('File exceeds 20 MB')).toBeInTheDocument()
  expect(screen.getByText(/Attempt started/)).toBeInTheDocument()

  fireEvent.change(screen.getByLabelText('Choose a file'), { target: { files: [new File(['small'], 'small.zip')] } })
  fireEvent.click(screen.getByRole('button', { name: 'Submit assignment' }))
  expect(await screen.findByText(/Submitted · Awaiting grading/)).toBeInTheDocument()
  expect(start).toHaveBeenCalledTimes(1)
  expect(upload).toHaveBeenCalledTimes(2)
  expect(upload.mock.calls[1][0]).toBe(attempt.id)
})

test('lesson page offers a download for a file material', async () => {
  vi.stubEnv('VITE_AUTH_API_MODE', 'mock')
  const learnerData = await import('./learnerData')
  const course = await learnerData.fetchCourse(1)
  await learnerData.enrolInCourse(course)
  const lesson = await learnerData.fetchLesson(course, 101)
  const material = { id: 77, lesson_id: 101, position: 2, kind: 'file' as const, title: 'Slides', body: null, url: null, file_name: 'week1-slides.pdf' }
  vi.spyOn(learnerData, 'fetchLesson').mockResolvedValue({ ...lesson, materials: [material] })
  const download = vi.spyOn(learnerData, 'downloadMaterialFile').mockResolvedValue()

  const [{ default: LearnerScreens }, { Router }, { AuthProvider }] = await Promise.all([
    import('./LearnerScreens'), import('./router'), import('./auth'),
  ])
  window.history.replaceState(null, '', '/courses/1/lessons/101')
  render(<Router><AuthProvider><LearnerScreens /></AuthProvider></Router>)

  expect(await screen.findByText('week1-slides.pdf')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Download file' }))
  await waitFor(() => expect(download).toHaveBeenCalledWith(material))
})

test('lesson page lists published assignments next to quizzes', async () => {
  vi.stubEnv('VITE_AUTH_API_MODE', 'mock')
  const learnerData = await import('./learnerData')
  const course = await learnerData.fetchCourse(1)
  await learnerData.enrolInCourse(course)
  const base = { course_id: 1, chapter_id: null, instructions: '', due_at: null, max_attempts: null, created_at: new Date().toISOString(), updated_at: new Date().toISOString() }
  vi.spyOn(learnerData, 'fetchAssessments').mockResolvedValue([
    { ...base, id: 9001, kind: 'quiz', title: 'Chapter quiz', is_published: true },
    { ...base, id: 9901, kind: 'assignment', title: 'Build a page', is_published: true },
    { ...base, id: 9902, kind: 'assignment', title: 'Draft assignment', is_published: false },
  ])
  const completed = vi.spyOn(learnerData, 'fetchCompletedQuizIds').mockResolvedValue([])

  const [{ default: LearnerScreens }, { Router }, { AuthProvider }] = await Promise.all([
    import('./LearnerScreens'), import('./router'), import('./auth'),
  ])
  window.history.replaceState(null, '', '/courses/1/lessons/101')
  render(<Router><AuthProvider><LearnerScreens /></AuthProvider></Router>)

  expect(await screen.findByText('Build a page')).toBeInTheDocument()
  expect(screen.getByText('Chapter quiz')).toBeInTheDocument()
  expect(screen.queryByText('Draft assignment')).not.toBeInTheDocument()
  expect(screen.queryByText('No published assignments in this course yet.')).not.toBeInTheDocument()
  expect(screen.getByRole('link', { name: /Build a page/ })).toHaveAttribute('href', '/courses/1/assignments/9901')
  await waitFor(() => expect(completed).toHaveBeenCalledWith(1, [9001]))
})

test('downloadMaterialFile sends the token and saves the file under its name', async () => {
  localStorage.setItem('co3103.auth.session', JSON.stringify({ access_token: 'tok', user: { id: 1 } }))
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, blob: async () => new Blob(['%PDF']) })
  vi.stubGlobal('fetch', fetchMock)
  const createObjectURL = vi.fn(() => 'blob:material')
  vi.stubGlobal('URL', Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() }))
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  const { downloadMaterialFile } = await import('./learnerData')

  await downloadMaterialFile({ id: 5, lesson_id: 1, position: 1, kind: 'file', title: 'Slides', body: null, url: null, file_name: 'slides.pdf' })

  expect(fetchMock).toHaveBeenCalledWith('/api/materials/5/file', { headers: { Authorization: 'Bearer tok' } })
  expect(click).toHaveBeenCalledTimes(1)
  expect((click.mock.contexts[0] as HTMLAnchorElement).download).toBe('slides.pdf')
  click.mockRestore()
  vi.unstubAllGlobals()
})

test('downloadMaterialFile reports the API error message', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 404, json: async () => ({ error: { code: 'not_found', message: 'Material not found' } }) }))
  const { downloadMaterialFile } = await import('./learnerData')
  await expect(downloadMaterialFile({ id: 9, lesson_id: 1, position: 1, kind: 'file', title: 'x', body: null, url: null, file_name: 'x.pdf' })).rejects.toThrow('Material not found')
  vi.unstubAllGlobals()
})
