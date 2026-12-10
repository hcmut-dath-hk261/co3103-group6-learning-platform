import { ApiError, request, useMockAuth, type Learner } from './api'

export type Topic = { id: number; slug: string; name: string; description: string }
export type CourseTopic = { topic_id: number; slug: string; name: string; role: 'teaches' | 'requires'; weight: number }
export type Lesson = { id: number; chapter_id: number; position: number; title: string; summary: string; material_kinds: Array<'text' | 'video' | 'file'> }
export type Chapter = { id: number; course_id: number; position: number; title: string; lessons: Lesson[] }
export type Course = {
  id: number; slug: string; title: string; summary: string; level: 'beginner' | 'intermediate' | 'advanced'
  status: 'draft' | 'published' | 'unpublished'; instructor_id: number; instructor_name: string
  published_at: string | null; created_at: string; updated_at: string; topics: CourseTopic[]
}
export type CourseDetail = Course & { prerequisite_courses: Array<{ id: number; slug: string; title: string; level: Course['level']; topic_slugs: string[] }>; chapters: Chapter[] }
export type Material = { id: number; lesson_id: number; position: number; kind: 'text' | 'video' | 'file'; title: string; body: string | null; url: string | null; file_name?: string | null }
export type LessonDetail = Lesson & { course_id: number; materials: Material[]; prev_lesson_id: number | null; next_lesson_id: number | null }
export type Enrolment = {
  id: number; user_id: number; course_id: number; course: Course; status: 'active' | 'completed' | 'left'
  enrolled_at: string; completed_at: string | null; last_lesson_id: number | null; completed_lesson_ids: number[]; total_lessons: number
}
export type Option = { id: number; position: number; text: string }
export type Question = { id: number; assessment_id: number; position: number; kind: 'single_choice' | 'multiple_choice'; prompt: string; points: number; options: Option[]; topic_ids: number[] }
export type Assessment = {
  id: number; course_id: number; chapter_id: number | null; kind: 'quiz' | 'assignment'; title: string
  instructions: string; due_at: string | null; max_attempts: number | null; is_published: boolean
  questions: Question[]; created_at: string; updated_at: string
}
export type AssessmentSummary = Omit<Assessment, 'questions'>
export type AttemptAnswer = { question_id: number; selected_option_ids: number[]; is_correct: boolean | null; points_awarded: number | null; explanation: string | null }
export type Attempt = {
  id: number; assessment_id: number; user_id: number; status: 'in_progress' | 'submitted' | 'graded'
  started_at: string; submitted_at: string | null; score: number | null; max_score: number | null
  file_key: string | null; feedback: string | null; graded_by_id: number | null; graded_at: string | null; answers: AttemptAnswer[]
}
export type Recommendation = { rank: number; course_id: number; title: string; score: number; reason: string; reason_topic: { id: number; slug: string; name: string } }
export type RecommendationBatch = { batch_id: string; items: Recommendation[] }
export type TopicMastery = { topic_id: number; slug: string; name: string; mastery: number; answered_count?: number; correct_count?: number }
export type Page<T> = { items: T[]; page: number; page_size: number; total: number }

const sessionKey = 'co3103.auth.session'
function userId() { return Number((JSON.parse(localStorage.getItem(sessionKey) ?? 'null') as { user?: Learner } | null)?.user?.id ?? 0) }
const now = '2026-10-25T00:00:00Z'
const demoTopics: Topic[] = [
  { id: 1, slug: 'html-css', name: 'HTML & CSS', description: '' },
  { id: 2, slug: 'javascript-basics', name: 'JavaScript fundamentals', description: '' },
  { id: 3, slug: 'react-components', name: 'React components', description: '' },
  { id: 4, slug: 'python-basics', name: 'Python basics', description: '' },
  { id: 5, slug: 'sql-joins', name: 'SQL joins', description: '' },
]
const demoCourses: CourseDetail[] = [
  { id: 1, slug: 'html-css-foundations', title: 'HTML & CSS Foundations', summary: 'Build accessible pages with semantic HTML, modern CSS, and responsive layouts.', level: 'beginner', status: 'published', instructor_id: 1, instructor_name: 'Alex Morgan', published_at: now, created_at: now, updated_at: now, topics: [{ topic_id: 1, slug: 'html-css', name: 'HTML & CSS', role: 'teaches', weight: 1 }], prerequisite_courses: [], chapters: [{ id: 11, course_id: 1, position: 1, title: 'Start with the web', lessons: [{ id: 101, chapter_id: 11, position: 1, title: 'Your first web page', summary: 'Understand how HTML gives a page its structure.', material_kinds: ['text'] }, { id: 102, chapter_id: 11, position: 2, title: 'Style with CSS', summary: 'Connect a stylesheet and shape your first layout.', material_kinds: ['text'] }] }] },
  { id: 2, slug: 'javascript-foundations', title: 'JavaScript Foundations', summary: 'Learn variables, functions, loops, and arrays through practical examples.', level: 'beginner', status: 'published', instructor_id: 2, instructor_name: 'Sam Rivera', published_at: now, created_at: now, updated_at: now, topics: [{ topic_id: 2, slug: 'javascript-basics', name: 'JavaScript fundamentals', role: 'teaches', weight: 1 }, { topic_id: 1, slug: 'html-css', name: 'HTML & CSS', role: 'requires', weight: 1 }], prerequisite_courses: [], chapters: [{ id: 21, course_id: 2, position: 1, title: 'JavaScript essentials', lessons: [{ id: 201, chapter_id: 21, position: 1, title: 'Values and variables', summary: 'Store and use information in a program.', material_kinds: ['text'] }, { id: 202, chapter_id: 21, position: 2, title: 'Functions and decisions', summary: 'Use functions and conditionals to solve small problems.', material_kinds: ['text'] }] }] },
  { id: 3, slug: 'react-building-blocks', title: 'React Building Blocks', summary: 'Create reusable interfaces with components, props, and state.', level: 'intermediate', status: 'published', instructor_id: 1, instructor_name: 'Alex Morgan', published_at: now, created_at: now, updated_at: now, topics: [{ topic_id: 3, slug: 'react-components', name: 'React components', role: 'teaches', weight: 1 }, { topic_id: 2, slug: 'javascript-basics', name: 'JavaScript fundamentals', role: 'requires', weight: 1 }], prerequisite_courses: [], chapters: [{ id: 31, course_id: 3, position: 1, title: 'Think in components', lessons: [{ id: 301, chapter_id: 31, position: 1, title: 'Compose your first component', summary: 'Turn a UI idea into a small reusable component.', material_kinds: ['text'] }, { id: 302, chapter_id: 31, position: 2, title: 'State and interaction', summary: 'Make a component respond to user input.', material_kinds: ['text'] }] }] },
  { id: 4, slug: 'python-first-steps', title: 'Python: First Steps', summary: 'Write your first Python programs and build confidence with core concepts.', level: 'beginner', status: 'published', instructor_id: 3, instructor_name: 'Taylor Kim', published_at: now, created_at: now, updated_at: now, topics: [{ topic_id: 4, slug: 'python-basics', name: 'Python basics', role: 'teaches', weight: 1 }], prerequisite_courses: [], chapters: [{ id: 41, course_id: 4, position: 1, title: 'Getting started with Python', lessons: [{ id: 401, chapter_id: 41, position: 1, title: 'Run your first program', summary: 'Meet Python syntax and run a small script.', material_kinds: ['text'] }] }] },
  { id: 5, slug: 'sql-joins-in-depth', title: 'SQL Joins in Depth', summary: 'Combine related data and answer richer questions with SQL joins.', level: 'intermediate', status: 'published', instructor_id: 2, instructor_name: 'Sam Rivera', published_at: now, created_at: now, updated_at: now, topics: [{ topic_id: 5, slug: 'sql-joins', name: 'SQL joins', role: 'teaches', weight: 1 }], prerequisite_courses: [], chapters: [{ id: 51, course_id: 5, position: 1, title: 'Relational queries', lessons: [{ id: 501, chapter_id: 51, position: 1, title: 'Join related tables', summary: 'Use joins to connect records across tables.', material_kinds: ['text'] }] }] },
]
const demoAssessments: Record<number, Assessment> = {
  1: { id: 9001, course_id: 1, chapter_id: 11, kind: 'quiz', title: 'Web page foundations quiz', instructions: 'Check your understanding of semantic HTML and CSS.', due_at: null, max_attempts: null, is_published: true, created_at: now, updated_at: now, questions: [
    { id: 9101, assessment_id: 9001, position: 1, kind: 'single_choice', prompt: 'Which element is best for the main content of a page?', points: 1, options: [{ id: 9111, position: 1, text: '<main>' }, { id: 9112, position: 2, text: '<span>' }, { id: 9113, position: 3, text: '<small>' }], topic_ids: [1] },
    { id: 9102, assessment_id: 9001, position: 2, kind: 'single_choice', prompt: 'Where should you place page-wide CSS rules?', points: 1, options: [{ id: 9121, position: 1, text: 'In a stylesheet linked to the document' }, { id: 9122, position: 2, text: 'Inside every paragraph' }, { id: 9123, position: 3, text: 'In the page title' }], topic_ids: [1] },
  ] },
  2: { id: 9002, course_id: 2, chapter_id: 21, kind: 'quiz', title: 'JavaScript foundations quiz', instructions: 'Select the best answer for each question.', due_at: null, max_attempts: null, is_published: true, created_at: now, updated_at: now, questions: [
    { id: 9201, assessment_id: 9002, position: 1, kind: 'single_choice', prompt: 'Which keyword declares a block-scoped variable that can be reassigned?', points: 1, options: [{ id: 9211, position: 1, text: 'let' }, { id: 9212, position: 2, text: 'const' }, { id: 9213, position: 3, text: 'static' }], topic_ids: [2] },
    { id: 9202, assessment_id: 9002, position: 2, kind: 'single_choice', prompt: 'What does a function return when no return statement is provided?', points: 1, options: [{ id: 9221, position: 1, text: 'undefined' }, { id: 9222, position: 2, text: 'null' }, { id: 9223, position: 3, text: 'false' }], topic_ids: [2] },
  ] },
}
const correctAnswers: Record<number, { ids: number[]; explanation: string }> = {
  9101: { ids: [9111], explanation: 'The main element identifies the dominant content of the page.' },
  9102: { ids: [9121], explanation: 'A linked stylesheet keeps presentation separate and reusable.' },
  9201: { ids: [9211], explanation: 'let declares a block-scoped variable whose value can change.' },
  9202: { ids: [9221], explanation: 'A function without an explicit return evaluates to undefined.' },
}
const localKey = 'co3103.learner.local'
type LocalState = { enrolments: Enrolment[]; assessments: Record<number, number[]>; completed_assessment_ids: number[]; assignment_attempts: Record<number, Attempt> }
function readLocal(): LocalState {
  try { return { enrolments: [], assessments: {}, completed_assessment_ids: [], assignment_attempts: {}, ...(JSON.parse(localStorage.getItem(localKey) ?? '{}') as Partial<LocalState>) } }
  catch { return { enrolments: [], assessments: {}, completed_assessment_ids: [], assignment_attempts: {} } }
}
function saveLocal(state: LocalState) { localStorage.setItem(localKey, JSON.stringify(state)) }
function allLessons(course: CourseDetail) { return course.chapters.flatMap((chapter) => chapter.lessons) }
function demoEnrolment(course: CourseDetail, completed: number[] = [], lastLessonId?: number | null): Enrolment {
  const lessons = allLessons(course)
  return { id: 5000 + course.id, user_id: userId(), course_id: course.id, course, status: lessons.length > 0 && completed.length >= lessons.length ? 'completed' : 'active', enrolled_at: now, completed_at: null, last_lesson_id: lastLessonId ?? lessons.find((lesson) => !completed.includes(lesson.id))?.id ?? lessons[0]?.id ?? null, completed_lesson_ids: completed, total_lessons: lessons.length }
}
async function withFallback<T>(path: string, init: RequestInit, fallback: () => T | Promise<T>): Promise<T> {
  if (useMockAuth) return fallback()
  return request<T>(path, init)
}
export async function fetchTopics() {
  return withFallback<Topic[]>('/api/topics', {}, async () => demoTopics)
}
export async function fetchCatalog(query = '', topicSlugs: string[] = []) {
  const search = new URLSearchParams({ page: '1', page_size: '100', sort: 'title' })
  if (query.trim()) search.set('q', query.trim())
  const pages = await Promise.all((topicSlugs.length ? topicSlugs : ['']).map(async (topic) => {
    const params = new URLSearchParams(search)
    if (topic) params.set('topic', topic)
    return withFallback<Page<Course>>(`/api/courses?${params.toString()}`, {}, () => ({ items: demoCourses, page: 1, page_size: 100, total: demoCourses.length }))
  }))
  const coursesById = new Map<number, Course>()
  for (const course of pages.flatMap((page) => page.items)) coursesById.set(course.id, course)
  const searchTerm = query.trim().toLocaleLowerCase()
  return [...coursesById.values()].filter((course) => {
    const matchesQuery = !searchTerm || `${course.title} ${course.summary}`.toLocaleLowerCase().includes(searchTerm)
    const matchesTopics = !topicSlugs.length || topicSlugs.some((slug) => course.topics.some((topic) => topic.role === 'teaches' && topic.slug === slug))
    return matchesQuery && matchesTopics
  })
}
export async function fetchCourse(id: number): Promise<CourseDetail> {
  return withFallback<CourseDetail>(`/api/courses/${id}`, {}, () => {
    const course = demoCourses.find((item) => item.id === id)
    if (!course) throw new ApiError('Course not found.', 'not_found', undefined, 404)
    return course
  })
}
export async function fetchEnrolment(courseId: number): Promise<Enrolment | null> {
  if (useMockAuth) {
    return readLocal().enrolments.find((item) => item.course_id === courseId && item.status !== 'left') ?? null
  }
  try { return await request<Enrolment>(`/api/courses/${courseId}/enrolment`) } catch (cause) {
    if (cause instanceof ApiError && cause.status === 409 && cause.code === 'not_enrolled') return null
    throw cause
  }
}
export async function enrolInCourse(course: CourseDetail) {
  return withFallback<Enrolment>(`/api/courses/${course.id}/enrol`, { method: 'POST' }, () => {
    const state = readLocal()
    const existing = state.enrolments.find((item) => item.course_id === course.id)
    const enrolled = existing ? { ...existing, status: 'active' as const } : demoEnrolment(course)
    state.enrolments = [enrolled, ...state.enrolments.filter((item) => item.course_id !== course.id)]
    saveLocal(state)
    return enrolled
  })
}
export async function fetchMyEnrolments() {
  const [active, completed] = await Promise.all([
    withFallback<{ items: Enrolment[] }>('/api/me/enrolments?page=1&page_size=100&status=active', {}, () => ({ items: readLocal().enrolments.filter((item) => item.status === 'active') })),
    withFallback<{ items: Enrolment[] }>('/api/me/enrolments?page=1&page_size=100&status=completed', {}, () => ({ items: readLocal().enrolments.filter((item) => item.status === 'completed') })),
  ])
  return [...active.items, ...completed.items].sort((left, right) => Date.parse(right.enrolled_at) - Date.parse(left.enrolled_at))
}
export async function updateLastLesson(courseId: number, lessonId: number) {
  if (useMockAuth) {
    const state = readLocal()
    const local = state.enrolments.find((item) => item.course_id === courseId)
    if (local) { local.last_lesson_id = lessonId; saveLocal(state) }
    return
  }
  await request(`/api/courses/${courseId}/enrolment`, { method: 'PATCH', body: JSON.stringify({ last_lesson_id: lessonId }) })
}
export async function fetchLesson(course: CourseDetail, lessonId: number): Promise<LessonDetail> {
  const demo = allLessons(course)
  const index = Math.max(0, demo.findIndex((lesson) => lesson.id === lessonId))
  const lesson = demo[index] ?? demo[0]
  if (!lesson) throw new ApiError('Lesson not found.', 'not_found', undefined, 404)
  return withFallback<LessonDetail>(`/api/lessons/${lesson.id}`, {}, () => ({
    ...lesson, course_id: course.id, prev_lesson_id: demo[index - 1]?.id ?? null, next_lesson_id: demo[index + 1]?.id ?? null,
    materials: [{ id: lesson?.id ? lesson.id * 10 : 1, lesson_id: lesson?.id ?? lessonId, position: 1, kind: 'text', title: lesson?.title ?? 'Lesson notes', body: `${lesson?.summary ?? 'Explore the key idea.'}\n\nIn this lesson, you will see how the idea works, when to use it, and how to apply it in a small example. Read through each step, then continue when you are ready.\n\n\`const greeting = "Hello, learner!"\``, url: null }],
  }))
}
export async function completeLesson(lessonId: number, course: CourseDetail) {
  return withFallback<Enrolment>(`/api/lessons/${lessonId}/complete`, { method: 'POST' }, () => {
    const state = readLocal()
    const enrollment = state.enrolments.find((item) => item.course_id === course.id) ?? demoEnrolment(course)
    const completed = [...new Set([...enrollment.completed_lesson_ids, lessonId])]
    const lessons = allLessons(course)
    const next = lessons.find((lesson) => !completed.includes(lesson.id))
    const updated = { ...enrollment, completed_lesson_ids: completed, last_lesson_id: next?.id ?? lessonId, status: next ? 'active' as const : 'completed' as const, completed_at: next ? null : new Date().toISOString() }
    state.enrolments = [updated, ...state.enrolments.filter((item) => item.course_id !== course.id)]
    saveLocal(state)
    return updated
  })
}
function demoAssessment(courseId: number): Assessment {
  const course = demoCourses.find((item) => item.id === courseId)
  return demoAssessments[courseId] ?? { ...demoAssessments[2], id: 9000 + courseId, course_id: courseId, chapter_id: course?.chapters[0]?.id ?? null, questions: demoAssessments[2].questions.map((question) => ({ ...question, id: question.id + courseId * 10, assessment_id: 9000 + courseId, options: question.options.map((option) => ({ ...option, id: option.id + courseId * 10 })), topic_ids: [] })) }
}
function demoAssignment(courseId: number): Assessment {
  const course = demoCourses.find((item) => item.id === courseId)
  return { id: 9900 + courseId, course_id: courseId, chapter_id: course?.chapters[0]?.id ?? null, kind: 'assignment', title: 'Mini project submission', instructions: 'Upload one file with your solution. Your instructor will review it and leave a score and feedback.', due_at: null, max_attempts: null, is_published: true, created_at: now, updated_at: now, questions: [] }
}
export async function fetchAssessments(courseId: number): Promise<AssessmentSummary[]> {
  return withFallback<AssessmentSummary[]>(`/api/courses/${courseId}/assessments`, {}, () => [demoAssessment(courseId), demoAssignment(courseId)])
}
export async function fetchAssessment(id: number, courseId: number) {
  return withFallback<Assessment>(`/api/assessments/${id}`, {}, () => demoAssessment(courseId))
}
export async function fetchAssignmentAttempt(assessmentId: number, courseId: number): Promise<Attempt | null> {
  if (useMockAuth) return readLocal().assignment_attempts[assessmentId] ?? null
  const page = await request<Page<Attempt>>(`/api/me/attempts?course_id=${courseId}&page=1&page_size=100`)
  const attempt = page.items.find((item) => item.assessment_id === assessmentId)
  return attempt ? request<Attempt>(`/api/attempts/${attempt.id}`) : null
}
export async function startAssignmentAttempt(assessment: Assessment): Promise<Attempt> {
  if (!useMockAuth) {
    const attempt = await request<Omit<Attempt, 'answers'>>(`/api/assessments/${assessment.id}/attempts`, { method: 'POST' })
    return { ...attempt, answers: [] }
  }
  const existing = readLocal().assignment_attempts[assessment.id]
  if (existing) return existing
  const attempt: Attempt = { id: Date.now(), assessment_id: assessment.id, user_id: userId(), status: 'in_progress', started_at: new Date().toISOString(), submitted_at: null, score: null, max_score: null, file_key: null, feedback: null, graded_by_id: null, graded_at: null, answers: [] }
  const state = readLocal()
  state.assignment_attempts[assessment.id] = attempt
  saveLocal(state)
  return attempt
}
export async function uploadAssignmentFile(attemptId: number, file: File): Promise<Attempt> {
  if (!useMockAuth) {
    const form = new FormData()
    form.append('file', file)
    const updated = await request<Omit<Attempt, 'answers'>>(`/api/attempts/${attemptId}/file`, { method: 'POST', body: form })
    return { ...updated, answers: [] }
  }
  const state = readLocal()
  const entry = Object.entries(state.assignment_attempts).find(([, attempt]) => attempt.id === attemptId)
  if (!entry) throw new ApiError('Assignment attempt not found.', 'not_found', undefined, 404)
  const [assessmentId, attempt] = entry
  const updated = { ...attempt, file_key: `mock-uploads/${attemptId}/${file.name}` }
  state.assignment_attempts[Number(assessmentId)] = updated
  saveLocal(state)
  return updated
}
// Tải file của học liệu dạng file. Route cần token nên không dùng thẻ <a href> trực tiếp được.
export async function downloadMaterialFile(material: Material): Promise<void> {
  if (useMockAuth) throw new ApiError('File downloads need the live API.', 'not_available', undefined, 501)
  const token = (JSON.parse(localStorage.getItem(sessionKey) ?? 'null') as { access_token?: string } | null)?.access_token
  const response = await fetch(`/api/materials/${material.id}/file`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
  if (!response.ok) {
    const payload = (await response.json().catch(() => ({}))) as { error?: { code?: string; message?: string } }
    throw new ApiError(payload.error?.message ?? `The server returned an error (${response.status}).`, payload.error?.code ?? 'request_failed', undefined, response.status)
  }
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = material.file_name ?? material.title
  document.body.append(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export async function submitAssignmentAttempt(attemptId: number): Promise<Attempt> {
  if (!useMockAuth) return request<Attempt>(`/api/attempts/${attemptId}/submit`, { method: 'POST' })
  const state = readLocal()
  const entry = Object.entries(state.assignment_attempts).find(([, attempt]) => attempt.id === attemptId)
  if (!entry) throw new ApiError('Assignment attempt not found.', 'not_found', undefined, 404)
  const [assessmentId, attempt] = entry
  if (!attempt.file_key) throw new ApiError('Choose a file before submitting.', 'file_required', undefined, 422)
  const updated: Attempt = { ...attempt, status: 'submitted', submitted_at: new Date().toISOString() }
  state.assignment_attempts[Number(assessmentId)] = updated
  saveLocal(state)
  return updated
}
export async function simulateAssignmentGrade(assessmentId: number): Promise<Attempt> {
  if (!useMockAuth) throw new ApiError('Mock grading is only available in demo mode.', 'not_available')
  const state = readLocal()
  const attempt = state.assignment_attempts[assessmentId]
  if (!attempt || attempt.status !== 'submitted') throw new ApiError('Submit the assignment before grading it.', 'invalid_status', undefined, 409)
  const updated: Attempt = { ...attempt, status: 'graded', score: 8.5, max_score: 10, feedback: 'Good structure and a clear solution. Add a few edge case checks and explain the choices in your README.', graded_by_id: 3, graded_at: new Date().toISOString() }
  state.assignment_attempts[assessmentId] = updated
  saveLocal(state)
  return updated
}
export async function startAttempt(assessment: Assessment) {
  return withFallback<{ id: number; assessment_id: number; user_id: number; status: 'in_progress'; started_at: string }>(`/api/assessments/${assessment.id}/attempts`, { method: 'POST' }, () => ({ id: Date.now(), assessment_id: assessment.id, user_id: userId(), status: 'in_progress', started_at: new Date().toISOString() }))
}
export async function fetchInProgressAttempt(assessmentId: number): Promise<Attempt | null> {
  if (useMockAuth) return null
  const page = await request<{ items: Array<{ id: number; status: Attempt['status'] }> }>(`/api/assessments/${assessmentId}/attempts?page=1&page_size=100`)
  const inProgress = page.items.find((item) => item.status === 'in_progress')
  return inProgress ? request<Attempt>(`/api/attempts/${inProgress.id}`) : null
}
export async function fetchCompletedQuizIds(courseId: number, quizIds: number[]): Promise<number[]> {
  if (useMockAuth) {
    const completed = new Set(readLocal().completed_assessment_ids)
    return quizIds.filter((id) => completed.has(id))
  }

  const completed = new Set<number>()
  let page = 1
  let total = Number.POSITIVE_INFINITY
  let rowsRead = 0
  while (rowsRead < total) {
    const result = await request<Page<{
      assessment_id: number
      assessment_kind: Assessment['kind']
    }>>(`/api/me/attempts?course_id=${courseId}&status=graded&page=${page}&page_size=100`)
    total = result.total
    rowsRead += result.items.length
    for (const attempt of result.items) {
      if (attempt.assessment_kind === 'quiz') completed.add(attempt.assessment_id)
    }
    if (result.items.length === 0) break
    page += 1
  }
  return quizIds.filter((id) => completed.has(id))
}
export async function saveAttemptAnswers(attemptId: number, selected: Record<number, number[]>) {
  if (useMockAuth) return
  await request<Attempt>(`/api/attempts/${attemptId}`, { method: 'PATCH', body: JSON.stringify({ answer_ids: Object.values(selected).flat() }) })
}
export async function submitAttempt(attemptId: number, assessment: Assessment, selected: Record<number, number[]>): Promise<Attempt> {
  if (!useMockAuth) {
    await request<Attempt>(`/api/attempts/${attemptId}`, { method: 'PATCH', body: JSON.stringify({ answer_ids: Object.values(selected).flat() }) })
    return request<Attempt>(`/api/attempts/${attemptId}/submit`, { method: 'POST' })
  }
  const answers: AttemptAnswer[] = assessment.questions.map((question) => {
    const selectedIds = selected[question.id] ?? []
    const correct = correctAnswers[question.id] ?? { ids: [question.options[0]?.id], explanation: 'Review the lesson concept and try again.' }
    const isCorrect = [...selectedIds].sort().join(',') === [...correct.ids].sort().join(',')
    return { question_id: question.id, selected_option_ids: selectedIds, is_correct: isCorrect, points_awarded: isCorrect ? question.points : 0, explanation: correct.explanation }
  })
  const score = answers.reduce((sum, answer) => sum + (answer.points_awarded ?? 0), 0)
  const maxScore = assessment.questions.reduce((sum, question) => sum + question.points, 0)
  const local = readLocal()
  local.completed_assessment_ids = [...new Set([...local.completed_assessment_ids, assessment.id])]
  saveLocal(local)
  return { id: attemptId, assessment_id: assessment.id, user_id: userId(), status: 'graded', started_at: now, submitted_at: new Date().toISOString(), score, max_score: maxScore, file_key: null, feedback: null, graded_by_id: null, graded_at: null, answers }
}
export async function fetchRecommendations(): Promise<RecommendationBatch> {
  return withFallback<RecommendationBatch>('/api/me/recommendations', { method: 'POST' }, () => ({ batch_id: 'demo-dashboard-batch', items: demoCourses.slice(2, 5).map((course, index) => ({ rank: index + 1, course_id: course.id, title: course.title, score: Number((0.82 - index * 0.14).toFixed(2)), reason: `Recommended because it will help you build your ${course.topics.find((topic) => topic.role === 'teaches')?.name ?? 'programming'} skills.`, reason_topic: { id: course.topics[0].topic_id, slug: course.topics[0].slug, name: course.topics[0].name } })) }))
}

export async function fetchMyMastery(useDemoData = useMockAuth): Promise<TopicMastery[]> {
  const demoMastery: TopicMastery[] = demoTopics.map((topic, index) => ({
    topic_id: topic.id,
    slug: topic.slug,
    name: topic.name,
    mastery: [0.24, 0.38, 0.51, 0.67, 0.82][index % 5],
    answered_count: 3,
    correct_count: [1, 2, 2, 3, 3][index % 5],
  }))
  if (useDemoData) return demoMastery

  const response: unknown = await request<unknown>('/api/me/mastery?page=1&page_size=100')
  const records = Array.isArray(response)
    ? response
    : response && typeof response === 'object' && 'items' in response && Array.isArray(response.items)
      ? response.items
      : response && typeof response === 'object' && 'masteries' in response && Array.isArray(response.masteries)
        ? response.masteries
        : []
  return records.flatMap((record): TopicMastery[] => {
    if (!record || typeof record !== 'object') return []
    const row = record as Record<string, unknown>
    const nestedTopic = row.topic && typeof row.topic === 'object' ? row.topic as Record<string, unknown> : {}
    const topicId = Number(nestedTopic.id ?? row.topic_id ?? row.id)
    const mastery = Number(row.mastery ?? row.mastery_score)
    const name = nestedTopic.name ?? row.topic_name ?? row.name
    const slug = nestedTopic.slug ?? row.topic_slug ?? row.slug
    if (!Number.isFinite(topicId) || !Number.isFinite(mastery) || typeof name !== 'string') return []
    return [{
      topic_id: topicId,
      slug: typeof slug === 'string' ? slug : String(topicId),
      name,
      mastery,
      answered_count: Number(row.answered_count ?? 0),
      correct_count: Number(row.correct_count ?? 0),
    }]
  })
}
