import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from 'react'
import { useAuth } from './auth'
import { Button } from './components'
import { ApiError, errorMessage, useMockAuth } from './api'
import { Link, useRouter } from './router'
import { fetchNotifications, markNotificationRead, type Notification } from './services/interactionService'
import { LessonDiscussion } from './components/LessonDiscussion'
import { ContentReportAction } from './components/ContentReportAction'
import {
  completeLesson, downloadMaterialFile, enrolInCourse, fetchAssessment, fetchAssessments, fetchCatalog, fetchCompletedQuizIds,
  fetchAssignmentAttempt, fetchCourse, fetchEnrolment, fetchInProgressAttempt, fetchLesson, fetchMyEnrolments, fetchMyMastery, fetchRecommendations, fetchTopics,
  saveAttemptAnswers, simulateAssignmentGrade, startAssignmentAttempt, startAttempt, submitAssignmentAttempt, submitAttempt, updateLastLesson, uploadAssignmentFile,
  type Assessment, type AssessmentSummary, type Attempt, type Course, type CourseDetail, type Enrolment, type LessonDetail, type Material,
  type Recommendation, type Topic, type TopicMastery,
} from './learnerData'
import styles from './LearnerScreens.module.css'

function LearnerLayout({ children }: { children: ReactNode }) {
  const { user, signOut } = useAuth()
  const { navigate, pathname } = useRouter()
  const isLearningActivity = /^\/courses\/\d+\/(lessons|quiz)\//.test(pathname)
  const activePage = pathname === '/dashboard' ? 'dashboard' : pathname === '/my-learning' || isLearningActivity ? 'learning' : pathname === '/catalog' || pathname.startsWith('/courses/') ? 'catalog' : ''
  return <div className={styles.shell}>
    <header className={styles.header}>
      <Link className={styles.brand} to="/dashboard"><span className={styles.brandMark}>C</span><span>CO3103 · Group 6</span></Link>
      <nav className={styles.nav} aria-label="Learner navigation">
        <Link className={activePage === 'dashboard' ? styles.activeNav : ''} to="/dashboard">Dashboard</Link>
        <Link className={activePage === 'catalog' ? styles.activeNav : ''} to="/catalog">Course Catalog</Link>
        <Link className={activePage === 'learning' ? styles.activeNav : ''} to="/my-learning">My learning</Link>
      </nav>
      <div className={styles.profile}><NotificationCenter navigate={navigate} /><span className={styles.avatar}>{(user?.full_name ?? 'L').slice(0, 1).toUpperCase()}</span><span className={styles.profileName}>{user?.full_name ?? 'Learner'}</span><button className={styles.signOut} type="button" onClick={() => { signOut(); navigate('/') }}>Sign out</button></div>
    </header>
    <main className={styles.main}>{children}</main>
    <footer className={styles.footer}>CO3103 · Group 6 <span>Learn at your own pace</span></footer>
  </div>
}

const UNREAD_REFRESH_MS = 60_000

function NotificationCenter({ navigate }: { navigate: (to: string) => void }) {
  const [unreadCount, setUnreadCount] = useState(0)
  const [notifications, setNotifications] = useState<Notification[]>([])
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    // Refresh the unread count when the tab regains focus and every minute, so new replies show without a reload.
    const refresh = () => { fetchNotifications(1, 1, true).then((page) => { if (active) setUnreadCount(page.total) }).catch(() => undefined) }
    const refreshWhenVisible = () => { if (document.visibilityState === 'visible') refresh() }
    refresh()
    const timer = window.setInterval(refreshWhenVisible, UNREAD_REFRESH_MS)
    window.addEventListener('focus', refresh)
    document.addEventListener('visibilitychange', refreshWhenVisible)
    return () => {
      active = false
      window.clearInterval(timer)
      window.removeEventListener('focus', refresh)
      document.removeEventListener('visibilitychange', refreshWhenVisible)
    }
  }, [])

  useEffect(() => {
    if (!open) return
    const closeOnEscape = (event: globalThis.KeyboardEvent) => { if (event.key === 'Escape') setOpen(false) }
    document.addEventListener('keydown', closeOnEscape)
    return () => document.removeEventListener('keydown', closeOnEscape)
  }, [open])

  async function toggle() {
    const nextOpen = !open
    setOpen(nextOpen)
    if (!nextOpen) return
    setLoading(true)
    setError('')
    try {
      const [page, unread] = await Promise.all([fetchNotifications(1, 20), fetchNotifications(1, 1, true)])
      setNotifications(page.items)
      setUnreadCount(unread.total)
    } catch (cause) {
      setError(errorMessage(cause, 'Could not load notifications.'))
    } finally {
      setLoading(false)
    }
  }

  async function openNotification(notification: Notification) {
    setError('')
    try {
      if (notification.read_at === null) {
        const updated = await markNotificationRead(notification.id)
        setNotifications((items) => items.map((item) => item.id === updated.id ? updated : item))
        setUnreadCount((count) => Math.max(0, count - 1))
      }
      setOpen(false)
      if (notification.link?.startsWith('/') && !notification.link.startsWith('//')) navigate(notification.link)
    } catch (cause) {
      setError(errorMessage(cause, 'Could not mark this notification as read.'))
    }
  }

  return <div className={styles.notificationCenter}>
    <button className={styles.notificationTrigger} type="button" aria-label={`Notifications${unreadCount ? `, ${unreadCount} unread` : ''}`} aria-expanded={open} aria-controls={open ? 'learner-notification-list' : undefined} onClick={() => void toggle()}>
      <svg aria-hidden="true" viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" /><path d="M10 21h4" /></svg>
      <span className={styles.notificationWord}>Notifications</span>
      {unreadCount > 0 && <span className={styles.notificationBadge}>{unreadCount > 99 ? '99+' : unreadCount}</span>}
    </button>
    {open && <section className={styles.notificationPopover} id="learner-notification-list" aria-label="Notifications">
      <div className={styles.notificationPopoverHeader}><h2>Notifications</h2><span>{unreadCount} unread</span></div>
      {error && <p className={styles.notificationError} role="alert">{error}</p>}
      {loading ? <p className={styles.notificationEmpty}>Loading notifications…</p> : notifications.length ? <ul className={styles.notificationList}>{notifications.map((item) => <li key={item.id}>
        <button type="button" className={`${styles.notificationItem} ${item.read_at === null ? styles.notificationUnread : ''}`} onClick={() => void openNotification(item)}>
          <span className={styles.notificationItemTitle}>{item.title}{item.read_at === null && <span className={styles.unreadDot} aria-label="Unread" />}</span>
          {item.body && <span className={styles.notificationBody}>{item.body}</span>}
          <time dateTime={item.created_at}>{new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(item.created_at))}</time>
        </button>
      </li>)}</ul> : <p className={styles.notificationEmpty}>You’re all caught up.</p>}
    </section>}
  </div>
}

function ErrorNotice({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return <div className={styles.errorNotice} role="alert"><span>{message}</span>{onRetry && <button type="button" onClick={onRetry}>Try again</button>}</div>
}

function quizErrorMessage(cause: unknown, fallback: string) {
  if (cause instanceof ApiError && cause.status === 404 && !cause.code) return 'Quiz endpoints are not available in the current backend yet.'
  return errorMessage(cause, fallback)
}

function renderInlineMarkdown(text: string) {
  return text.split(/(`[^`]+`)/g).map((part, index) => part.startsWith('`') && part.endsWith('`')
    ? <code key={index}>{part.slice(1, -1)}</code>
    : part)
}

function renderTextMaterial(body: string) {
  return body.trim().split(/\n\s*\n/).filter(Boolean).map((block, index) => {
    const codeBlock = block.match(/^```(?:[\w+-]+)?\n([\s\S]*?)\n```$/)
    const heading = block.match(/^(#{1,4})\s+(.+)$/)
    const lines = block.split('\n')
    if (codeBlock) return <pre key={index}><code>{codeBlock[1]}</code></pre>
    if (heading) return heading[1].length <= 2
      ? <h3 key={index}>{renderInlineMarkdown(heading[2])}</h3>
      : <h4 key={index}>{renderInlineMarkdown(heading[2])}</h4>
    if (lines.every((line) => /^\s*[-*]\s+/.test(line))) {
      return <ul key={index}>{lines.map((line, lineIndex) => <li key={lineIndex}>{renderInlineMarkdown(line.replace(/^\s*[-*]\s+/, ''))}</li>)}</ul>
    }
    return <p key={index}>{renderInlineMarkdown(lines.join(' '))}</p>
  })
}

function videoSource(value: string): { kind: 'file' | 'embed' | 'link'; src: string } | null {
  try {
    const url = new URL(value)
    if (url.protocol !== 'https:' && url.protocol !== 'http:') return null
    const host = url.hostname.toLowerCase().replace(/^www\./, '')
    if (host === 'youtu.be' || host === 'youtube.com' || host === 'm.youtube.com' || host === 'youtube-nocookie.com') {
      const id = host === 'youtu.be' ? url.pathname.slice(1).split('/')[0] : host === 'youtube-nocookie.com' && url.pathname.includes('/embed/') ? url.pathname.split('/embed/')[1]?.split('/')[0] : url.searchParams.get('v') ?? url.pathname.match(/\/embed\/([^/]+)/)?.[1]
      return id ? { kind: 'embed', src: `https://www.youtube-nocookie.com/embed/${encodeURIComponent(id)}` } : { kind: 'link', src: url.href }
    }
    if (host === 'vimeo.com' || host === 'player.vimeo.com') {
      const id = url.pathname.match(/\/(?:video\/)?(\d+)/)?.[1]
      return id ? { kind: 'embed', src: `https://player.vimeo.com/video/${id}` } : { kind: 'link', src: url.href }
    }
    return /\.(mp4|webm|ogg)(?:$|\?)/i.test(url.href) ? { kind: 'file', src: url.href } : { kind: 'link', src: url.href }
  } catch {
    return null
  }
}

function VideoMaterial({ url, title }: { url: string; title: string }) {
  const source = videoSource(url)
  if (!source) return <p className={styles.mediaError}>This video link is invalid.</p>
  if (source.kind === 'file') return <video className={styles.lessonVideo} controls preload="metadata"><source src={source.src} />Your browser does not support video playback.</video>
  if (source.kind === 'embed') return <div className={styles.videoFrame}><iframe src={source.src} title={title} allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" allowFullScreen loading="lazy" /></div>
  return <a className={styles.videoLink} href={source.src} target="_blank" rel="noreferrer">Open video: {title} <span aria-hidden="true">↗</span></a>
}

function FileMaterial({ material }: { material: Material }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  if (!material.file_name) return <p className={styles.mediaError}>A file has not been uploaded for this material.</p>
  async function download() {
    setBusy(true)
    setError('')
    try {
      await downloadMaterialFile(material)
    } catch (cause) {
      setError(errorMessage(cause, 'The file could not be downloaded. Please try again.'))
    } finally {
      setBusy(false)
    }
  }
  return <div className={styles.fileMaterial}>
    <span className={styles.fileMaterialName}><span aria-hidden="true">📄</span> {material.file_name}</span>
    <Button variant="secondary" disabled={busy} onClick={download}>{busy ? 'Downloading…' : 'Download file'}</Button>
    {error && <p className={styles.mediaError} role="alert">{error}</p>}
  </div>
}

function CourseCard({ course, action = 'View course' }: { course: Course; action?: string }) {
  const taught = course.topics.filter((topic) => topic.role === 'teaches')
  return <article className={styles.courseCard}>
    <div className={styles.courseArt}><span className={styles.artBadge}>{course.level}</span><div className={styles.artShape} aria-hidden="true"><span /></div><span className={styles.artLabel}>{taught[0]?.name ?? 'Programming'}</span></div>
    <div className={styles.courseCardBody}>
      <div className={styles.courseMeta}><span>Course</span><span className={styles.metaDot} /> <span>{course.instructor_name}</span></div>
      <h3>{course.title}</h3>
      <p>{course.summary || 'Build practical programming skills through guided lessons.'}</p>
      <div className={styles.topicPills}>{taught.slice(0, 3).map((topic) => <span key={topic.topic_id}>{topic.name}</span>)}</div>
      <Link className={styles.cardAction} to={`/courses/${course.id}`}>{action}<span aria-hidden="true">→</span></Link>
    </div>
  </article>
}

function CatalogScreen() {
  const [topics, setTopics] = useState<Topic[]>([])
  const [courses, setCourses] = useState<Course[]>([])
  const [selected, setSelected] = useState<string[]>([])
  const [query, setQuery] = useState('')
  const [submittedQuery, setSubmittedQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [topicsError, setTopicsError] = useState('')
  const [reload, setReload] = useState(0)
  const [topicsReload, setTopicsReload] = useState(0)
  useEffect(() => {
    let active = true
    setTopicsError('')
    fetchTopics().then((items) => { if (active) setTopics(items) })
      .catch((cause: unknown) => { if (active) setTopicsError(errorMessage(cause, 'Could not load topics. Please try again.')) })
    return () => { active = false }
  }, [topicsReload])
  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    fetchCatalog(submittedQuery, selected).then((items) => { if (active) setCourses(items) })
      .catch((cause: unknown) => { if (active) setError(errorMessage(cause, 'Could not load courses. Please try again.')) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [submittedQuery, selected, reload])
  function toggleTopic(slug: string) { setSelected((values) => values.includes(slug) ? values.filter((value) => value !== slug) : [...values, slug]) }
  function search(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setSubmittedQuery(query) }
  const visibleCount = courses.length
  return <LearnerLayout><section className={styles.pageIntro}>
    <p className={styles.eyebrow}>LEARN SOMETHING NEW</p><h1>Find your next course</h1><p>Explore practical programming courses and choose a topic to get started.</p>
  </section>
  <form className={styles.searchBar} onSubmit={search}><label className={styles.searchInput}><span aria-hidden="true">⌕</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search courses by title or keyword" aria-label="Search courses" /></label><Button type="submit">Search courses</Button></form>
  <div className={styles.catalogLayout}>
    <aside className={styles.topicFilter} aria-label="Filter courses by topic"><div className={styles.filterHeader}><h2>Topics</h2>{selected.length > 0 && <button type="button" onClick={() => setSelected([])}>Clear</button>}</div><p className={styles.filterHint}>Choose one or more topics</p>
      {topicsError && <ErrorNotice message={topicsError} onRetry={() => setTopicsReload((value) => value + 1)} />}
      <div className={styles.topicList}>{topics.map((topic) => <label key={topic.id} className={styles.topicOption}><input type="checkbox" checked={selected.includes(topic.slug)} onChange={() => toggleTopic(topic.slug)} /><span>{topic.name}</span></label>)}</div>
      {topics.length === 0 && !topicsError && <p className={styles.filterHint}>No topics are available.</p>}
    </aside>
    <section className={styles.courseResults} aria-live="polite"><div className={styles.resultsHeading}><div><h2>Course catalog</h2><p>{loading ? 'Loading courses…' : `${visibleCount} ${visibleCount === 1 ? 'course' : 'courses'} to explore`}</p></div><span className={styles.resultCount}>{selected.length ? `${selected.length} topic${selected.length === 1 ? '' : 's'} selected` : 'All topics'}</span></div>
      {error && <ErrorNotice message={error} onRetry={() => setReload((value) => value + 1)} />}
      {loading ? <div className={styles.loadingPanel}>Finding courses for you…</div> : courses.length > 0 ? <div className={styles.courseGrid}>{courses.map((course) => <CourseCard key={course.id} course={course} />)}</div> : <div className={styles.emptyState}><span className={styles.emptyIcon}>⌕</span><h3>No courses found</h3><p>Try a different search or clear one of your topic filters.</p><Button variant="secondary" onClick={() => { setQuery(''); setSubmittedQuery(''); setSelected([]) }}>Clear filters</Button></div>}
    </section>
  </div></LearnerLayout>
}

function CourseScreen({ courseId }: { courseId: number }) {
  const { navigate } = useRouter()
  const [course, setCourse] = useState<CourseDetail | null>(null)
  const [enrolment, setEnrolment] = useState<Enrolment | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  const [activeTab, setActiveTab] = useState<'overview' | 'curriculum' | 'prerequisites'>('overview')
  const [expandedChapters, setExpandedChapters] = useState<number[]>([])
  useEffect(() => {
    let active = true
    setLoading(true); setError(''); setCourse(null); setEnrolment(null); setExpandedChapters([]); setActiveTab('overview')
    Promise.all([fetchCourse(courseId), fetchEnrolment(courseId)]).then(([detail, current]) => { if (active) { setCourse(detail); setEnrolment(current); setExpandedChapters(detail.chapters.slice(0, 1).map((chapter) => chapter.id)) } })
      .catch((cause: unknown) => { if (active) setError(errorMessage(cause, 'Could not load this course.')) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [courseId, reload])
  async function handleEnrol() {
    if (!course) return
    setBusy(true); setError('')
    try { setEnrolment(await enrolInCourse(course)) }
    catch (cause: unknown) { setError(errorMessage(cause, 'Could not enroll in this course.')) }
    finally { setBusy(false) }
  }
  const lessons = course?.chapters.flatMap((chapter) => chapter.lessons) ?? []
  const completedLessonIds = new Set(enrolment?.completed_lesson_ids ?? [])
  const firstIncompleteLesson = lessons.find((lesson) => !completedLessonIds.has(lesson.id))
  const resumeLesson = lessons.find((lesson) => lesson.id === enrolment?.last_lesson_id) ?? firstIncompleteLesson ?? lessons[0]
  const resumeLessonNumber = resumeLesson ? lessons.findIndex((lesson) => lesson.id === resumeLesson.id) + 1 : 0
  const progressPercent = enrolment?.total_lessons ? Math.round(enrolment.completed_lesson_ids.length / enrolment.total_lessons * 100) : 0
  const allExpanded = Boolean(course?.chapters.length) && course?.chapters.every((chapter) => expandedChapters.includes(chapter.id))
  const toggleChapter = (chapterId: number) => setExpandedChapters((current) => current.includes(chapterId) ? current.filter((id) => id !== chapterId) : [...current, chapterId])
  const toggleAllChapters = () => setExpandedChapters(allExpanded ? [] : course?.chapters.map((chapter) => chapter.id) ?? [])
  const taughtTopics = course?.topics.filter((topic) => topic.role === 'teaches') ?? []
  const requiredTopics = course?.topics.filter((topic) => topic.role === 'requires') ?? []
  const moduleCount = course?.chapters.length ?? 0
  const tabItems = [
    { id: 'overview' as const, label: 'Overview' },
    { id: 'curriculum' as const, label: 'Curriculum' },
    { id: 'prerequisites' as const, label: 'Prerequisites' },
  ]
  function handleTabKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    const currentIndex = tabItems.findIndex((tab) => tab.id === activeTab)
    let nextIndex = currentIndex
    if (event.key === 'ArrowRight') nextIndex = (currentIndex + 1) % tabItems.length
    else if (event.key === 'ArrowLeft') nextIndex = (currentIndex - 1 + tabItems.length) % tabItems.length
    else if (event.key === 'Home') nextIndex = 0
    else if (event.key === 'End') nextIndex = tabItems.length - 1
    else return
    event.preventDefault()
    const nextTab = tabItems[nextIndex]
    setActiveTab(nextTab.id)
    document.getElementById(`course-tab-${nextTab.id}`)?.focus()
  }
  return <LearnerLayout><div className={styles.courseDetailPage}>
    <div className={styles.breadcrumbs} aria-label="Breadcrumb"><Link to="/catalog">Course catalog</Link><span>/</span>{taughtTopics[0] ? <><span>{taughtTopics[0].name}</span><span>/</span></> : null}<span>{course?.title ?? 'Course details'}</span></div>
    {loading ? <div className={styles.loadingPanel}>Loading course details…</div> : error && !course ? <ErrorNotice message={error} onRetry={() => setReload((value) => value + 1)} /> : course && <div className={styles.courseDetailGrid}>
      <section className={styles.courseDetailMain}>
        <section className={styles.courseDetailHero}>
          <div className={styles.courseBadges}><span>{course.level}</span>{taughtTopics.map((topic) => <span key={topic.topic_id}>{topic.name}</span>)}</div>
          <h1>{course.title}</h1>
          <p className={styles.courseDetailSummary}>{course.summary}</p>
          <p className={styles.courseFacts}>{moduleCount} {moduleCount === 1 ? 'module' : 'modules'} <i /> {lessons.length} {lessons.length === 1 ? 'lesson' : 'lessons'} <i /> Instructor: {course.instructor_name}</p>
          <div className={styles.contentReport}><ContentReportAction targetType="course" targetId={course.id} targetLabel="course" /></div>
        </section>
        <div className={styles.courseTabs} role="tablist" aria-label="Course information">
          {tabItems.map((tab) => <button key={tab.id} id={`course-tab-${tab.id}`} type="button" role="tab" tabIndex={activeTab === tab.id ? 0 : -1} aria-selected={activeTab === tab.id} aria-controls={`course-panel-${tab.id}`} className={activeTab === tab.id ? styles.courseTabActive : ''} onClick={() => setActiveTab(tab.id)} onKeyDown={handleTabKeyDown}>{tab.label}</button>)}
        </div>
        {activeTab === 'overview' && <section id="course-panel-overview" className={styles.courseTabPanel} role="tabpanel" aria-labelledby="course-tab-overview">
          <div className={styles.courseSectionHeading}><div><p className={styles.eyebrow}>COURSE DETAILS</p><h2>Overview</h2></div></div>
          <p className={styles.overviewText}>{course.summary}</p>
          <h3 className={styles.subsectionHeading}>Topics covered</h3>
          {taughtTopics.length ? <div className={styles.detailTopicList}>{taughtTopics.map((topic) => <span key={topic.topic_id}>{topic.name}</span>)}</div> : <p className={styles.courseEmptyText}>No teaching topics are listed for this course.</p>}
        </section>}
        {activeTab === 'curriculum' && <section id="course-panel-curriculum" className={styles.courseTabPanel} role="tabpanel" aria-labelledby="course-tab-curriculum">
          <div className={styles.courseSectionHeading}><div><p className={styles.eyebrow}>COURSE PLAN</p><h2>Curriculum</h2></div><button type="button" className={styles.expandAllButton} onClick={toggleAllChapters}>{allExpanded ? 'Collapse all' : 'Expand all'}</button></div>
          <p className={styles.curriculumMeta}>{moduleCount} {moduleCount === 1 ? 'module' : 'modules'} · {lessons.length} {lessons.length === 1 ? 'lesson' : 'lessons'}</p>
          {course.chapters.length === 0 ? <p className={styles.courseEmptyText}>No curriculum has been added to this course yet.</p> : <div className={styles.moduleList}>{course.chapters.map((chapter) => {
            const expanded = expandedChapters.includes(chapter.id)
            const chapterCompleted = chapter.lessons.filter((lesson) => completedLessonIds.has(lesson.id)).length
            return <article className={styles.moduleCard} key={chapter.id}>
              <button type="button" className={styles.moduleHeader} aria-expanded={expanded} aria-controls={`chapter-${chapter.id}-lessons`} onClick={() => toggleChapter(chapter.id)}>
                <span className={styles.moduleHeading}><span className={styles.modulePosition}>Module {chapter.position}</span><strong>{chapter.title}</strong></span>
                <span className={styles.moduleCount}>{enrolment ? `${chapterCompleted} of ${chapter.lessons.length} complete` : `${chapter.lessons.length} ${chapter.lessons.length === 1 ? 'lesson' : 'lessons'}`} <span aria-hidden="true">{expanded ? '⌃' : '⌄'}</span></span>
              </button>
              {!expanded && chapter.lessons.length > 0 && <ul className={styles.modulePreview} aria-label={`Lessons in ${chapter.title}`}>{chapter.lessons.map((lesson) => <li key={lesson.id}>{lesson.title}</li>)}</ul>}
              <div className={styles.moduleLessons} id={`chapter-${chapter.id}-lessons`} hidden={!expanded}>
                {chapter.lessons.map((lesson) => <button type="button" className={styles.moduleLesson} key={lesson.id} disabled={!enrolment} aria-label={`Open lesson ${lesson.title}`} onClick={() => navigate(`/courses/${course.id}/lessons/${lesson.id}`)}>
                  <span className={styles.moduleLessonIcon} aria-hidden="true">{completedLessonIds.has(lesson.id) ? '✓' : '○'}</span>
                  <div><strong>{lesson.title}</strong><p>{lesson.summary}</p></div>
                  <span className={styles.materialKinds}>{lesson.material_kinds.length ? lesson.material_kinds.join(' · ') : 'Lesson'}</span>
                </button>)}
                {chapter.lessons.length === 0 && <p className={styles.courseEmptyText}>No lessons in this module yet.</p>}
              </div>
            </article>
          })}</div>}
        </section>}
        {activeTab === 'prerequisites' && <section id="course-panel-prerequisites" className={styles.courseTabPanel} role="tabpanel" aria-labelledby="course-tab-prerequisites">
          <div className={styles.courseSectionHeading}><div><p className={styles.eyebrow}>BEFORE YOU START</p><h2>Prerequisites</h2></div></div>
          {course.prerequisite_courses.length ? <div className={styles.prerequisiteList}>{course.prerequisite_courses.map((item) => <article className={styles.prerequisiteCard} key={item.id}><div><p>{item.level}</p><h3>{item.title}</h3><span>{item.topic_slugs.join(' · ')}</span></div><Link to={`/courses/${item.id}`}>View course <span aria-hidden="true">→</span></Link></article>)}</div> : <p className={styles.courseEmptyText}>No prerequisite courses are listed for this course.</p>}
          {requiredTopics.length > 0 && <div className={styles.requiredTopics}><h3>Required topics</h3><div className={styles.detailTopicList}>{requiredTopics.map((topic) => <span key={topic.topic_id}>{topic.name}</span>)}</div></div>}
        </section>}
      </section>
      <aside className={styles.coursePreviewPanel}>
        <div className={styles.courseArt}><span className={styles.artBadge}>{course.level}</span><div className={styles.artShape} aria-hidden="true"><span /></div><span className={styles.artLabel}>{taughtTopics[0]?.name ?? 'Course overview'}</span></div>
        <p className={styles.previewStatus}>{course.status}</p>
        <h2>{enrolment ? 'You’re enrolled' : 'Course overview'}</h2>
        {enrolment ? <><p className={styles.previewSummary}>{enrolment.completed_lesson_ids.length} of {enrolment.total_lessons} lessons completed · {progressPercent}%</p><div className={styles.progressTrack} role="progressbar" aria-label="Course progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progressPercent}><span style={{ width: `${progressPercent}%` }} /></div>{resumeLesson && <p className={styles.resumeLesson}>Continue with Lesson {resumeLessonNumber}: {resumeLesson.title}</p>}</> : <p className={styles.previewSummary}>Explore the curriculum and prerequisites, then enroll to save your progress.</p>}
        <dl className={styles.previewFacts}><div><dt>Level</dt><dd>{course.level}</dd></div><div><dt>Modules</dt><dd>{moduleCount}</dd></div><div><dt>Lessons</dt><dd>{lessons.length}</dd></div><div><dt>Instructor</dt><dd>{course.instructor_name}</dd></div></dl>
        <Button disabled={busy || Boolean(enrolment && !resumeLesson)} onClick={() => { if (enrolment) { if (resumeLesson) navigate(`/courses/${course.id}/lessons/${resumeLesson.id}`) } else { void handleEnrol() } }}>{busy ? 'Enrolling…' : enrolment ? enrolment.status === 'completed' ? 'Review learning →' : 'Continue learning →' : 'Enroll in course →'}</Button>
        {error && <ErrorNotice message={error} />}
        {!enrolment && <p className={styles.previewNote}>Enroll to track your lesson progress.</p>}
      </aside>
    </div>}
  </div></LearnerLayout>
}

function LessonScreen({ courseId, lessonId }: { courseId: number; lessonId: number }) {
  const { navigate } = useRouter()
  const { user } = useAuth()
  const [course, setCourse] = useState<CourseDetail | null>(null)
  const [lesson, setLesson] = useState<LessonDetail | null>(null)
  const [enrolment, setEnrolment] = useState<Enrolment | null>(null)
  const [assessments, setAssessments] = useState<AssessmentSummary[]>([])
  const [completedQuizIds, setCompletedQuizIds] = useState<number[]>([])
  const [assessmentError, setAssessmentError] = useState('')
  const [assessmentRefresh, setAssessmentRefresh] = useState(0)
  const [courseCompleted, setCourseCompleted] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [recommendedCourses, setRecommendedCourses] = useState<Array<{ recommendation: Recommendation; course: CourseDetail }>>([])
  const [recommendationsLoading, setRecommendationsLoading] = useState(false)
  const [recommendationsError, setRecommendationsError] = useState('')
  const [otherActiveCourse, setOtherActiveCourse] = useState<Enrolment | null>(null)
  useEffect(() => {
    let active = true
    setCourse(null); setLesson(null); setEnrolment(null); setCourseCompleted(false); setError('')
    Promise.all([fetchCourse(courseId), fetchEnrolment(courseId)]).then(async ([detail, current]) => {
      if (!active) return
      setCourse(detail); setEnrolment(current)
      const content = await fetchLesson(detail, lessonId)
      if (active) {
        setLesson(content)
        const courseLessons = detail.chapters.flatMap((chapter) => chapter.lessons)
        const isCompletedFinalLesson = useMockAuth
          && current?.status === 'completed'
          && current.total_lessons > 0
          && current.completed_lesson_ids.length >= current.total_lessons
          && courseLessons.at(-1)?.id === lessonId
        if (isCompletedFinalLesson) setCourseCompleted(true)
      }
      if (current) void updateLastLesson(courseId, lessonId).catch((cause: unknown) => { if (active) setError(errorMessage(cause, 'Could not save your learning position.')) })
    }).catch((cause: unknown) => { if (active) setError(errorMessage(cause, 'Could not load the lesson.')) })
    return () => { active = false }
  }, [courseId, lessonId])
  useEffect(() => {
    let active = true
    setAssessmentError('')
    setCompletedQuizIds([])
    fetchAssessments(courseId).then((items) => {
      if (!active) return
      const quizzes = items.filter((item) => item.is_published && item.kind === 'quiz')
      setAssessments(quizzes)
      void fetchCompletedQuizIds(courseId, quizzes.map((quiz) => quiz.id))
        .then((completedIds) => { if (active) setCompletedQuizIds(completedIds) })
        .catch(() => undefined)
    })
      .catch((cause: unknown) => { if (active) setAssessmentError(quizErrorMessage(cause, 'Could not load chapter quizzes.')) })
    return () => { active = false }
  }, [courseId, assessmentRefresh])
  useEffect(() => {
    if (!courseCompleted || !course) return
    let active = true
    setRecommendationsLoading(true); setRecommendationsError('')
    fetchRecommendations().then(async (batch) => {
      const results = await Promise.all(batch.items.slice(0, 3).map(async (recommendation) => {
        try { return { recommendation, course: await fetchCourse(recommendation.course_id) } }
        catch { return null }
      }))
      if (active) setRecommendedCourses(results.filter((item): item is { recommendation: Recommendation; course: CourseDetail } => item !== null))
    }).catch((cause: unknown) => { if (active) setRecommendationsError(errorMessage(cause, 'Could not load course recommendations.')) })
      .finally(() => { if (active) setRecommendationsLoading(false) })
    fetchMyEnrolments().then((items) => { if (active) setOtherActiveCourse(items.find((item) => item.status === 'active' && item.course_id !== courseId) ?? null) }).catch(() => undefined)
    return () => { active = false }
  }, [courseCompleted, course?.id, courseId])
  const lessons = course?.chapters.flatMap((chapter) => chapter.lessons) ?? []
  const fallbackIndex = lessons.findIndex((item) => item.id === lessonId)
  const nextId = lesson?.next_lesson_id ?? lessons[fallbackIndex + 1]?.id ?? null
  const currentChapter = course?.chapters.find((chapter) => chapter.lessons.some((item) => item.id === lessonId))
  const progress = enrolment?.total_lessons ? Math.round(enrolment.completed_lesson_ids.length / enrolment.total_lessons * 100) : 0
  async function markComplete() {
    if (!course || !lesson) return
    const completed = enrolment?.completed_lesson_ids.includes(lesson.id) ?? false
    if (completed) {
      if (useMockAuth && !nextId) { setCourseCompleted(true); return }
      if (nextId) navigate(`/courses/${courseId}/lessons/${nextId}`)
      else navigate(`/courses/${courseId}`)
      return
    }
    setBusy(true); setError('')
    try {
      const updated = await completeLesson(lesson.id, course)
      setEnrolment(updated)
      const allCurrentLessonsComplete = updated.total_lessons > 0 && updated.completed_lesson_ids.length >= updated.total_lessons
      const shouldShowCompletion = useMockAuth ? !nextId : updated.status === 'completed' && allCurrentLessonsComplete
      if (shouldShowCompletion) { setRecommendationsLoading(true); setCourseCompleted(true) }
      else if (nextId) navigate(`/courses/${course.id}/lessons/${nextId}`)
      else navigate(`/courses/${course.id}`)
    } catch (cause) { setError(errorMessage(cause, 'Could not update your progress.')) }
    finally { setBusy(false) }
  }
  const completedLessonCount = enrolment?.completed_lesson_ids.length ?? 0
  const chaptersWithLessons = course?.chapters.filter((chapter) => chapter.lessons.length > 0) ?? []
  const completedChapterCount = chaptersWithLessons.filter((chapter) => chapter.lessons.every((item) => enrolment?.completed_lesson_ids.includes(item.id))).length
  const learnerFirstName = user?.full_name.trim().split(/\s+/)[0] || 'learner'
  if (courseCompleted && course) return <LearnerLayout>
    <div className={styles.breadcrumbs}><Link to="/my-learning">My learning</Link><span>/</span><Link to={`/courses/${courseId}`}>{course.title}</Link><span>/</span><span>Course complete</span></div>
    <section className={styles.completionSummaryCard}>
      <div className={styles.completionSummaryTop}>
        <div className={styles.completionBadge}><span aria-hidden="true">✓</span><small>Course complete</small></div>
        <div className={styles.completionSummaryCopy}><p className={styles.eyebrow}>{course.title.toUpperCase()}</p><h1>You finished the course, {learnerFirstName}.</h1><p>You completed {completedLessonCount} of {enrolment?.total_lessons ?? lessons.length} lessons. Your progress is saved.</p></div>
        <Button variant="secondary" onClick={() => navigate(`/courses/${courseId}`)}>Review course</Button>
      </div>
      <div className={styles.completionStats}>
        <div><strong>{completedLessonCount} / {enrolment?.total_lessons ?? lessons.length}</strong><span>Lessons completed</span></div>
        <div><strong>{completedChapterCount} / {chaptersWithLessons.length}</strong><span>Chapters completed</span></div>
        <div><strong>{progress}%</strong><span>Course progress</span></div>
      </div>
    </section>
    <div className={styles.completionActionCards}>
      <section className={styles.completionActionCard}><h2>What you can do next</h2><p>{course.summary || 'Review the lessons and revisit the topics covered in this course.'}</p><Link to={`/courses/${courseId}`}>Review your course <span aria-hidden="true">→</span></Link></section>
      <section className={styles.completionActionCard}><h2>Keep building your skills</h2><p>Explore courses selected for your goal and recent topic scores.</p><Link to="/catalog">Browse the course catalog <span aria-hidden="true">→</span></Link></section>
    </div>
    <section className={styles.completionRecommendations}>
      <div className={styles.completionRecommendationsHeading}><div><p className={styles.eyebrow}>YOUR NEXT STEPS</p><h2>What to learn next</h2><p>Recommendations use your goal and latest topic scores.</p></div><Link to="/catalog">Browse all courses</Link></div>
      {recommendationsError && <ErrorNotice message={recommendationsError} />}
      {recommendationsLoading ? <div className={styles.loadingPanel}>Finding courses for you…</div> : recommendedCourses.length ? <div className={styles.completionRecommendationGrid}>{recommendedCourses.map(({ recommendation, course: nextCourse }) => <div className={styles.completionRecommendation} key={recommendation.course_id}><p>{recommendation.reason_topic.name}</p><span>{recommendation.reason}</span><CourseCard course={nextCourse} action="View course" /></div>)}</div> : !recommendationsError && <div className={styles.emptyState}><h3>No recommendations yet</h3><p>Browse the catalog to find another course to explore.</p><Button variant="secondary" onClick={() => navigate('/catalog')}>Browse courses</Button></div>}
    </section>
    {otherActiveCourse && <p className={styles.otherActiveCourse}>Also in progress: <Link to={`/courses/${otherActiveCourse.course_id}`}>{otherActiveCourse.course.title}</Link> · {otherActiveCourse.completed_lesson_ids.length} of {otherActiveCourse.total_lessons} lessons complete.</p>}
    <div className={styles.completionBottom}><Button variant="secondary" onClick={() => navigate('/dashboard')}>Back to dashboard</Button></div>
  </LearnerLayout>
  return <LearnerLayout><div className={styles.breadcrumbs}><Link to="/dashboard">My learning</Link><span>/</span><Link to={`/courses/${courseId}`}>{course?.title ?? 'Course'}</Link><span>/</span><span>{lesson?.title ?? 'Lesson'}</span></div>
    {error && !lesson ? <ErrorNotice message={error} /> : <div className={styles.lessonLayout}><aside className={styles.lessonOutline}>
        <Link className={styles.backLink} to={`/courses/${courseId}`}>← Course outline</Link>
        <h2>{course?.title ?? 'Loading course…'}</h2>
        {enrolment && <div className={styles.outlineProgress}><div><span>{enrolment.completed_lesson_ids.length} of {enrolment.total_lessons} lessons</span><strong>{progress}%</strong></div><div className={styles.progressTrack}><span style={{ width: `${progress}%` }} /></div></div>}
        {course?.chapters.map((chapter) => <section key={chapter.id}>
          <h3>{chapter.title}</h3>
          {chapter.lessons.map((item) => <button type="button" key={item.id} className={`${styles.outlineLesson} ${item.id === lessonId ? styles.currentLesson : ''}`} aria-current={item.id === lessonId ? 'step' : undefined} onClick={() => navigate(`/courses/${courseId}/lessons/${item.id}`)}><span>{enrolment?.completed_lesson_ids.includes(item.id) ? '✓' : '○'}</span>{item.title}</button>)}
        </section>)}
        <section className={styles.courseQuizSection}>
          <h3>Quizzes</h3>
          {assessments.filter((item) => item.kind === 'quiz').map((quiz) => {
            const chapterTitle = course?.chapters.find((chapter) => chapter.id === quiz.chapter_id)?.title
            const quizDetails = [
              quiz.due_at ? `Due ${new Date(quiz.due_at).toLocaleDateString()}` : 'No due date',
              quiz.max_attempts === null ? 'Unlimited attempts' : `${quiz.max_attempts} attempt${quiz.max_attempts === 1 ? '' : 's'} allowed`,
            ].join(' · ')
            const completed = completedQuizIds.includes(quiz.id)
            return <Link className={styles.outlineQuiz} key={quiz.id} to={`/courses/${courseId}/quiz/${quiz.id}`}><span aria-hidden="true">✦</span><span className={styles.outlineQuizText}><strong>{quiz.title}</strong><small>{quiz.chapter_id === null ? 'Course-wide' : chapterTitle ?? 'Chapter quiz'}</small><small className={styles.outlineQuizDetails}>{quizDetails}</small>{completed && <small className={styles.quizDone}>✓ Completed</small>}</span></Link>
          })}
          {assessments.every((item) => item.kind !== 'quiz') && !assessmentError && <p className={styles.noQuizText}>No published quizzes in this course yet.</p>}
        </section>
        <section className={styles.courseQuizSection}>
          <h3>Assignments</h3>
          {assessments.filter((item) => item.kind === 'assignment').map((assignment) => <Link className={styles.outlineQuiz} key={assignment.id} to={`/courses/${courseId}/assignments/${assignment.id}`}><span aria-hidden="true">↥</span><span className={styles.outlineQuizText}><strong>{assignment.title}</strong><small>{assignment.chapter_id === null ? 'Course-wide' : course?.chapters.find((chapter) => chapter.id === assignment.chapter_id)?.title ?? 'Module assignment'}</small><small className={styles.outlineQuizDetails}>{assignment.due_at ? `Due ${new Date(assignment.due_at).toLocaleDateString()}` : 'No due date'}</small></span></Link>)}
          {assessments.every((item) => item.kind !== 'assignment') && !assessmentError && <p className={styles.noQuizText}>No published assignments in this course yet.</p>}
        </section>
        {assessmentError && <ErrorNotice message={assessmentError} onRetry={() => setAssessmentRefresh((value) => value + 1)} />}
      </aside>
      <article className={styles.lessonContent}>
        {lesson ? <>
          <p className={styles.eyebrow}>LESSON {String(lesson.position).padStart(2, '0')} · {currentChapter?.title}</p>
          <h1>{lesson.title}</h1>
          <div className={styles.contentReport}><ContentReportAction targetType="lesson" targetId={lesson.id} targetLabel="lesson" /></div>
          <p className={styles.lessonLead}>{lesson.summary}</p>
          {lesson.materials.map((material) => <section className={styles.material} key={material.id}>
            <h2>{material.title}</h2>
            {material.kind === 'video' ? material.url ? <VideoMaterial url={material.url} title={material.title} /> : <p className={styles.mediaError}>A video URL has not been added for this material.</p> : material.kind === 'file' ? <FileMaterial material={material} /> : <div className={styles.materialBody}>{renderTextMaterial(material.body ?? '')}</div>}
          </section>)}
          {error && <ErrorNotice message={error} />}
          <div className={styles.lessonFooter}>
            <Button variant="secondary" disabled={!lesson.prev_lesson_id} onClick={() => lesson.prev_lesson_id && navigate(`/courses/${courseId}/lessons/${lesson.prev_lesson_id}`)}>← Previous lesson</Button>
            <Button disabled={busy || !enrolment} onClick={markComplete}>{busy ? 'Saving progress…' : enrolment?.completed_lesson_ids.includes(lesson.id) ? nextId ? 'Continue learning →' : useMockAuth ? 'View course completion →' : 'Back to course →' : nextId ? 'Mark complete & continue →' : 'Complete course'}</Button>
          </div>
          <LessonDiscussion lessonId={lesson.id} />
        </> : <div className={styles.loadingPanel}>Loading lesson…</div>}
      </article></div>}
  </LearnerLayout>
}

function AssignmentScreen({ courseId, assessmentId }: { courseId: number; assessmentId: number }) {
  const { navigate } = useRouter()
  const [assessment, setAssessment] = useState<Assessment | null>(null)
  const [attempt, setAttempt] = useState<Attempt | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)
    setAssessment(null)
    setAttempt(null)
    setFile(null)
    setError('')
    fetchAssessment(assessmentId, courseId).then(async (item) => {
      if (item.kind !== 'assignment') throw new Error('This activity is not an assignment.')
      const current = await fetchAssignmentAttempt(assessmentId, courseId)
      if (active) { setAssessment(item); setAttempt(current) }
    }).catch((cause: unknown) => { if (active) setError(errorMessage(cause, 'Could not load this assignment.')) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [assessmentId, courseId])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!assessment || busy) return
    if (!file && !attempt?.file_key) { setError('Choose a file before submitting.'); return }
    setBusy(true)
    setError('')
    try {
      let current = attempt ?? await startAssignmentAttempt(assessment)
      setAttempt(current)
      if (file) current = await uploadAssignmentFile(current.id, file)
      setAttempt(current)
      const submitted = await submitAssignmentAttempt(current.id)
      setAttempt(submitted)
      setFile(null)
    } catch (cause) {
      setError(errorMessage(cause, 'Could not submit your assignment.'))
    } finally { setBusy(false) }
  }

  async function previewGrade() {
    if (!assessment || busy) return
    setBusy(true)
    setError('')
    try { setAttempt(await simulateAssignmentGrade(assessment.id)) }
    catch (cause) { setError(errorMessage(cause, 'Could not load the demo grade.')) }
    finally { setBusy(false) }
  }

  async function refreshAttempt() {
    setBusy(true)
    setError('')
    try { setAttempt(await fetchAssignmentAttempt(assessmentId, courseId)) }
    catch (cause) { setError(errorMessage(cause, 'Could not refresh the submission status.')) }
    finally { setBusy(false) }
  }

  const fileName = attempt?.file_key?.split('/').at(-1) ?? ''
  return <LearnerLayout>
    <div className={styles.breadcrumbs}><Link to="/my-learning">My learning</Link><span>/</span><Link to={`/courses/${courseId}`}>{`Course ${courseId}`}</Link><span>/</span><span>Assignment</span></div>
    {loading ? <div className={styles.loadingPanel}>Loading assignment…</div> : error && !assessment ? <ErrorNotice message={error} /> : assessment && <section className={styles.assignmentPage}>
      <p className={styles.eyebrow}>COURSE ASSIGNMENT</p>
      <h1>{assessment.title}</h1>
      <p className={styles.assignmentInstructions}>{assessment.instructions || 'Upload your work as a file. Your instructor will review the submission and provide a score and feedback.'}</p>
      <div className={styles.assignmentMeta}><span>{assessment.due_at ? `Due ${new Date(assessment.due_at).toLocaleString()}` : 'No due date'}</span><span>{attempt ? `Attempt started ${new Date(attempt.started_at).toLocaleDateString()}` : 'Not submitted'}</span></div>
      {error && <ErrorNotice message={error} />}
      {attempt?.status === 'graded' ? <section className={styles.assignmentResult} aria-labelledby="assignment-result-title">
        <div className={styles.assignmentResultHeading}><div><p className={styles.eyebrow}>GRADED</p><h2 id="assignment-result-title">Your result</h2></div><strong>{attempt.score ?? '—'}{attempt.max_score !== null ? ` / ${attempt.max_score}` : ''}</strong></div>
        {attempt.feedback && <div className={styles.assignmentFeedback}><h3>Instructor feedback</h3><p>{attempt.feedback}</p></div>}
        {fileName && <p className={styles.assignmentSubmittedFile}>Submitted file: <strong>{fileName}</strong></p>}
      </section> : attempt?.status === 'submitted' ? <section className={styles.assignmentSubmitted} aria-live="polite">
        <span className={styles.assignmentStatus}>Submitted · Awaiting grading</span>
        {attempt.submitted_at && <p>Submitted {new Date(attempt.submitted_at).toLocaleString()}</p>}
        {fileName && <p>File: <strong>{fileName}</strong></p>}
        <button type="button" disabled={busy} onClick={() => void refreshAttempt()}>{busy ? 'Refreshing…' : 'Refresh status'}</button>
        {useMockAuth && <button type="button" disabled={busy} onClick={() => void previewGrade()}>{busy ? 'Loading…' : 'Preview a graded result'}</button>}
      </section> : <form className={styles.assignmentUpload} onSubmit={(event) => void submit(event)}>
        <label htmlFor="assignment-file">Choose a file</label>
        <input id="assignment-file" type="file" onChange={(event) => { setFile(event.target.files?.[0] ?? null); setError('') }} disabled={busy} />
        {file && <p className={styles.selectedFile}>Selected: <strong>{file.name}</strong> · {(file.size / 1024).toFixed(1)} KB</p>}
        {!file && attempt?.file_key && <p className={styles.selectedFile}>Uploaded: <strong>{fileName}</strong></p>}
        <button type="submit" disabled={busy || (!file && !attempt?.file_key)}>{busy ? 'Submitting…' : 'Submit assignment'}</button>
        <p className={styles.assignmentHint}>After submission, you can check the status here. Scores and feedback appear when your instructor grades the work.</p>
      </form>}
      <div className={styles.assignmentActions}><Button variant="secondary" onClick={() => navigate(`/courses/${courseId}`)}>Back to course</Button></div>
    </section>}
  </LearnerLayout>
}

function QuizScreen({ courseId, assessmentId }: { courseId: number; assessmentId: number }) {
  const { navigate } = useRouter()
  const [assessment, setAssessment] = useState<Assessment | null>(null)
  const [course, setCourse] = useState<CourseDetail | null>(null)
  const [enrolment, setEnrolment] = useState<Enrolment | null>(null)
  const [selected, setSelected] = useState<Record<number, number[]>>({})
  const [activeQuestionIndex, setActiveQuestionIndex] = useState(0)
  const [markedForReview, setMarkedForReview] = useState<number[]>([])
  const [attemptLoading, setAttemptLoading] = useState(true)
  const [answerSaveState, setAnswerSaveState] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle')
  const [result, setResult] = useState<Attempt | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const attemptIdRef = useRef<number | null>(null)
  const attemptStartRef = useRef<Promise<number> | null>(null)
  const saveQueueRef = useRef<Promise<void>>(Promise.resolve())
  const saveRevisionRef = useRef(0)
  useEffect(() => {
    let active = true
    setAssessment(null); setSelected({}); setActiveQuestionIndex(0); setMarkedForReview([]); setResult(null); setError(''); setAttemptLoading(true); setAnswerSaveState('idle')
    attemptIdRef.current = null; attemptStartRef.current = null; saveQueueRef.current = Promise.resolve(); saveRevisionRef.current = 0
    fetchAssessment(assessmentId, courseId).then((item) => {
      if (!active) return
      setAssessment(item)
      fetchInProgressAttempt(item.id).then((attempt) => {
        if (!active) return
        if (attempt) {
          attemptIdRef.current = attempt.id
          setSelected(Object.fromEntries(attempt.answers.filter((answer) => answer.selected_option_ids.length).map((answer) => [answer.question_id, answer.selected_option_ids])))
          setAnswerSaveState(attempt.answers.some((answer) => answer.selected_option_ids.length) ? 'saved' : 'idle')
        }
      }).catch((cause: unknown) => { if (active) setError(quizErrorMessage(cause, 'Could not restore your saved answers.')) })
        .finally(() => { if (active) setAttemptLoading(false) })
    }).catch((cause: unknown) => { if (active) { setError(quizErrorMessage(cause, 'Could not load this quiz.')); setAttemptLoading(false) } })
    fetchCourse(courseId).then((item) => { if (active) setCourse(item) }).catch(() => undefined)
    fetchEnrolment(courseId).then((item) => { if (active) setEnrolment(item) }).catch(() => undefined)
    return () => { active = false }
  }, [assessmentId, courseId])
  const total = assessment?.questions.reduce((sum, question) => sum + question.points, 0) ?? 0
  const questions = assessment?.questions ?? []
  const question = questions[activeQuestionIndex]
  const answeredCount = questions.filter((item) => (selected[item.id]?.length ?? 0) > 0).length
  const allAnswered = questions.length > 0 && answeredCount === questions.length
  const topicLabel = question && course?.topics.find((topic) => question.topic_ids.includes(topic.topic_id))?.name
  const returnPath = enrolment?.last_lesson_id
    ? `/courses/${courseId}/lessons/${enrolment.last_lesson_id}`
    : `/courses/${courseId}`

  async function ensureAttempt(): Promise<number> {
    if (attemptIdRef.current !== null) return attemptIdRef.current
    if (!assessment) throw new Error('Quiz is not ready.')
    if (attemptStartRef.current) return attemptStartRef.current
    const pending = startAttempt(assessment).then((attempt) => {
      attemptIdRef.current = attempt.id
      return attempt.id
    }).catch((cause: unknown) => {
      attemptStartRef.current = null
      throw cause
    })
    attemptStartRef.current = pending
    return pending
  }

  function persistAnswers(next: Record<number, number[]>) {
    const revision = ++saveRevisionRef.current
    setAnswerSaveState('saving')
    const pending = saveQueueRef.current.catch(() => undefined).then(async () => {
      const id = await ensureAttempt()
      await saveAttemptAnswers(id, next)
    })
    saveQueueRef.current = pending
    pending.then(() => {
      if (revision === saveRevisionRef.current) { setAnswerSaveState('saved'); setError('') }
    }).catch((cause: unknown) => {
      if (revision === saveRevisionRef.current) { setAnswerSaveState('error'); setError(quizErrorMessage(cause, 'Could not save your answer.')) }
    })
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!assessment || !allAnswered) return
    setBusy(true); setError('')
    try {
      await saveQueueRef.current.catch(() => undefined)
      const id = await ensureAttempt()
      setResult(await submitAttempt(id, assessment, selected))
    }
    catch (cause) { setError(quizErrorMessage(cause, 'Could not submit your answers.')) }
    finally { setBusy(false) }
  }
  function toggleAnswer(questionId: number, optionId: number, multiple: boolean) {
    if (result) return
    const values = selected[questionId] ?? []
    const next = { ...selected, [questionId]: multiple ? values.includes(optionId) ? values.filter((id) => id !== optionId) : [...values, optionId] : [optionId] }
    setSelected(next)
    persistAnswers(next)
  }
  function toggleReview(questionId: number) {
    setMarkedForReview((current) => current.includes(questionId) ? current.filter((id) => id !== questionId) : [...current, questionId])
  }
  async function saveAndExit() {
    setBusy(true); setError('')
    try { await saveQueueRef.current; navigate(`/courses/${courseId}`) }
    catch (cause) { setError(quizErrorMessage(cause, 'Could not save your answers before exiting.')) }
    finally { setBusy(false) }
  }
  if (result) {
    const answersByQuestion = new Map(result.answers.map((answer) => [answer.question_id, answer]))
    return <LearnerLayout>
      <section className={styles.quizResult} aria-labelledby="quiz-result-title">
        <div className={styles.scoreCircle}><strong>{result.score ?? 0}</strong><span>of {result.max_score ?? total}</span></div>
        <div><p className={styles.eyebrow}>QUIZ RESULT</p><h2 id="quiz-result-title">{(result.score ?? 0) >= total * 0.7 ? 'Great work!' : 'Keep practicing'}</h2><p>{assessment?.title}</p></div>
      </section>
      <section className={styles.quizReview} aria-labelledby="quiz-review-title">
        <h2 id="quiz-review-title">Review your answers</h2>
        {assessment?.questions.map((reviewQuestion, index) => {
          const answer = answersByQuestion.get(reviewQuestion.id)
          const correct = answer?.is_correct === true
          const chosenOptions = reviewQuestion.options.filter((option) => answer?.selected_option_ids.includes(option.id))
          return <article className={styles.quizReviewCard} key={reviewQuestion.id}>
            <div className={styles.quizReviewHeading}>
              <strong>Question {index + 1}</strong>
              <span className={correct ? styles.quizAnswerCorrect : styles.quizAnswerIncorrect}>{correct ? 'Correct' : 'Incorrect'}</span>
              <small>{answer?.points_awarded ?? 0} / {reviewQuestion.points} points</small>
            </div>
            <div className={styles.quizReviewPrompt}>{renderTextMaterial(reviewQuestion.prompt)}</div>
            <p className={styles.quizReviewSelection}><strong>Your answer:</strong> {chosenOptions.length ? chosenOptions.map((option) => option.text).join(', ') : 'No answer selected'}</p>
            {answer?.explanation && <p className={styles.quizExplanation}><strong>Explanation:</strong> {answer.explanation}</p>}
          </article>
        })}
      </section>
      <div className={`${styles.quizActions} ${styles.quizResultActions}`}><Button variant="secondary" onClick={() => navigate(returnPath)}>Back to course</Button></div>
    </LearnerLayout>
  }

  return <LearnerLayout>
    <div className={styles.breadcrumbs}><Link to="/my-learning">My learning</Link><span>/</span><Link to={`/courses/${courseId}`}>{course?.title ?? 'Course'}</Link><span>/</span><span>Quizzes</span><span>/</span><span>{assessment?.title ?? 'Quiz'}</span></div>
    {!assessment ? error ? <><ErrorNotice message={error} /><div className={styles.quizActions}><Button variant="secondary" onClick={() => navigate(`/courses/${courseId}`)}>Return to course</Button></div></> : <div className={styles.loadingPanel}>Preparing your quiz…</div> : <>
      <section className={styles.quizHeader}>
        <h1>{assessment.title}</h1>
        <p>{assessment.instructions || 'Answer each question and submit your quiz when you are ready.'}</p>
      </section>
      <form className={styles.quizWorkspace} onSubmit={submit}>
        <section className={styles.quizQuestionPanel} aria-label="Quiz question">
          {question ? <fieldset className={styles.quizQuestionCard} key={question.id}>
            <legend className={styles.quizQuestionLegend}><span>Question {activeQuestionIndex + 1} of {questions.length}</span>{topicLabel && <small>{topicLabel}</small>}</legend>
            <div className={styles.quizPrompt}>{renderTextMaterial(question.prompt)}</div>
            <div className={styles.answerOptions}>{question.options.map((option, optionIndex) => {
              const checked = (selected[question.id] ?? []).includes(option.id)
              return <label key={option.id} className={`${styles.answerOption} ${styles.quizAnswerOption} ${checked ? styles.selectedAnswerOption : ''}`}>
                <input type={question.kind === 'multiple_choice' ? 'checkbox' : 'radio'} name={`question-${question.id}`} checked={checked} disabled={attemptLoading} onChange={() => toggleAnswer(question.id, option.id, question.kind === 'multiple_choice')} />
                <span className={styles.answerLetter}>{String.fromCharCode(65 + optionIndex)}.</span><span>{renderInlineMarkdown(option.text)}</span>
              </label>
            })}</div>
            <p className={`${styles.answerSaveStatus} ${answerSaveState === 'error' ? styles.answerSaveError : ''}`} role="status">{attemptLoading ? 'Preparing your attempt…' : answerSaveState === 'saving' ? 'Saving answer…' : answerSaveState === 'saved' ? 'Answer saved. You can change it before submitting.' : 'Choose an answer to save it as you go.'}</p>
            {error && <ErrorNotice message={error} />}
            <div className={styles.quizQuestionControls}>
              <Button type="button" variant="secondary" disabled={activeQuestionIndex === 0 || busy} onClick={() => setActiveQuestionIndex((index) => index - 1)}>← Previous question</Button>
              <Button type="button" variant="secondary" disabled={busy} onClick={() => toggleReview(question.id)}>{markedForReview.includes(question.id) ? '★ Marked for review' : '☆ Mark for review'}</Button>
              <Button type="button" disabled={activeQuestionIndex >= questions.length - 1 || busy} onClick={() => setActiveQuestionIndex((index) => index + 1)}>Next question →</Button>
            </div>
          </fieldset> : <div className={styles.loadingPanel}>This quiz has no questions yet.</div>}
        </section>
        <aside className={styles.quizSidebar}>
          <section className={styles.quizProgressPanel}>
            <h2>Your progress</h2><p>{answeredCount} of {questions.length} questions answered</p>
            <div className={styles.quizProgressTrack} role="progressbar" aria-label="Questions answered" aria-valuemin={0} aria-valuemax={questions.length} aria-valuenow={answeredCount}><span style={{ width: `${questions.length ? answeredCount / questions.length * 100 : 0}%` }} /></div>
            <nav className={styles.questionNumberGrid} aria-label="Jump to question">{questions.map((item, index) => {
              const answered = Boolean(selected[item.id]?.length)
              const marked = markedForReview.includes(item.id)
              return <button key={item.id} type="button" className={`${styles.questionNumber} ${answered ? styles.answeredQuestion : ''} ${marked ? styles.reviewQuestion : ''} ${index === activeQuestionIndex ? styles.currentQuestion : ''}`} aria-current={index === activeQuestionIndex ? 'step' : undefined} aria-label={`Question ${index + 1}${answered ? ', answered' : ', unanswered'}${marked ? ', marked for review' : ''}`} onClick={() => setActiveQuestionIndex(index)}>{index + 1}{marked && <span aria-hidden="true">★</span>}</button>
            })}</nav>
            <p className={styles.questionLegend}>Filled = answered · ★ = marked for review<br />Bold border = current question</p>
            <Button type="submit" disabled={busy || attemptLoading || !allAnswered}>{busy ? 'Submitting…' : 'Submit quiz'}</Button><p className={styles.submitHint}>{allAnswered ? 'Your answers are ready to submit.' : `Answer all ${questions.length} questions to submit and see your results.`}</p>
          </section>
          {!result && <section className={styles.beforeSubmitPanel}><h2>Before you submit</h2><ul><li>Choose an answer for each question.</li><li>Use the number tiles to revisit any question.</li><li>This quiz is untimed.</li><li>You can review this chapter after submitting.</li></ul><button type="button" disabled={busy || answerSaveState === 'saving'} onClick={() => void saveAndExit()}>Save &amp; exit to course</button></section>}
        </aside>
      </form>
    </>}
  </LearnerLayout>
}
function DashboardScreen() {
  const { user } = useAuth()
  const { navigate } = useRouter()
  const [enrolments, setEnrolments] = useState<Enrolment[]>([])
  const [recommendations, setRecommendations] = useState<Recommendation[]>([])
  const [masteryTopics, setMasteryTopics] = useState<TopicMastery[]>([])
  const [masteryLoading, setMasteryLoading] = useState(true)
  const [masteryError, setMasteryError] = useState('')
  const useDemoMastery = useMockAuth
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    Promise.all([fetchMyEnrolments(), fetchRecommendations()]).then(([courses, batch]) => {
      if (active) { setEnrolments(courses); setRecommendations(batch.items.slice(0, 3)) }
    })
      .catch((cause: unknown) => { if (active) setError(errorMessage(cause, 'Some learning data could not be loaded.')) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])
  useEffect(() => {
    let active = true
    setMasteryLoading(true)
    setMasteryError('')
    fetchMyMastery(useDemoMastery).then((items) => {
      if (active) setMasteryTopics([...items].sort((left, right) => left.mastery - right.mastery))
    }).catch((cause: unknown) => { if (active) setMasteryError(errorMessage(cause, 'Could not load topic mastery.')) })
      .finally(() => { if (active) setMasteryLoading(false) })
    return () => { active = false }
  }, [useDemoMastery])
  const completion = (enrolment: Enrolment) => enrolment.total_lessons > 0 ? Math.round(enrolment.completed_lesson_ids.length / enrolment.total_lessons * 100) : 0
  const current = enrolments.find((item) => item.status === 'active')
  const course = current?.course ?? null
  const destination = current && course ? current.last_lesson_id ? `/courses/${course.id}/lessons/${current.last_lesson_id}` : `/courses/${course.id}` : ''
  return <LearnerLayout><section className={styles.dashboardWelcome}><div><p className={styles.eyebrow}>DASHBOARD</p><h1>Welcome back, {user?.full_name?.split(' ')[0] ?? 'learner'}</h1><p>Continue the course you’re currently working on.</p></div><Button onClick={() => navigate('/catalog')}>Explore courses <span aria-hidden="true">→</span></Button></section>
    {error && <ErrorNotice message={error} />}
    <div className={styles.dashboardColumns}><section className={styles.dashboardSection}><div className={styles.sectionTitle}><div><p className={styles.eyebrow}>PICK UP WHERE YOU LEFT OFF</p><h2>Continue learning</h2></div><Link to="/my-learning">View all courses →</Link></div>
      {loading ? <div className={styles.loadingPanel}>Loading your course…</div> : current && course ? <article className={styles.enrolledCard}><div className={styles.enrolledArt}><span>{course.topics.find((topic) => topic.role === 'teaches')?.name.slice(0, 1) ?? 'C'}</span></div><div className={styles.enrolledInfo}><div className={styles.enrolledMeta}><span>{course.level}</span><span>{completion(current)}% complete</span></div><h3>{course.title}</h3><div className={styles.progressTrack}><span style={{ width: `${completion(current)}%` }} /></div><Button variant="secondary" onClick={() => navigate(destination)}>Continue learning →</Button></div></article> : <div className={styles.emptyState}><span className={styles.emptyIcon}>✦</span><h3>No course in progress</h3><p>Choose a course from the catalog to start learning.</p><Button onClick={() => navigate('/catalog')}>Browse Course Catalog</Button></div>}
      <article className={styles.weakestTopicCard} aria-labelledby="weakest-topic-heading">
        <div className={styles.weakestTopicHeading}><span className={styles.recommendIcon} aria-hidden="true">◎</span><div><p className={styles.eyebrow}>WEAKEST FIRST</p><h3 id="weakest-topic-heading">Topic mastery</h3></div>{useDemoMastery && <span className={styles.masteryModeLabel}>DEMO DATA</span>}</div>
        {masteryLoading ? <p className={styles.weakestTopicMessage}>Loading topic mastery…</p> : masteryError ? <p className={styles.weakestTopicMessage} role="alert">{masteryError}</p> : masteryTopics.length ? <div className={styles.weakestTopicList} aria-label="Topic mastery levels">{masteryTopics.map((topic) => {
          const percent = Math.round(Math.max(0, Math.min(1, topic.mastery)) * 100)
          return <article className={styles.weakestTopicDetails} key={topic.topic_id}><div className={styles.weakestTopicMeta}><strong>{topic.name}</strong><span>{percent}% mastery</span></div><div className={styles.progressTrack}><span style={{ width: `${percent}%` }} /></div></article>
        })}</div> : <p className={styles.weakestTopicMessage}>Complete a quiz to see your topic mastery.</p>}
      </article>
    </section><aside className={styles.recommendPanel}><div className={styles.recommendHeading}><span className={styles.recommendIcon}>✦</span><div><p className={styles.eyebrow}>PERSONALIZED FOR YOU</p><h2>Recommended for you</h2></div></div><p className={styles.recommendIntro}>Courses chosen for your goals and latest topic scores.</p>
      {loading ? <div className={styles.loadingPanel}>Finding your next courses…</div> : recommendations.length ? <div className={styles.recommendList}>{recommendations.map((item) => <article className={styles.recommendCard} key={`${item.rank}-${item.course_id}`}><span className={styles.rank}>0{item.rank}</span><div><p className={styles.reasonLabel}>{item.reason_topic.name}</p><h3>{item.title}</h3><p>{item.reason}</p><Link to={`/courses/${item.course_id}`}>View course <span>→</span></Link></div></article>)}</div> : <div className={styles.recommendEmpty}>Complete a lesson or quiz to get personalized course suggestions.</div>}
    </aside></div>
  </LearnerLayout>
}

function MyLearningScreen() {
  const { navigate } = useRouter()
  const [enrolments, setEnrolments] = useState<Enrolment[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<'all' | 'active' | 'completed'>('all')
  useEffect(() => {
    let active = true
    fetchMyEnrolments().then((items) => { if (active) setEnrolments(items) })
      .catch((cause: unknown) => { if (active) setError(errorMessage(cause, 'Could not load your courses.')) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])
  const visible = useMemo(() => enrolments.filter((item) => {
    const matchesFilter = filter === 'all' || item.status === filter
    return matchesFilter && item.course.title.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())
  }), [enrolments, filter, query])
  const percent = (item: Enrolment) => item.total_lessons ? Math.round(item.completed_lesson_ids.length / item.total_lessons * 100) : 0
  return <LearnerLayout><section className={styles.pageIntro}><p className={styles.eyebrow}>MY LEARNING</p><h1>My learning</h1><p>Your enrolled courses, progress, and next steps — all in one place.</p><p className={styles.learningCount}>{enrolments.length} courses · {enrolments.filter((item) => item.status === 'active').length} in progress · {enrolments.filter((item) => item.status === 'completed').length} completed</p></section>
    <div className={styles.learningToolbar}><label className={styles.learningSearch}><span aria-hidden="true">⌕</span><input aria-label="Search your courses" placeholder="Search your courses" value={query} onChange={(event) => setQuery(event.target.value)} /></label><div className={styles.learningFilters} aria-label="Filter courses">{(['all', 'active', 'completed'] as const).map((value) => <button type="button" key={value} className={filter === value ? styles.selectedFilter : ''} onClick={() => setFilter(value)}>{value === 'active' ? 'In Progress' : value === 'all' ? 'All' : 'Completed'}</button>)}</div></div>
    {error && <ErrorNotice message={error} />}{loading ? <div className={styles.loadingPanel}>Loading your courses…</div> : visible.length ? <div className={styles.learningList}>{visible.map((item) => { const course = item.course; const lesson = item.last_lesson_id; const destination = lesson ? `/courses/${course.id}/lessons/${lesson}` : `/courses/${course.id}`; return <article className={styles.learningCard} key={item.id}><div className={styles.learningCardMain}><div><h2>{course.title}</h2><p>{course.level} · {item.total_lessons} lessons</p></div><span className={`${styles.statusPill} ${item.status === 'active' ? styles.inProgressPill : styles.completedPill}`}>{item.status === 'active' ? 'In Progress' : 'Completed'}</span></div><p className={styles.learningProgress}>{item.completed_lesson_ids.length} of {item.total_lessons} lessons completed · {percent(item)}%</p><div className={styles.progressTrack}><span style={{ width: `${percent(item)}%` }} /></div><Button variant="secondary" onClick={() => navigate(destination)}>{item.status === 'active' ? 'Continue Learning →' : 'Review →'}</Button></article>})}</div> : <div className={styles.emptyState}><h3>{enrolments.length ? 'No matching courses' : 'No courses yet'}</h3><p>{enrolments.length ? 'Try a different search or filter.' : 'Enroll in a course from the catalog and it will appear here.'}</p></div>}
  </LearnerLayout>
}

export default function LearnerScreens() {
  const { pathname } = useRouter()
  if (pathname === '/dashboard') return <DashboardScreen />
  if (pathname === '/catalog') return <CatalogScreen />
  if (pathname === '/my-learning') return <MyLearningScreen />
  const lesson = /^\/courses\/(\d+)\/lessons\/(\d+)$/.exec(pathname)
  if (lesson) return <LessonScreen courseId={Number(lesson[1])} lessonId={Number(lesson[2])} />
  const quiz = /^\/courses\/(\d+)\/quiz\/(\d+)$/.exec(pathname)
  if (quiz) return <QuizScreen courseId={Number(quiz[1])} assessmentId={Number(quiz[2])} />
  const assignment = /^\/courses\/(\d+)\/assignments\/(\d+)$/.exec(pathname)
  if (assignment) return <AssignmentScreen courseId={Number(assignment[1])} assessmentId={Number(assignment[2])} />
  const course = /^\/courses\/(\d+)$/.exec(pathname)
  if (course) return <CourseScreen courseId={Number(course[1])} />
  return <LearnerLayout><div className={styles.emptyState}><h1>Page not found</h1><Link to="/catalog">Return to course catalog</Link></div></LearnerLayout>
}
