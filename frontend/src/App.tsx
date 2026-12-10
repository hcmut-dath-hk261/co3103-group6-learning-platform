import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { errorMessage, fetchGoals, fetchHealth, type Goal, type Health } from './api'
import { AuthProvider, useAuth } from './auth'
import { Link, Router, useRouter } from './router'
import { InstructorWorkspace } from './pages/instructor'
import LearnerScreens from './LearnerScreens'
import { AdminWorkspace } from './pages/admin/AdminWorkspace'

function HomePage() {
  const [health, setHealth] = useState<Health | null>(null)

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => undefined)
  }, [])

  return (
    <AuthLayout
      title="Learn programming at your own pace"
      description="Sign in to continue learning, or create an account and choose a learning goal to get started."
      footer="CO3103 · Group 6"
    >
      <div className="button-row">
        <Link className="button button-primary" to="/register">Create account</Link>
        <Link className="button button-secondary" to="/login">Sign in</Link>
      </div>
      <p className="api-status" aria-live="polite">
        {health && `API: ${health.status}, database: ${health.database}`}
      </p>
    </AuthLayout>
  )
}

function AuthLayout({ title, description, children, footer, className = '' }: { title: string; description: string; children: ReactNode; footer: ReactNode; className?: string }) {
  return (
    <main className="auth-page">
      <section className={`auth-card ${className}`}>
        <Link className="brand" to="/">CO3103 · Group 6</Link>
        <h1>{title}</h1>
        <p className="muted">{description}</p>
        {children}
        <div className="auth-footer">{footer}</div>
      </section>
    </main>
  )
}

function LoginPage() {
  const { signIn } = useAuth()
  const { navigate } = useRouter()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      const signedIn: any = await signIn({ email, password })
      const role = signedIn?.role || signedIn?.user?.role

      // Điều hướng chuẩn theo Role ngay sau khi đăng nhập
      if (role === 'admin') {
        navigate('/admin')
      } else if (role === 'instructor') {
        navigate('/instructor')
      } else {
        navigate('/dashboard')
      }
    } catch (cause) {
      setError(errorMessage(cause, 'Unable to sign in. Please try again.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Welcome back"
      description="Sign in to continue your learning journey."
      footer={<>New here? <Link to="/register">Create an account</Link></>}
    >
      <form className="form" onSubmit={handleSubmit}>
        <label>
          Email
          <input type="email" name="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
        </label>
        <label>
          Password
          <input type="password" name="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} />
        </label>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="button button-primary" type="submit" disabled={submitting}>
          {submitting ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </AuthLayout>
  )
}

function RegisterPage() {
  const { signUp } = useAuth()
  const { navigate } = useRouter()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [goalId, setGoalId] = useState<number | null>(null)
  const [goals, setGoals] = useState<Goal[]>([])
  const [goalsLoading, setGoalsLoading] = useState(true)
  const [goalsError, setGoalsError] = useState('')
  const [goalListOpen, setGoalListOpen] = useState(false)
  const [termsAccepted, setTermsAccepted] = useState(true)
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function loadGoals() {
    setGoalsLoading(true)
    setGoalsError('')
    try {
      setGoals(await fetchGoals())
    } catch (cause) {
      setGoalsError(errorMessage(cause, 'Could not load learning goals. Please try again.'))
    } finally {
      setGoalsLoading(false)
    }
  }

  useEffect(() => { void loadGoals() }, [])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      if (goalId === null) {
        setError('Choose a learning goal to continue.')
        return
      }
      await signUp({ full_name: name, email, password, goal_id: goalId })
      navigate('/dashboard')
    } catch (cause) {
      setError(errorMessage(cause, 'Unable to create your account. Please try again.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="register-page">
      <header className="register-header">
        <Link className="brand" to="/">CO3103 · Group 6</Link>
        <div className="register-signin">Already have an account? <Link to="/login">Sign in</Link></div>
      </header>
      <div className="register-main">
        <section className="register-intro">
          <p className="register-eyebrow">Get started · Create your account</p>
          <h1>Your programming journey starts here.</h1>
          <p>Tell us what you want to build. We’ll help you choose courses and practice the topics that need attention.</p>
          <p>No programming experience required. Learn at your own pace.</p>
        </section>
        <section className="register-content" aria-labelledby="register-title">
          <h2 id="register-title">Create your account</h2>
          <form className="form register-form" onSubmit={handleSubmit}>
            <div className="register-field-row">
              <label>Full name<input name="full_name" autoComplete="name" placeholder="Maya Chen" required value={name} onChange={(event) => setName(event.target.value)} /></label>
              <label>Email address<input type="email" name="email" autoComplete="email" placeholder="maya.chen@example.com" required value={email} onChange={(event) => setEmail(event.target.value)} /></label>
            </div>
            <label>Password<input type="password" name="password" autoComplete="new-password" minLength={8} title="Use at least 8 characters." required value={password} onChange={(event) => setPassword(event.target.value)} /></label>
            <p className="field-hint password-hint">Use at least 8 characters.</p>

            <fieldset className="goal-fieldset">
              <legend>What do you want to achieve?</legend>
              <p className="field-hint">Choose one programming goal.</p>
              <div className="goal-picker">
                <button className="goal-picker-trigger" type="button" aria-expanded={goalListOpen} aria-controls="goal-options" disabled={goalsLoading} onClick={() => setGoalListOpen((open) => !open)}>
                  <span>{goalsLoading ? 'Loading goals…' : goals.find((goal) => goal.id === goalId)?.title ?? 'Select one learning goal'}</span>
                  <span aria-hidden="true" className={`goal-picker-chevron${goalListOpen ? ' is-open' : ''}`}>⌄</span>
                </button>
                {goalListOpen && (
                  <div className="goal-options" id="goal-options" role="radiogroup" aria-label="Programming goals">
                    {goals.map((goal) => (
                      <label className={`goal-option${goalId === goal.id ? ' is-selected' : ''}`} key={goal.id}>
                        <input type="radio" name="goal_id" value={goal.id} checked={goalId === goal.id} onChange={() => { setGoalId(goal.id); setGoalListOpen(false) }} />
                        <span className="goal-copy"><strong>{goal.title}</strong>{goal.description && <small>{goal.description}</small>}</span>
                      </label>
                    ))}
                  </div>
                )}
                {goalsError && <p className="form-error" role="alert">{goalsError} <button type="button" className="inline-retry" onClick={() => void loadGoals()}>Retry</button></p>}
                {!goalsLoading && !goalsError && goals.length === 0 && <p className="field-hint">No learning goals are available yet. Please try again later.</p>}
              </div>
            </fieldset>

            <label className="terms-option">
              <input type="checkbox" required checked={termsAccepted} onChange={(event) => setTermsAccepted(event.target.checked)} />
              <span>I agree to the Terms of Service and Privacy Policy.</span>
            </label>
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="button button-primary register-submit" type="submit" disabled={submitting || goalsLoading || goals.length === 0 || goalId === null}>
              {submitting ? 'Creating account…' : 'Create account & see my dashboard →'}
            </button>
            <p className="register-disclaimer">Your learning goal personalizes recommendations.</p>
          </form>
        </section>
      </div>
      <footer className="register-footer"><span>CO3103 · Group 6 · Learn programming, one step at a time.</span><span>Help center · Privacy · Terms</span></footer>
    </main>
  )
}

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  const { navigate } = useRouter()

  useEffect(() => {
    if (!loading && !user) navigate('/login')
  }, [loading, user, navigate])

  if (loading || !user) return <main className="centered-message">Checking your session…</main>
  return <>{children}</>
}

// Tab titles follow the page, so a learner with five tabs open can tell them apart.
const SITE_TITLE = 'CO3103 Group 6'
function pageTitle(pathname: string): string {
  const rules: Array<[RegExp, string]> = [
    [/^\/login$/, 'Sign in'],
    [/^\/register$/, 'Create account'],
    [/^\/dashboard$/, 'Dashboard'],
    [/^\/catalog$/, 'Course catalog'],
    [/^\/my-learning$/, 'My learning'],
    [/^\/courses\/\d+\/lessons\//, 'Lesson'],
    [/^\/courses\/\d+\/quiz\//, 'Quiz'],
    [/^\/courses\/\d+\/assignments\//, 'Assignment'],
    [/^\/courses\/\d+/, 'Course'],
    [/^\/admin$/, 'Administration'],
    [/^\/instructor\/courses\/new$/, 'New course'],
    [/^\/instructor\/courses\/\d+\/quiz/, 'Quiz editor'],
    [/^\/instructor\/discussions$/, 'Discussions'],
    [/^\/instructor\/courses\/\d+/, 'Course editor'],
    [/^\/instructor/, 'My courses'],
  ]
  if (pathname === '/' || pathname === '') return SITE_TITLE
  const match = rules.find(([pattern]) => pattern.test(pathname))
  return `${match ? match[1] : 'Page not found'} · ${SITE_TITLE}`
}

function AppRoutes() {
  const { pathname, navigate } = useRouter()
  const { user } = useAuth()

  useEffect(() => {
    document.title = pageTitle(pathname)
  }, [pathname])

  useEffect(() => {
    if ((pathname === '/login' || pathname === '/register') && user) {
      if (user.role === 'admin') navigate('/admin')
      else if (user.role === 'instructor') navigate('/instructor')
      else navigate('/dashboard')
    }
  }, [pathname, user, navigate])

  if (pathname === '/' || pathname === '') return <HomePage />

  if (pathname === '/login' || pathname === '/register') {
    if (user) {
      return null
    }
    return pathname === '/login' ? <LoginPage /> : <RegisterPage />
  }

  if (pathname === '/dashboard') {
    if (!user) return <LoginPage />
    if (user.role === 'admin') {
      return (
        <ProtectedRoute>
          <AdminWorkspace />
        </ProtectedRoute>
      )
    }
    if (user.role === 'instructor') {
      return (
        <ProtectedRoute>
          <InstructorWorkspace />
        </ProtectedRoute>
      )
    }
    return (
      <ProtectedRoute>
        <LearnerScreens />
      </ProtectedRoute>
    )
  }

  if (pathname === '/admin') {
    if (!user) return <LoginPage />
    if (user.role !== 'admin') {
      return (
        <main className="centered-message">
          <h1>403 - Access Denied</h1>
          <p>This area is restricted to Administrators only.</p>
          <Link to="/dashboard">Back to Dashboard</Link>
        </main>
      )
    }
    return (
      <ProtectedRoute>
        <AdminWorkspace />
      </ProtectedRoute>
    )
  }

  if (pathname.startsWith('/instructor')) {
    if (!user) return <LoginPage />
    if (user.role !== 'instructor' && user.role !== 'admin') {
      return (
        <main className="centered-message">
          <h1>403 - Access Denied</h1>
          <p>This area is restricted to Instructors and Administrators.</p>
          <Link to="/dashboard">Back to Dashboard</Link>
        </main>
      )
    }
    return (
      <ProtectedRoute>
        <InstructorWorkspace />
      </ProtectedRoute>
    )
  }

  // Các trang học viên
  if (pathname === '/catalog' || pathname === '/my-learning' || pathname.startsWith('/courses/')) {
    return <ProtectedRoute><LearnerScreens /></ProtectedRoute>
  }

  return (
    <main className="centered-message">
      <h1>Page not found</h1>
      <Link to="/">Return home</Link>
    </main>
  )
}

function App() {
  return (
    <Router>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </Router>
  )
}

export default App