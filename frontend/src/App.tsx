import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { ApiError, fetchGoals, fetchHealth, type Goal, type Health } from './api'
import { AuthProvider, useAuth } from './auth'
import { Link, Router, useRouter } from './router'
import { InstructorCoursesPage } from './pages/instructor/InstructorCoursesPage'
import { InstructorWorkspace } from './pages/instructor' 
import { LearnerScreens } from './LearnerScreens'

function HomePage() {
  const [health, setHealth] = useState<Health | null>(null)

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => undefined)
  }, [])

  return (
    <AuthLayout title="Learn programming at your own pace" description="Sign in to continue learning, or create an account and choose a goal to get started."
      footer="CO3103 · Group 6">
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
      await signIn({ email, password })
      navigate('/dashboard')
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Unable to sign in. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout title="Welcome back" description="Sign in to continue your learning journey."
      footer={<>New here? <Link to="/register">Create an account</Link></>}>
      <form className="form" onSubmit={handleSubmit}>
        <label>Email<input type="email" name="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} /></label>
        <label>Password<input type="password" name="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} /></label>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="button button-primary" type="submit" disabled={submitting}>{submitting ? 'Signing in…' : 'Sign in'}</button>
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
      setGoalsError(cause instanceof ApiError ? cause.message : 'Could not load learning goals. Please try again.')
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
      if (goalId === null) return
      await signUp({ full_name: name, email, password, goal_id: goalId })
      navigate('/dashboard')
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Unable to create your account. Please try again.')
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
          <p>No programming experience required. Learn at your own pace, and change your goals anytime.</p>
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
                <button className="goal-picker-trigger" type="button" aria-expanded={goalListOpen} aria-controls="goal-options" disabled={goalsLoading || goals.length === 0} onClick={() => setGoalListOpen((open) => !open)}>
                  <span>{goalsLoading ? 'Loading goals…' : goals.find((goal) => goal.id === goalId)?.title ?? 'Select one learning goal'}</span>
                  <span aria-hidden="true" className={`goal-picker-chevron${goalListOpen ? ' is-open' : ''}`}>⌄</span>
                </button>
                {goalListOpen && <div className="goal-options" id="goal-options" role="radiogroup" aria-label="Programming goals">
                  {goals.map((goal) => (
                    <label className={`goal-option${goalId === goal.id ? ' is-selected' : ''}`} key={goal.id}>
                      <input type="radio" name="goal_id" value={goal.id} checked={goalId === goal.id} onChange={() => { setGoalId(goal.id); setGoalListOpen(false) }} />
                      <span className="goal-copy"><strong>{goal.title}</strong>{goal.description && <small>{goal.description}</small>}</span>
                    </label>
                  ))}
                </div>}
                {goalsError && <p className="form-error" role="alert">{goalsError} <button type="button" className="inline-retry" onClick={() => void loadGoals()}>Retry</button></p>}
                {!goalsLoading && !goalsError && goals.length === 0 && <p className="field-hint">No learning goals are available yet.</p>}
              </div>
            </fieldset>

            <label className="terms-option"><input type="checkbox" required checked={termsAccepted} onChange={(event) => setTermsAccepted(event.target.checked)} /><span>I agree to the Terms of Service and Privacy Policy.</span></label>
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="button button-primary register-submit" type="submit" disabled={submitting || goalId === null}>{submitting ? 'Creating account…' : 'Create account & see my dashboard →'}</button>
            <p className="register-disclaimer">Your learning goal personalizes recommendations. You can edit it in your profile.</p>
          </form>
        </section>
      </div>
      <footer className="register-footer"><span>CO3103 · Group 6 · Learn programming, one step at a time.</span><span>Help center · Privacy · Terms</span></footer>
    </main>
  )
}

function LearnerLayout({ children }: { children: ReactNode }) {
  const { user, signOut } = useAuth()
  const { navigate } = useRouter()

  function handleSignOut() {
    signOut()
    navigate('/')
  }

  return (
    <div className="learner-shell">
      <header className="learner-header">
        <Link className="brand" to="/dashboard">CO3103 · Group 6</Link>
        <nav aria-label="Learner navigation">
          <Link to="/dashboard">Dashboard</Link>
          <button className="text-button" type="button" onClick={handleSignOut}>Sign out</button>
        </nav>
      </header>
      <main className="learner-content">{children}</main>
      <footer className="learner-footer">Signed in as {user?.email}</footer>
    </div>
  )
}

function DashboardPage() {
  const { user } = useAuth()
  const [goals, setGoals] = useState<Goal[]>([])
  useEffect(() => { fetchGoals().then(setGoals).catch(() => undefined) }, [])
  const selectedGoal = goals.find((goal) => goal.id === user?.goal_id)?.title
  return (
    <LearnerLayout>
      <section className="dashboard-card">
        <p className="eyebrow">Learner dashboard</p>
        <h1>Welcome, {user?.full_name}</h1>
        <p>Your learning goal</p>
        <strong>{selectedGoal ?? (user?.goal_id != null ? `Goal #${user.goal_id}` : 'No goal selected')}</strong>
      </section>
    </LearnerLayout>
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

function AppRoutes() {
  const { pathname } = useRouter()
  const { user } = useAuth()

  if (pathname === '/' || pathname === '') return <HomePage />
if (pathname === '/login') return user ? <ProtectedRoute><LearnerScreens /></ProtectedRoute> : <LoginPage />
  if (pathname === '/register') return user ? <ProtectedRoute><LearnerScreens /></ProtectedRoute> : <RegisterPage />
  if (pathname === '/dashboard' || pathname === '/catalog' || pathname === '/my-learning' || pathname.startsWith('/courses/')) {
    return <ProtectedRoute><LearnerScreens /></ProtectedRoute>
  }

  if (pathname.startsWith('/instructor')) {
    if (!user) return <LoginPage />
    if (user.role !== 'instructor' && user.role !== 'admin') {
      return (
        <main className="centered-message">
          <h1>403 - Quyền truy cập bị từ chối</h1>
          <p>Khu vực này chỉ dành cho Giảng viên hoặc Quản trị viên.</p>
          <Link to="/dashboard">Quay về Dashboard</Link>
        </main>
      )
    }
    return (
      <ProtectedRoute>
        <InstructorWorkspace />
      </ProtectedRoute>
    )
  }
  
  return <main className="centered-message"><h1>Page not found</h1><Link to="/">Return home</Link></main>
}

function App() {
  return <Router><AuthProvider><AppRoutes /></AuthProvider></Router>
}

export default App
