import { useEffect, useRef, useState, type FormEvent } from 'react'
import { createLessonThread, createThreadPost, fetchLessonThreads, fetchThreadPosts, type DiscussionPost, type Thread } from '../services/interactionService'
import { useMockAuth } from '../api'
import { ContentReportAction } from './ContentReportAction'
import styles from './LessonDiscussion.module.css'

function stamp(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

export function LessonDiscussion({ lessonId, allowQuestions = true }: { lessonId: number; allowQuestions?: boolean }) {
  const [threads, setThreads] = useState<Thread[]>([])
  const [posts, setPosts] = useState<DiscussionPost[]>([])
  const [openThreadId, setOpenThreadId] = useState<number | null>(null)
  const openThreadIdRef = useRef<number | null>(null)
  const [threadTotal, setThreadTotal] = useState(0)
  const [threadPage, setThreadPage] = useState(1)
  const [postTotal, setPostTotal] = useState(0)
  const [postPage, setPostPage] = useState(1)
  const [loadingMore, setLoadingMore] = useState(false)
  const [loading, setLoading] = useState(true)
  const [loadingPosts, setLoadingPosts] = useState(false)
  const [showQuestionForm, setShowQuestionForm] = useState(false)
  const [questionTitle, setQuestionTitle] = useState('')
  const [questionBody, setQuestionBody] = useState('')
  const [reply, setReply] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    setThreads([])
    setOpenThreadId(null)
    openThreadIdRef.current = null
    fetchLessonThreads(lessonId).then((page) => { if (active) { setThreads(page.items); setThreadTotal(page.total); setThreadPage(page.page) } })
      .catch((cause: unknown) => { if (active) setError(cause instanceof Error ? cause.message : 'Could not load lesson discussions.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [lessonId])

  async function openThread(threadId: number) {
    if (openThreadIdRef.current === threadId) { openThreadIdRef.current = null; setOpenThreadId(null); return }
    openThreadIdRef.current = threadId
    setOpenThreadId(threadId)
    setPosts([])
    setPostTotal(0)
    setPostPage(1)
    setLoadingPosts(true)
    setError('')
    try {
      const page = await fetchThreadPosts(threadId)
      if (openThreadIdRef.current === threadId) { setPosts(page.items); setPostTotal(page.total); setPostPage(page.page) }
    } catch (cause) {
      if (openThreadIdRef.current === threadId) setError(cause instanceof Error ? cause.message : 'Could not load replies.')
    } finally {
      if (openThreadIdRef.current === threadId) setLoadingPosts(false)
    }
  }

  async function loadMoreThreads() {
    if (loadingMore) return
    setLoadingMore(true)
    try {
      const page = await fetchLessonThreads(lessonId, threadPage + 1)
      setThreads((current) => [...current, ...page.items])
      setThreadTotal(page.total)
      setThreadPage(page.page)
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not load more discussions.') }
    finally { setLoadingMore(false) }
  }

  async function loadMorePosts(threadId: number) {
    if (loadingMore || busy) return
    setLoadingMore(true)
    try {
      const page = await fetchThreadPosts(threadId, postPage + 1)
      if (openThreadIdRef.current === threadId) {
        setPosts((current) => {
          const existingIds = new Set(current.map((post) => post.id))
          const newPosts = page.items.filter((post) => !existingIds.has(post.id))
          return [...current, ...newPosts].sort((left, right) => left.id - right.id)
        })
        setPostTotal(page.total)
        setPostPage(page.page)
      }
    } catch (cause) { if (openThreadIdRef.current === threadId) setError(cause instanceof Error ? cause.message : 'Could not load more replies.') }
    finally { setLoadingMore(false) }
  }

  async function askQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const title = questionTitle.trim()
    const body = questionBody.trim()
    if (!title || !body || busy) return
    setBusy(true)
    setError('')
    try {
      const thread = await createLessonThread(lessonId, { title, body })
      setThreads((current) => [...current, thread].sort((left, right) => left.id - right.id))
      setThreadTotal((current) => current + 1)
      setQuestionTitle('')
      setQuestionBody('')
      setShowQuestionForm(false)
      openThreadIdRef.current = thread.id
      setOpenThreadId(thread.id)
      setPosts([])
      setPostTotal(0)
      setPostPage(1)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not post your question.')
    } finally { setBusy(false) }
  }

  async function answerThread(event: FormEvent<HTMLFormElement>, threadId: number) {
    event.preventDefault()
    const body = reply.trim()
    if (!body || busy || loadingPosts || loadingMore) return
    setBusy(true)
    setError('')
    try {
      const post = await createThreadPost(threadId, body)
      if (openThreadIdRef.current === threadId) {
        setPosts((current) => [...current, post])
        setPostTotal((current) => current + 1)
      }
      setReply('')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not post your reply.')
    } finally { setBusy(false) }
  }

  return <section className={styles.discussion} aria-labelledby="lesson-discussion-title">
    <div className={styles.heading}><div><p className={styles.eyebrow}>{useMockAuth ? 'DISCUSSION · DEMO DATA' : allowQuestions ? 'LEARN TOGETHER' : 'LEARNER QUESTIONS'}</p><h2 id="lesson-discussion-title">Lesson discussion</h2></div>{allowQuestions && <button className={styles.askButton} type="button" onClick={() => { setShowQuestionForm((value) => !value); setError('') }}>{showQuestionForm ? 'Cancel' : 'Ask a question'}</button>}</div>
    {error && <p className={styles.error} role="alert">{error}</p>}
    {showQuestionForm && <form className={styles.questionForm} onSubmit={(event) => void askQuestion(event)}>
      <label>Question title<input value={questionTitle} onChange={(event) => setQuestionTitle(event.target.value)} maxLength={200} required /></label>
      <label>Details<textarea value={questionBody} onChange={(event) => setQuestionBody(event.target.value)} rows={4} required /></label>
      <button type="submit" disabled={busy || !questionTitle.trim() || !questionBody.trim()}>{busy ? 'Posting…' : 'Post question'}</button>
    </form>}
    {loading ? <p className={styles.empty}>Loading discussions…</p> : threads.length ? <div className={styles.threadList}>{threads.map((thread) => <article className={styles.thread} key={thread.id}>
      <div className={styles.threadHeading}><button className={styles.threadOpen} type="button" aria-expanded={openThreadId === thread.id} onClick={() => void openThread(thread.id)}><span><strong>{thread.title}</strong><small>{thread.author_name ?? 'Learner'} · {stamp(thread.created_at)}</small></span><span className={styles.replyCount}>{openThreadId === thread.id ? 'Close' : 'Open'}</span></button><ContentReportAction targetType="thread" targetId={thread.id} targetLabel="thread" /></div>
      <p className={styles.threadBody}>{thread.body}</p>
      {openThreadId === thread.id && <div className={styles.threadDetail}>
        {loadingPosts ? <p className={styles.empty}>Loading replies…</p> : posts.length ? <div className={styles.postList}>{posts.map((post) => <article className={styles.post} key={post.id}><div><p>{post.body}</p><small>{post.author_name ?? 'Learner'} · {stamp(post.created_at)}</small></div><ContentReportAction targetType="post" targetId={post.id} targetLabel="post" /></article>)}</div> : <p className={styles.empty}>No replies yet. Start the conversation.</p>}
        {posts.length < postTotal && <button className={styles.askButton} type="button" disabled={loadingMore || busy} onClick={() => void loadMorePosts(thread.id)}>{loadingMore ? 'Loading…' : `Show more replies (${posts.length} of ${postTotal})`}</button>}
        <form className={styles.replyForm} onSubmit={(event) => void answerThread(event, thread.id)}><label htmlFor={`reply-${thread.id}`}>Your reply</label><textarea id={`reply-${thread.id}`} value={reply} onChange={(event) => setReply(event.target.value)} rows={3} required /><button type="submit" disabled={busy || loadingPosts || loadingMore || !reply.trim()}>{busy ? 'Posting…' : 'Post reply'}</button></form>
      </div>}
    </article>)}</div> : !showQuestionForm && <p className={styles.empty}>{allowQuestions ? 'No questions yet. Start a discussion about this lesson.' : 'No learner questions on this lesson yet.'}</p>}
    {!loading && threads.length < threadTotal && <button className={styles.askButton} type="button" disabled={loadingMore} onClick={() => void loadMoreThreads()}>{loadingMore ? 'Loading…' : `Show more discussions (${threads.length} of ${threadTotal})`}</button>}
  </section>
}
