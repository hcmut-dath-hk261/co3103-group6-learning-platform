import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import { useAuth } from './auth'
import { Button } from './components'
import { ApiError } from './api'
import { Link, useRouter } from './router'
import {
  completeLesson, enrolInCourse, fallbackCourse, fetchAssessment, fetchAssessments, fetchCatalog,
  fetchCourse, fetchEnrolment, fetchLesson, fetchMyEnrolments, fetchRecommendations, fetchTopics,
  startAttempt, submitAttempt, updateLastLesson,
  type Assessment, type Attempt, type Course, type CourseDetail, type Enrolment, type LessonDetail,
  type Recommendation, type Topic,
} from './learnerData'
import styles from './LearnerScreens.module.css'

function LearnerLayout({ children }: { children: ReactNode }) {
  const { user, signOut } = useAuth()
  const { navigate, pathname } = useRouter()
  const activePage = pathname === '/dashboard' ? 'dashboard' : pathname === '/catalog' ? 'catalog' : pathname === '/my-learning' ? 'learning' : ''
  return <div className={styles.shell}>
    <header className={styles.header}>
      <Link className={styles.brand} to="/dashboard"><span className={styles.brandMark}>C</span><span>CO3103 · Group 6</span></Link>
      <nav className={styles.nav} aria-label="Learner navigation">
        <Link className={activePage === 'dashboard' ? styles.activeNav : ''} to="/dashboard">Dashboard</Link>
        <Link className={activePage === 'catalog' ? styles.activeNav : ''} to="/catalog">Course Catalog</Link>
        <Link className={activePage === 'learning' ? styles.activeNav : ''} to="/my-learning">My learning</Link>
      </nav>
      <div className={styles.profile}><span className={styles.avatar}>{(user?.full_name ?? 'L').slice(0, 1).toUpperCase()}</span><span className={styles.profileName}>{user?.full_name ?? 'Learner'}</span><button className={styles.signOut} type="button" onClick={() => { signOut(); navigate('/') }}>Sign out</button></div>
    </header>
    <main className={styles.main}>{children}</main>
    <footer className={styles.footer}>CO3103 · Group 6 <span>Learn at your own pace</span></footer>
  </div>
}

function ErrorNotice({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return <div className={styles.errorNotice} role="alert"><span>{message}</span>{onRetry && <button type="button" onClick={onRetry}>Try again</button>}</div>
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
  const [reload, setReload] = useState(0)
  useEffect(() => { fetchTopics().then(setTopics).catch(() => setTopics([])) }, [])
  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    fetchCatalog(submittedQuery, selected).then((items) => { if (active) setCourses(items) })
      .catch((cause: unknown) => { if (active) setError(cause instanceof ApiError ? cause.message : 'Could not load courses. Please try again.') })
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
      <div className={styles.topicList}>{topics.map((topic) => <label key={topic.id} className={styles.topicOption}><input type="checkbox" checked={selected.includes(topic.slug)} onChange={() => toggleTopic(topic.slug)} /><span>{topic.name}</span></label>)}</div>
      {topics.length === 0 && <p className={styles.filterHint}>Topics will appear here when they are available.</p>}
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
  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    Promise.all([fetchCourse(courseId), fetchEnrolment(courseId)]).then(([detail, current]) => { if (active) { setCourse(detail); setEnrolment(current) } })
      .catch((cause: unknown) => { if (active) setError(cause instanceof ApiError ? cause.message : 'Could not load this course.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [courseId, reload])
  async function handleEnrol() {
    if (!course) return
    setBusy(true); setError('')
    try { const enrolled = await enrolInCourse(course); setEnrolment(enrolled) }
    catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Could not enroll in this course.') }
    finally { setBusy(false) }
  }
  const lessons = course?.chapters.flatMap((chapter) => chapter.lessons) ?? []
  const nextLesson = lessons.find((lesson) => !enrolment?.completed_lesson_ids.includes(lesson.id)) ?? lessons[0]
  return <LearnerLayout><div className={styles.breadcrumbs}><Link to="/catalog">Course catalog</Link><span>/</span><span>{course?.title ?? 'Course details'}</span></div>
    {loading ? <div className={styles.loadingPanel}>Loading course details…</div> : error && !course ? <ErrorNotice message={error} onRetry={() => setReload((value) => value + 1)} /> : course && <>
      <section className={styles.courseHero}><div className={styles.heroCopy}><p className={styles.eyebrow}>COURSE OVERVIEW <span>·</span> {course.level.toUpperCase()}</p><h1>{course.title}</h1><p className={styles.heroSummary}>{course.summary}</p><div className={styles.instructorLine}><span className={styles.avatar}>{course.instructor_name.slice(0, 1)}</span><span>Created by <strong>{course.instructor_name}</strong></span></div><div className={styles.topicPills}>{course.topics.filter((topic) => topic.role === 'teaches').map((topic) => <span key={topic.topic_id}>{topic.name}</span>)}</div></div>
        <div className={styles.heroPanel}><span className={styles.heroPanelIcon}>✦</span><h2>{enrolment ? 'Your learning journey' : 'Ready to get started?'}</h2><p>{enrolment ? `${enrolment.completed_lesson_ids.length} of ${enrolment.total_lessons} lessons complete` : 'Learn at your own pace with a guided course outline and practice.'}</p><div className={styles.progressTrack}><span style={{ width: `${enrolment && enrolment.total_lessons > 0 ? Math.round(enrolment.completed_lesson_ids.length / enrolment.total_lessons * 100) : 0}%` }} /></div><Button disabled={busy} onClick={enrolment ? () => nextLesson && navigate(`/courses/${course.id}/lessons/${nextLesson.id}`) : handleEnrol}>{busy ? 'Enrolling…' : enrolment ? 'Continue learning' : 'Enroll in course'}</Button>{error && <p className={styles.inlineError} role="alert">{error}</p>}</div>
      </section>
      <div className={styles.detailColumns}><section className={styles.contentPanel}><div className={styles.sectionTitle}><div><p className={styles.eyebrow}>YOUR COURSE PLAN</p><h2>Course outline</h2></div><span>{lessons.length} lessons</span></div>
        {course.chapters.length === 0 ? <p className={styles.muted}>Course lessons will appear here when they are published.</p> : course.chapters.map((chapter) => <div className={styles.chapter} key={chapter.id}><h3><span>{String(chapter.position).padStart(2, '0')}</span>{chapter.title}</h3>{chapter.lessons.map((lesson) => <button className={styles.lessonRow} key={lesson.id} disabled={!enrolment} onClick={() => navigate(`/courses/${course.id}/lessons/${lesson.id}`)}><span className={styles.lessonIcon}>{enrolment?.completed_lesson_ids.includes(lesson.id) ? '✓' : '▶'}</span><span className={styles.lessonText}><strong>{lesson.title}</strong><small>{lesson.summary || 'Lesson'} · {lesson.material_kinds.join(', ') || 'reading'}</small></span><span className={styles.rowArrow}>→</span></button>)}</div>)}
        {!enrolment && lessons.length > 0 && <p className={styles.muted}>Enroll to open lessons and track your progress.</p>}
      </section><aside className={styles.sidePanel}><h2>About this course</h2><dl><div><dt>Level</dt><dd>{course.level}</dd></div><div><dt>Instructor</dt><dd>{course.instructor_name}</dd></div><div><dt>Lessons</dt><dd>{lessons.length} guided lessons</dd></div></dl>{course.prerequisite_courses.length > 0 && <div className={styles.prerequisite}><h3>Recommended prerequisites</h3>{course.prerequisite_courses.map((item) => <p key={item.id}><Link to={`/courses/${item.id}`}>{item.title}</Link></p>)}</div>}
        {enrolment && <div className={styles.quizCallout}><span>✦</span><div><strong>Ready to practice?</strong><p>Take a short quiz and review your answers.</p></div><Button variant="secondary" onClick={async () => { try { const assessments = await fetchAssessments(course.id); const quiz = assessments.find((assessment) => assessment.kind === 'quiz'); if (quiz) navigate(`/courses/${course.id}/quiz/${quiz.id}`); else setError('There is no quiz for this course yet.') } catch { setError('Could not load the course quiz.') } }}>Take quiz</Button></div>}
      </aside></div>
    </>}
  </LearnerLayout>
}

function LessonScreen({ courseId, lessonId }: { courseId: number; lessonId: number }) {
  const { navigate } = useRouter()
  const [course, setCourse] = useState<CourseDetail | null>(null)
  const [lesson, setLesson] = useState<LessonDetail | null>(null)
  const [enrolment, setEnrolment] = useState<Enrolment | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    Promise.all([fetchCourse(courseId), fetchEnrolment(courseId)]).then(async ([detail, current]) => {
      if (!active) return
      setCourse(detail); setEnrolment(current)
      const content = await fetchLesson(detail, lessonId)
      if (active) setLesson(content)
      if (current) void updateLastLesson(courseId, lessonId).catch(() => undefined)
    }).catch((cause: unknown) => { if (active) setError(cause instanceof ApiError ? cause.message : 'Could not load the lesson.') })
    return () => { active = false }
  }, [courseId, lessonId])
  const lessons = course?.chapters.flatMap((chapter) => chapter.lessons) ?? []
  const fallbackIndex = lessons.findIndex((item) => item.id === lessonId)
  const nextId = lesson?.next_lesson_id ?? lessons[fallbackIndex + 1]?.id ?? null
  async function markComplete() {
    if (!course || !lesson) return
    setBusy(true); setError('')
    try {
      const updated = await completeLesson(lesson.id, course)
      setEnrolment(updated)
      if (nextId) navigate(`/courses/${course.id}/lessons/${nextId}`)
      else navigate(`/courses/${course.id}`)
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Could not update your progress.') }
    finally { setBusy(false) }
  }
  return <LearnerLayout><div className={styles.breadcrumbs}><Link to="/dashboard">My learning</Link><span>/</span><Link to={`/courses/${courseId}`}>{course?.title ?? 'Course'}</Link><span>/</span><span>Lesson</span></div>
    {error && !lesson ? <ErrorNotice message={error} /> : <div className={styles.lessonLayout}><aside className={styles.lessonOutline}><Link className={styles.backLink} to={`/courses/${courseId}`}>← Course outline</Link><h2>{course?.title ?? 'Loading course…'}</h2>{course?.chapters.map((chapter) => <section key={chapter.id}><h3>{chapter.title}</h3>{chapter.lessons.map((item) => <button type="button" key={item.id} className={`${styles.outlineLesson} ${item.id === lessonId ? styles.currentLesson : ''}`} onClick={() => navigate(`/courses/${courseId}/lessons/${item.id}`)}><span>{enrolment?.completed_lesson_ids.includes(item.id) ? '✓' : '○'}</span>{item.title}</button>)}</section>)}</aside>
      <article className={styles.lessonContent}>{lesson ? <><p className={styles.eyebrow}>LESSON {String(lesson.position).padStart(2, '0')}</p><h1>{lesson.title}</h1><p className={styles.lessonLead}>{lesson.summary}</p>{lesson.materials.map((material) => <section className={styles.material} key={material.id}><h2>{material.title}</h2>{material.kind === 'video' && material.url ? <div className={styles.videoPlaceholder}>Video lesson</div> : <div className={styles.materialBody}>{(material.body ?? '').split('\n').map((paragraph, index) => paragraph.startsWith('`') && paragraph.endsWith('`') ? <pre key={index}><code>{paragraph.slice(1, -1)}</code></pre> : <p key={index}>{paragraph}</p>)}</div>}</section>)}{error && <ErrorNotice message={error} />}<div className={styles.lessonFooter}><Button variant="secondary" disabled={!lesson.prev_lesson_id} onClick={() => lesson.prev_lesson_id && navigate(`/courses/${courseId}/lessons/${lesson.prev_lesson_id}`)}>← Previous lesson</Button><Button disabled={busy || !enrolment} onClick={markComplete}>{busy ? 'Saving progress…' : nextId ? 'Mark complete & continue →' : 'Complete course'}</Button></div></> : <div className={styles.loadingPanel}>Loading lesson…</div>}</article></div>}
  </LearnerLayout>
}

function QuizScreen({ courseId, assessmentId }: { courseId: number; assessmentId: number }) {
  const { navigate } = useRouter()
  const [assessment, setAssessment] = useState<Assessment | null>(null)
  const [selected, setSelected] = useState<Record<number, number[]>>({})
  const [result, setResult] = useState<Attempt | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => { fetchAssessment(assessmentId, courseId).then(setAssessment).catch((cause: unknown) => setError(cause instanceof ApiError ? cause.message : 'Could not load this quiz.')) }, [assessmentId, courseId])
  const total = assessment?.questions.reduce((sum, question) => sum + question.points, 0) ?? 0
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!assessment) return
    setBusy(true); setError('')
    try { const attempt = await startAttempt(assessment); setResult(await submitAttempt(attempt.id, assessment, selected)) }
    catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Could not submit your answers.') }
    finally { setBusy(false) }
  }
  function toggleAnswer(questionId: number, optionId: number, multiple: boolean) {
    setSelected((current) => {
      const values = current[questionId] ?? []
      return { ...current, [questionId]: multiple ? values.includes(optionId) ? values.filter((id) => id !== optionId) : [...values, optionId] : [optionId] }
    })
  }
  return <LearnerLayout><div className={styles.breadcrumbs}><Link to={`/courses/${courseId}`}>Course</Link><span>/</span><span>Knowledge check</span></div>
    {!assessment ? error ? <ErrorNotice message={error} /> : <div className={styles.loadingPanel}>Preparing your quiz…</div> : <><section className={styles.quizHeader}><p className={styles.eyebrow}>CHECK YOUR UNDERSTANDING</p><h1>{assessment.title}</h1><p>{assessment.instructions}</p><span>{assessment.questions.length} questions <i /> {total} points</span></section>
      {result ? <section className={styles.quizResult}><div className={styles.scoreCircle}><strong>{result.score ?? 0}</strong><span>of {result.max_score ?? total}</span></div><div><p className={styles.eyebrow}>QUIZ COMPLETE</p><h2>{(result.score ?? 0) >= total * 0.7 ? 'Great work!' : 'Keep practicing'}</h2><p>Review each answer below to see what you got right and what to revisit.</p></div></section> : null}
      <form className={styles.quizForm} onSubmit={submit}>{assessment.questions.map((question, index) => {
        const answer = result?.answers.find((item) => item.question_id === question.id)
        return <fieldset className={styles.questionCard} key={question.id}><legend><span>QUESTION {String(index + 1).padStart(2, '0')}</span><strong>{question.prompt}</strong><small>{question.points} point{question.points === 1 ? '' : 's'}</small></legend>
          <div className={styles.answerOptions}>{question.options.map((option) => { const checked = (selected[question.id] ?? []).includes(option.id); const correct = answer?.is_correct && checked; return <label key={option.id} className={`${styles.answerOption} ${result && correct ? styles.correctOption : ''} ${result && checked && !answer?.is_correct ? styles.incorrectOption : ''}`}><input type={question.kind === 'multiple_choice' ? 'checkbox' : 'radio'} name={`question-${question.id}`} checked={checked} disabled={Boolean(result)} onChange={() => toggleAnswer(question.id, option.id, question.kind === 'multiple_choice')} /><span>{option.text}</span>{result && answer?.selected_option_ids.includes(option.id) && <small>{answer.is_correct ? 'Your answer' : 'Your answer'}</small>}</label>})}</div>
          {answer && <div className={`${styles.answerFeedback} ${answer.is_correct ? styles.feedbackCorrect : styles.feedbackIncorrect}`}><strong>{answer.is_correct ? 'Correct' : 'Not quite'} · {answer.points_awarded ?? 0}/{question.points} points</strong>{answer.explanation && <p>{answer.explanation}</p>}</div>}
        </fieldset>
      })}{error && <ErrorNotice message={error} />}{!result ? <div className={styles.quizActions}><Button variant="secondary" onClick={() => navigate(`/courses/${courseId}`)}>Back to course</Button><Button type="submit" disabled={busy || assessment.questions.some((question) => !(selected[question.id]?.length))}>{busy ? 'Submitting…' : 'Submit quiz'}</Button></div> : <div className={styles.quizActions}><Button onClick={() => navigate('/dashboard')}>Back to my learning</Button><Button variant="secondary" onClick={() => navigate(`/courses/${courseId}`)}>Return to course</Button></div>}</form>
    </>}
  </LearnerLayout>
}

function DashboardScreen() {
  const { user } = useAuth()
  const { navigate } = useRouter()
  const [enrolments, setEnrolments] = useState<Enrolment[]>([])
  const [recommendations, setRecommendations] = useState<Recommendation[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    Promise.all([fetchMyEnrolments(), fetchRecommendations()]).then(([courses, batch]) => {
      if (active) { setEnrolments(courses); setRecommendations(batch.items.slice(0, 3)) }
    })
      .catch((cause: unknown) => { if (active) setError(cause instanceof ApiError ? cause.message : 'Some learning data could not be loaded.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])
  const completion = (enrolment: Enrolment) => enrolment.total_lessons > 0 ? Math.round(enrolment.completed_lesson_ids.length / enrolment.total_lessons * 100) : 0
  const current = enrolments.find((item) => item.status === 'active')
  const course = current?.course ?? (current ? fallbackCourse(current.course_id) : null)
  const destination = current && course ? current.last_lesson_id ? `/courses/${course.id}/lessons/${current.last_lesson_id}` : `/courses/${course.id}` : ''
  return <LearnerLayout><section className={styles.dashboardWelcome}><div><p className={styles.eyebrow}>DASHBOARD</p><h1>Welcome back, {user?.full_name?.split(' ')[0] ?? 'learner'}</h1><p>Continue the course you’re currently working on.</p></div><Button onClick={() => navigate('/catalog')}>Explore courses <span aria-hidden="true">→</span></Button></section>
    {error && <ErrorNotice message={error} />}
    <div className={styles.dashboardColumns}><section className={styles.dashboardSection}><div className={styles.sectionTitle}><div><p className={styles.eyebrow}>PICK UP WHERE YOU LEFT OFF</p><h2>Continue learning</h2></div><Link to="/my-learning">View all courses →</Link></div>
      {loading ? <div className={styles.loadingPanel}>Loading your course…</div> : current && course ? <article className={styles.enrolledCard}><div className={styles.enrolledArt}><span>{course.topics.find((topic) => topic.role === 'teaches')?.name.slice(0, 1) ?? 'C'}</span></div><div className={styles.enrolledInfo}><div className={styles.enrolledMeta}><span>{course.level}</span><span>{completion(current)}% complete</span></div><h3>{course.title}</h3><div className={styles.progressTrack}><span style={{ width: `${completion(current)}%` }} /></div><Button variant="secondary" onClick={() => navigate(destination)}>Continue learning →</Button></div></article> : <div className={styles.emptyState}><span className={styles.emptyIcon}>✦</span><h3>No course in progress</h3><p>Choose a course from the catalog to start learning.</p><Button onClick={() => navigate('/catalog')}>Browse Course Catalog</Button></div>}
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
      .catch((cause: unknown) => { if (active) setError(cause instanceof ApiError ? cause.message : 'Could not load your courses.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])
  const visible = useMemo(() => enrolments.filter((item) => {
    const matchesFilter = filter === 'all' || item.status === filter
    const course = item.course ?? fallbackCourse(item.course_id)
    return matchesFilter && course.title.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())
  }), [enrolments, filter, query])
  const percent = (item: Enrolment) => item.total_lessons ? Math.round(item.completed_lesson_ids.length / item.total_lessons * 100) : 0
  return <LearnerLayout><section className={styles.pageIntro}><p className={styles.eyebrow}>MY LEARNING</p><h1>My learning</h1><p>Your enrolled courses, progress, and next steps — all in one place.</p><p className={styles.learningCount}>{enrolments.length} courses · {enrolments.filter((item) => item.status === 'active').length} in progress · {enrolments.filter((item) => item.status === 'completed').length} completed</p></section>
    <div className={styles.learningToolbar}><label className={styles.learningSearch}><span aria-hidden="true">⌕</span><input aria-label="Search your courses" placeholder="Search your courses" value={query} onChange={(event) => setQuery(event.target.value)} /></label><div className={styles.learningFilters} aria-label="Filter courses">{(['all', 'active', 'completed'] as const).map((value) => <button type="button" key={value} className={filter === value ? styles.selectedFilter : ''} onClick={() => setFilter(value)}>{value === 'active' ? 'In Progress' : value === 'all' ? 'All' : 'Completed'}</button>)}</div></div>
    {error && <ErrorNotice message={error} />}{loading ? <div className={styles.loadingPanel}>Loading your courses…</div> : visible.length ? <div className={styles.learningList}>{visible.map((item) => { const course = item.course ?? fallbackCourse(item.course_id); const lesson = item.last_lesson_id; const destination = lesson ? `/courses/${course.id}/lessons/${lesson}` : `/courses/${course.id}`; return <article className={styles.learningCard} key={item.id}><div className={styles.learningCardMain}><div><h2>{course.title}</h2><p>{course.level} · {item.total_lessons} lessons</p></div><span className={`${styles.statusPill} ${item.status === 'active' ? styles.inProgressPill : styles.completedPill}`}>{item.status === 'active' ? 'In Progress' : 'Completed'}</span></div><p className={styles.learningProgress}>{item.completed_lesson_ids.length} of {item.total_lessons} lessons completed · {percent(item)}%</p><div className={styles.progressTrack}><span style={{ width: `${percent(item)}%` }} /></div><Button variant="secondary" onClick={() => navigate(destination)}>{item.status === 'active' ? 'Continue Learning →' : 'Review →'}</Button></article>})}</div> : <div className={styles.emptyState}><h3>{enrolments.length ? 'No matching courses' : 'No courses yet'}</h3><p>{enrolments.length ? 'Try a different search or filter.' : 'Enroll in a course from the catalog and it will appear here.'}</p></div>}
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
  const course = /^\/courses\/(\d+)$/.exec(pathname)
  if (course) return <CourseScreen courseId={Number(course[1])} />
  return <LearnerLayout><div className={styles.emptyState}><h1>Page not found</h1><Link to="/catalog">Return to course catalog</Link></div></LearnerLayout>
}
