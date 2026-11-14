import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'

afterEach(() => {
  cleanup()
  localStorage.clear()
  vi.unstubAllEnvs()
  vi.resetModules()
})

test('ignores replies that arrive after another discussion thread is opened', async () => {
  vi.stubEnv('VITE_AUTH_API_MODE', 'mock')
  const interaction = await import('../services/interactionService')
  const createdAt = new Date().toISOString()
  vi.spyOn(interaction, 'fetchLessonThreads').mockResolvedValue({
    items: [
      { id: 1, lesson_id: 101, author_id: 1, title: 'Thread A', body: 'A', is_hidden: false, created_at: createdAt, updated_at: createdAt },
      { id: 2, lesson_id: 101, author_id: 1, title: 'Thread B', body: 'B', is_hidden: false, created_at: createdAt, updated_at: createdAt },
    ], total: 2, page: 1, page_size: 100,
  })
  let resolveA!: (page: Awaited<ReturnType<typeof interaction.fetchThreadPosts>>) => void
  const postsA = new Promise<Awaited<ReturnType<typeof interaction.fetchThreadPosts>>>((resolve) => { resolveA = resolve })
  vi.spyOn(interaction, 'fetchThreadPosts').mockImplementation((threadId) => threadId === 1 ? postsA : Promise.resolve({
    items: [{ id: 22, thread_id: 2, author_id: 1, body: 'Reply B', is_hidden: false, created_at: createdAt, updated_at: createdAt }], total: 1, page: 1, page_size: 100,
  }))

  const { LessonDiscussion } = await import('./LessonDiscussion')
  render(<LessonDiscussion lessonId={101} />)
  fireEvent.click(await screen.findByRole('button', { name: /Thread A/ }))
  fireEvent.click(screen.getByRole('button', { name: /Thread B/ }))
  expect(await screen.findByText('Reply B')).toBeInTheDocument()
  resolveA({ items: [{ id: 11, thread_id: 1, author_id: 1, body: 'Reply A', is_hidden: false, created_at: createdAt, updated_at: createdAt }], total: 1, page: 1, page_size: 100 })
  await waitFor(() => expect(screen.queryByText('Reply A')).not.toBeInTheDocument())
  expect(screen.getByText('Reply B')).toBeInTheDocument()
})
