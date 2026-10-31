import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { courseService } from './courseService'

type Call = { url: string; method: string; body: unknown; auth: string | null }

// Giả lập server theo bảng đường dẫn; mỗi lời gọi được ghi lại để kiểm tra method, body và token.
function stubServer(routes: Record<string, unknown>) {
  const calls: Call[] = []
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit = {}) => {
    const method = init.method ?? 'GET'
    const headers = new Headers(init.headers)
    calls.push({ url, method, body: init.body ? JSON.parse(String(init.body)) : undefined, auth: headers.get('Authorization') })
    const key = `${method} ${url}`
    const payload = key in routes ? routes[key] : {}
    return { ok: true, status: 200, json: async () => (typeof payload === 'function' ? payload() : payload) }
  }))
  return calls
}

const question = {
  id: 7,
  assessment_id: 5,
  position: 1,
  kind: 'single_choice',
  prompt: 'What does print do?',
  options: [
    { id: 1, position: 1, text: 'Shows text', is_correct: true },
    { id: 2, position: 2, text: 'Reads a file', is_correct: false },
  ],
  topic_ids: [3],
}

beforeEach(() => {
  localStorage.setItem('co3103.auth.session', JSON.stringify({ access_token: 'jwt-instructor' }))
})

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

test('creates the course on the server with the instructor token', async () => {
  const calls = stubServer({ 'POST /api/courses': { id: 42, chapters: [] } })
  const created = await courseService.createCourse({ slug: 'python-101', title: 'Python 101', summary: '', level: 'beginner', topics: [] })
  expect(created.id).toBe(42)
  expect(calls).toEqual([expect.objectContaining({ url: '/api/courses', method: 'POST', auth: 'Bearer jwt-instructor' })])
})

test('reports the server message when a course cannot be published', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => ({
    ok: false,
    status: 409,
    json: async () => ({ error: { code: 'empty_course', message: 'Add a lesson with material first.' } }),
  })))
  await expect(courseService.publishCourse(42)).resolves.toEqual({ success: false, error: 'Add a lesson with material first.' })
})

test('saves lesson text and video as two materials at the next free positions', async () => {
  const calls = stubServer({
    'GET /api/lessons/9': { id: 9, title: 'Variables', materials: [] },
    'POST /api/lessons/9/materials': () => ({ id: 1, position: 1, kind: 'text' }),
  })
  await courseService.saveLesson(9, 'Variables', 'A variable names a value.', 'https://example.com/v')
  const posts = calls.filter((c) => c.method === 'POST').map((c) => c.body)
  expect(posts).toEqual([
    expect.objectContaining({ kind: 'text', position: 1, body: 'A variable names a value.', url: null }),
    expect.objectContaining({ kind: 'video', position: 2, body: null, url: 'https://example.com/v' }),
  ])
})

test('saves a new quiz as an assessment, posts its questions and publishes it', async () => {
  const calls = stubServer({
    'POST /api/courses/42/assessments': { id: 5 },
    'GET /api/assessments/5': { id: 5, course_id: 42, kind: 'quiz', title: 'Quiz', instructions: '', is_published: false, questions: [] },
  })
  await courseService.saveCourseQuiz({
    id: 0,
    course_id: 42,
    title: 'Quiz',
    instructions: '',
    is_published: false,
    questions: [{ id: -1, quiz_id: 0, position: 1, kind: 'single_choice', prompt: 'What does print do?', topic_id: 3, options: [{ text: 'Shows text', is_correct: true }, { text: 'Reads a file', is_correct: false }] }],
  })
  const writes = calls.filter((c) => c.method !== 'GET').map((c) => `${c.method} ${c.url}`)
  expect(writes).toEqual(['POST /api/courses/42/assessments', 'POST /api/assessments/5/questions', 'PATCH /api/assessments/5'])
  expect(calls.find((c) => c.url === '/api/assessments/5/questions')?.body).toMatchObject({ position: 1, topic_ids: [3] })
  expect(calls.every((c) => c.auth === 'Bearer jwt-instructor')).toBe(true)
})

test('leaves unchanged questions alone and deletes removed ones', async () => {
  const removed = { ...question, id: 8, position: 2 }
  const calls = stubServer({
    'GET /api/assessments/5': { id: 5, course_id: 42, kind: 'quiz', title: 'Quiz', instructions: '', is_published: true, questions: [question, removed] },
  })
  await courseService.saveCourseQuiz({
    id: 5,
    course_id: 42,
    title: 'Quiz',
    instructions: '',
    is_published: true,
    questions: [{ id: 7, quiz_id: 5, position: 1, kind: 'single_choice', prompt: 'What does print do?', topic_id: 3, options: [{ text: 'Shows text', is_correct: true }, { text: 'Reads a file', is_correct: false }] }],
  })
  const writes = calls.filter((c) => c.method !== 'GET').map((c) => `${c.method} ${c.url}`)
  expect(writes).toEqual(['PATCH /api/assessments/5', 'DELETE /api/questions/8'])
})
