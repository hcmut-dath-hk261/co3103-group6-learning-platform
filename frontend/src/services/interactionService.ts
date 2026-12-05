import { request, useMockAuth } from '../api'
import type { Page } from '../learnerData'

export type Notification = {
  id: number
  user_id: number
  kind: 'new_content' | 'deadline' | 'result' | 'reply' | 'report_resolved'
  title: string
  body: string
  link: string | null
  read_at: string | null
  created_at: string
}

export type ReportTarget = 'thread' | 'post' | 'lesson' | 'course'
export type ContentReport = {
  id: number
  reporter_id: number
  target_type: ReportTarget
  target_id: number
  reason: string
  status: 'open' | 'dismissed' | 'actioned'
  resolved_by_id: number | null
  resolved_at: string | null
  created_at: string
}
export type Thread = { id: number; lesson_id: number; author_id: number; title: string; body: string; is_hidden: boolean; created_at: string; updated_at: string; author_name?: string }
export type DiscussionPost = { id: number; thread_id: number; author_id: number; body: string; is_hidden: boolean; created_at: string; updated_at: string; author_name?: string }
type MockThread = Thread & { posts: DiscussionPost[] }

const NOTIFICATIONS_KEY = 'co3103.mock.notifications'
const REPORTS_KEY = 'co3103.mock.content-reports'
const THREADS_KEY = 'co3103.mock.threads'
const sampleNotifications: Notification[] = [
  { id: 3, user_id: 1, kind: 'deadline', title: 'Quiz due soon', body: 'Submit your answers before the deadline.', link: '/courses/1/quiz/9001', read_at: null, created_at: new Date(Date.now() - 15 * 60_000).toISOString() },
  { id: 2, user_id: 1, kind: 'new_content', title: 'New lesson added', body: 'A new lesson is ready in HTML & CSS Foundations.', link: '/courses/1/lessons/101', read_at: null, created_at: new Date(Date.now() - 3 * 60 * 60_000).toISOString() },
  { id: 1, user_id: 1, kind: 'reply', title: 'New reply to your question', body: 'A learner replied to a discussion in JavaScript Foundations.', link: '/courses/2/lessons/201', read_at: null, created_at: new Date(Date.now() - 24 * 60 * 60_000).toISOString() },
]

function readList<T>(key: string, fallback: T[]): T[] {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(key) ?? 'null')
    return Array.isArray(parsed) ? parsed as T[] : fallback
  } catch {
    return fallback
  }
}

function mockNotifications() {
  return readList(NOTIFICATIONS_KEY, sampleNotifications)
}

export async function fetchNotifications(page = 1, pageSize = 20, unread?: boolean): Promise<Page<Notification>> {
  if (!useMockAuth) {
    const query = new URLSearchParams({ page: String(page), page_size: String(pageSize) })
    if (unread !== undefined) query.set('unread', String(unread))
    return request<Page<Notification>>(`/api/me/notifications?${query}`)
  }
  const items = mockNotifications().filter((item) => unread === undefined || (unread ? item.read_at === null : item.read_at !== null))
  const offset = (page - 1) * pageSize
  return { items: items.slice(offset, offset + pageSize), total: items.length, page, page_size: pageSize }
}

export async function markNotificationRead(id: number): Promise<Notification> {
  if (!useMockAuth) return request<Notification>(`/api/notifications/${id}/read`, { method: 'POST' })
  const items = mockNotifications()
  const index = items.findIndex((item) => item.id === id)
  if (index < 0) throw new Error('Notification not found.')
  const notification = { ...items[index], read_at: items[index].read_at ?? new Date().toISOString() }
  items[index] = notification
  localStorage.setItem(NOTIFICATIONS_KEY, JSON.stringify(items))
  return notification
}

export async function createContentReport(input: { target_type: ReportTarget; target_id: number; reason: string }): Promise<ContentReport> {
  if (!useMockAuth) return request<ContentReport>('/api/content-reports', { method: 'POST', body: JSON.stringify(input) })
  const reports = readList<ContentReport>(REPORTS_KEY, [])
  if (reports.some((report) => report.target_type === input.target_type && report.target_id === input.target_id && report.status === 'open')) {
    throw new Error('You already have an open report on this content.')
  }
  const report: ContentReport = {
    ...input,
    id: reports.reduce((maxId, item) => Math.max(maxId, item.id), 0) + 1,
    reporter_id: 1,
    status: 'open',
    resolved_by_id: null,
    resolved_at: null,
    created_at: new Date().toISOString(),
  }
  localStorage.setItem(REPORTS_KEY, JSON.stringify([...reports, report]))
  return report
}

function mockThreadsForLesson(lessonId: number): MockThread[] {
  const threads = readList<MockThread>(THREADS_KEY, [])
  const existing = threads.filter((thread) => thread.lesson_id === lessonId)
  if (existing.length) return existing.sort((left, right) => left.id - right.id)
  const timestamp = new Date(Date.now() - 2 * 60 * 60_000).toISOString()
  const seeded: MockThread = {
    id: 70_000 + lessonId,
    lesson_id: lessonId,
    author_id: 2,
    author_name: 'Jordan Lee',
    title: 'How should I practice this concept?',
    body: 'I tried the example, but I’m not sure how to adapt it to a small project.',
    is_hidden: false,
    created_at: timestamp,
    updated_at: timestamp,
    posts: [
      { id: 80_000 + lessonId, thread_id: 70_000 + lessonId, author_id: 3, author_name: 'Sam Rivera', body: 'Start by changing one input and tracing how the output changes.', is_hidden: false, created_at: timestamp, updated_at: timestamp },
      { id: 81_000 + lessonId, thread_id: 70_000 + lessonId, author_id: 2, author_name: 'Jordan Lee', body: 'That helped, thank you!', is_hidden: false, created_at: new Date(Date.now() - 60 * 60_000).toISOString(), updated_at: timestamp },
    ],
  }
  localStorage.setItem(THREADS_KEY, JSON.stringify([...threads, seeded]))
  return [seeded]
}

export async function fetchLessonThreads(lessonId: number, pageNumber = 1, pageSize = 10): Promise<Page<Thread>> {
  if (!useMockAuth) {
    const page = await request<Page<Thread>>(`/api/lessons/${lessonId}/threads?page=${pageNumber}&page_size=${pageSize}`)
    return { ...page, items: page.items.filter((thread) => !thread.is_hidden) }
  }
  const items = mockThreadsForLesson(lessonId).filter((thread) => !thread.is_hidden)
  const offset = (pageNumber - 1) * pageSize
  return { items: items.slice(offset, offset + pageSize), total: items.length, page: pageNumber, page_size: pageSize }
}

export async function fetchThreadPosts(threadId: number, pageNumber = 1, pageSize = 10): Promise<Page<DiscussionPost>> {
  if (!useMockAuth) {
    const page = await request<Page<DiscussionPost>>(`/api/threads/${threadId}/posts?page=${pageNumber}&page_size=${pageSize}`)
    return { ...page, items: page.items.filter((post) => !post.is_hidden) }
  }
  const threads = readList<MockThread>(THREADS_KEY, [])
  const thread = threads.find((item) => item.id === threadId)
  const items = (thread?.posts ?? []).filter((post) => !post.is_hidden).sort((left, right) => left.id - right.id)
  const offset = (pageNumber - 1) * pageSize
  return { items: items.slice(offset, offset + pageSize), total: items.length, page: pageNumber, page_size: pageSize }
}

export async function createLessonThread(lessonId: number, input: { title: string; body: string }): Promise<Thread> {
  if (!useMockAuth) return request<Thread>(`/api/lessons/${lessonId}/threads`, { method: 'POST', body: JSON.stringify(input) })
  mockThreadsForLesson(lessonId)
  const all = readList<MockThread>(THREADS_KEY, [])
  const timestamp = new Date().toISOString()
  const thread: MockThread = { id: Date.now(), lesson_id: lessonId, author_id: 1, author_name: 'You', ...input, is_hidden: false, created_at: timestamp, updated_at: timestamp, posts: [] }
  localStorage.setItem(THREADS_KEY, JSON.stringify([...all, thread]))
  return thread
}

export async function createThreadPost(threadId: number, body: string): Promise<DiscussionPost> {
  if (!useMockAuth) return request<DiscussionPost>(`/api/threads/${threadId}/posts`, { method: 'POST', body: JSON.stringify({ body }) })
  const threads = readList<MockThread>(THREADS_KEY, [])
  const thread = threads.find((item) => item.id === threadId)
  if (!thread) throw new Error('Thread not found.')
  const timestamp = new Date().toISOString()
  const post: DiscussionPost = { id: Date.now(), thread_id: threadId, author_id: 1, author_name: 'You', body, is_hidden: false, created_at: timestamp, updated_at: timestamp }
  thread.posts.push(post)
  thread.updated_at = timestamp
  localStorage.setItem(THREADS_KEY, JSON.stringify(threads))
  return post
}
