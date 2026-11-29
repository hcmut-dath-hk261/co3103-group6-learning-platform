export type Health = { status: string; database: string }
export type Goal = { id: number; slug: string; title: string; description: string }
export type Learner = {
  id: number
  email: string
  full_name: string
  role: 'learner' | 'instructor' | 'admin'
  status: 'active' | 'suspended'
  goal_id: number | null
  created_at: string
}
export type AuthSession = { access_token: string; token_type: 'bearer'; user: Learner }
type FastApiValidationError = { loc?: Array<string | number>; msg?: string }
export type ApiErrorBody = {
  error?: { code?: string; message?: string; fields?: Record<string, string> }
  detail?: string | FastApiValidationError[]
}

export class ApiError extends Error {
  code: string
  fields?: Record<string, string>
  status?: number

  constructor(message: string, code = 'request_failed', fields?: Record<string, string>, status?: number) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.fields = fields
    this.status = status
  }
}

export function errorMessage(cause: unknown, fallback: string) {
  return cause instanceof Error && cause.message ? cause.message : fallback
}

type MockAccount = {
  user: Learner
  password_salt: string
  password_hash: string
}

const MOCK_ACCOUNTS_KEY = 'co3103.mock.accounts'
const MOCK_ITERATIONS = 120_000
const SESSION_KEY = 'co3103.auth.session'
// The backend auth routes are the default. Set VITE_AUTH_API_MODE=mock to try the screens without a backend.
export const useMockAuth = import.meta.env.VITE_AUTH_API_MODE === 'mock'

const mockGoals: Goal[] = [
  { id: 1, slug: 'python-basics', title: 'Learn Python from scratch', description: '' },
  { id: 2, slug: 'python-intermediate', title: 'Write real Python programs', description: '' },
  { id: 3, slug: 'sql-design', title: 'Design and tune a database', description: '' },
  { id: 4, slug: 'sql-fundamentals', title: 'Query data with SQL', description: '' },
  { id: 5, slug: 'web-fastapi', title: 'Build APIs with FastAPI', description: '' },
  { id: 6, slug: 'web-flask-django', title: 'Build web apps with Flask or Django', description: '' },
]

function readMockAccounts(): MockAccount[] {
  try {
    const stored = JSON.parse(localStorage.getItem(MOCK_ACCOUNTS_KEY) ?? '[]') as unknown
    return Array.isArray(stored) ? stored as MockAccount[] : []
  } catch {
    return []
  }
}

function toHex(bytes: Uint8Array) {
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
}

async function hashPassword(password: string, salt: Uint8Array) {
  if (!globalThis.crypto?.subtle) throw new Error('Password hashing is unavailable in this browser context.')
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveBits'])
  const hash = await crypto.subtle.deriveBits(
    { name: 'PBKDF2', salt: salt.buffer.slice(salt.byteOffset, salt.byteOffset + salt.byteLength) as ArrayBuffer, iterations: MOCK_ITERATIONS, hash: 'SHA-256' },
    key,
    256,
  )
  return toHex(new Uint8Array(hash))
}

function mockError(code: string, message: string, status: number, fields?: Record<string, string>): never {
  throw new ApiError(message, code, fields, status)
}

function validateRegistration(input: { full_name: string; email: string; password: string; goal_id: number }) {
  const fields: Record<string, string> = {}
  if (!input.full_name.trim() || input.full_name.trim().length > 120) fields.full_name = 'Enter a name between 1 and 120 characters.'
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(input.email)) fields.email = 'Enter a valid email address.'
  if (input.password.length < 8) fields.password = 'Use at least 8 characters.'
  if (!Number.isInteger(input.goal_id) || input.goal_id < 1) {
    fields.goal_id = 'Choose a valid learning goal.'
  }
  if (Object.keys(fields).length > 0) mockError('validation_error', 'Please check the registration details.', 422, fields)
}

async function mockRegister(input: { full_name: string; email: string; password: string; goal_id: number }): Promise<AuthSession> {
  validateRegistration(input)
  const accounts = readMockAccounts()
  const email = input.email.trim().toLowerCase()
  if (accounts.some((account) => account.user.email.toLowerCase() === email)) {
    return mockError('email_taken', 'An account with this email already exists.', 409)
  }

  const salt = crypto.getRandomValues(new Uint8Array(16))
  const user: Learner = {
    id: accounts.reduce((maxId, account) => Math.max(maxId, account.user.id), 0) + 1,
    email,
    full_name: input.full_name.trim(),
    role: 'learner',
    status: 'active',
    goal_id: input.goal_id,
    created_at: new Date().toISOString(),
  }
  accounts.push({ user, password_salt: toHex(salt), password_hash: await hashPassword(input.password, salt) })
  localStorage.setItem(MOCK_ACCOUNTS_KEY, JSON.stringify(accounts))
  return { access_token: `dev-${user.id}`, token_type: 'bearer', user }
}

async function mockLogin(input: { email: string; password: string }): Promise<AuthSession> {
  const fields: Record<string, string> = {}
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(input.email)) fields.email = 'Enter a valid email address.'
  if (!input.password) fields.password = 'Enter your password.'
  if (Object.keys(fields).length > 0) mockError('validation_error', 'Please check your login details.', 422, fields)

  const account = readMockAccounts().find((item) => item.user.email.toLowerCase() === input.email.trim().toLowerCase())
  if (!account || await hashPassword(input.password, Uint8Array.from(account.password_salt.match(/.{2}/g)?.map((byte) => Number.parseInt(byte, 16)) ?? [])) !== account.password_hash) {
    return mockError('wrong_credentials', 'Email or password is incorrect.', 401)
  }
  if (account.user.status === 'suspended') return mockError('account_suspended', 'This account is suspended.', 403)
  return { access_token: `dev-${account.user.id}`, token_type: 'bearer', user: account.user }
}

async function mockFetchCurrentUser(token: string): Promise<Learner> {
  const match = /^dev-(\d+)$/.exec(token)
  const userId = match ? Number(match[1]) : NaN
  const user = readMockAccounts().find((account) => account.user.id === userId)?.user
  if (!user) return mockError('invalid_token', 'The session token is invalid.', 401)
  if (user.status === 'suspended') return mockError('account_suspended', 'This account is suspended.', 403)
  return user
}

function getStoredToken() {
  try {
    return (JSON.parse(localStorage.getItem(SESSION_KEY) ?? 'null') as { access_token?: string } | null)?.access_token
  } catch {
    return undefined
  }
}

export async function request<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  const accessToken = token ?? getStoredToken()
 if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (accessToken && !headers.has('Authorization')) headers.set('Authorization', `Bearer ${accessToken}`)
 
  const response = await fetch(path, { ...options, headers })
  const payload = (await response.json().catch(() => ({}))) as T & ApiErrorBody
  if (!response.ok) {
    const error = payload.error
    const detail = payload.detail
    const fastApiMessage = typeof detail === 'string'
      ? detail
      : detail?.map((item) => item.msg).filter((message): message is string => Boolean(message)).join(' ')
    const message = error?.message
      ?? (response.status === 404
        ? 'This API endpoint is not available in the current backend.'
        : fastApiMessage || `The server returned an error (${response.status}).`)
    throw new ApiError(message, error?.code ?? 'request_failed', error?.fields, response.status)
  }
  return payload
}

export async function fetchHealth(): Promise<Health> {
  return request<Health>('/api/health')
}

export async function fetchGoals(): Promise<Goal[]> {
  if (useMockAuth) return mockGoals
  return request<Goal[]>('/api/goals')
}

export async function register(input: { full_name: string; email: string; password: string; goal_id: number }): Promise<AuthSession> {
  if (useMockAuth) return mockRegister(input)
  return request<AuthSession>('/api/auth/register', { method: 'POST', body: JSON.stringify(input) })
}

export async function login(input: { email: string; password: string }): Promise<AuthSession> {
  if (useMockAuth) return mockLogin(input)
  return request<AuthSession>('/api/auth/login', { method: 'POST', body: JSON.stringify(input) })
}

export async function fetchCurrentUser(token: string): Promise<Learner> {
  if (useMockAuth) return mockFetchCurrentUser(token)
  return request<Learner>('/api/me', {}, token)
}
