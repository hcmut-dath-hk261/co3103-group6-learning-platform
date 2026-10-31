import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { fetchCurrentUser, login as apiLogin, register as apiRegister, type Learner } from './api'

const SESSION_KEY = 'co3103.auth.session'
type StoredSession = { access_token: string }
type AuthContextValue = {
  user: Learner | null
  loading: boolean
  signIn: (input: { email: string; password: string }) => Promise<Learner>
  signUp: (input: { full_name: string; email: string; password: string; goal_id: number }) => Promise<void>
  signOut: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

function getStoredToken() {
  try {
    return (JSON.parse(localStorage.getItem(SESSION_KEY) ?? 'null') as StoredSession | null)?.access_token ?? null
  } catch {
    return null
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(getStoredToken)
  const [user, setUser] = useState<Learner | null>(null)
  const [loading, setLoading] = useState(Boolean(token))

  useEffect(() => {
    if (!token) return
    let active = true
    fetchCurrentUser(token)
      .then((currentUser) => { if (active) setUser(currentUser) })
      .catch(() => {
        if (active) {
          localStorage.removeItem(SESSION_KEY)
          setToken(null)
          setUser(null)
          setLoading(false)
        }
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token])

  const acceptSession = useCallback((session: { access_token: string; user: Learner }) => {
    localStorage.setItem(SESSION_KEY, JSON.stringify({ access_token: session.access_token }))
    setUser(session.user)
    setToken(session.access_token)
    setLoading(false)
    return session.user
  }, [])

  const signIn = useCallback(async (input: { email: string; password: string }) => acceptSession(await apiLogin(input)), [acceptSession])

  const signUp = useCallback(async (input: { full_name: string; email: string; password: string; goal_id: number }) => {
    acceptSession(await apiRegister(input))
  }, [acceptSession])

  const signOut = useCallback(() => {
    localStorage.removeItem(SESSION_KEY)
    setToken(null)
    setUser(null)
  }, [])

  const value = useMemo(() => ({ user, loading, signIn, signUp, signOut }), [user, loading, signIn, signUp, signOut])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside AuthProvider')
  return value
}
