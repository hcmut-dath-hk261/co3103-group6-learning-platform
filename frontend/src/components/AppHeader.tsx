import type { ReactNode } from 'react'
import { useAuth } from '../auth'
import { Link, useRouter } from '../router'
import styles from './AppHeader.module.css'

type NavItem = { label: string; to: string; match: (pathname: string) => boolean }

const isLearningActivity = (p: string) => /^\/courses\/\d+\/(lessons|quiz|assignments)\//.test(p)

const NAV: Record<string, NavItem[]> = {
  learner: [
    { label: 'Dashboard', to: '/dashboard', match: (p) => p === '/dashboard' },
    { label: 'Course catalog', to: '/catalog', match: (p) => p === '/catalog' || (p.startsWith('/courses/') && !isLearningActivity(p)) },
    { label: 'My learning', to: '/my-learning', match: (p) => p === '/my-learning' || isLearningActivity(p) },
  ],
  instructor: [
    { label: 'My courses', to: '/instructor', match: (p) => p === '/dashboard' || p === '/instructor' || p.startsWith('/instructor/courses') },
    { label: 'Discussions', to: '/instructor/discussions', match: (p) => p === '/instructor/discussions' },
    { label: 'Course catalog', to: '/catalog', match: (p) => p === '/catalog' || p.startsWith('/courses/') },
  ],
  admin: [
    { label: 'Administration', to: '/admin', match: (p) => p === '/admin' || p === '/dashboard' },
    { label: 'Course authoring', to: '/instructor', match: (p) => p.startsWith('/instructor') },
    { label: 'Course catalog', to: '/catalog', match: (p) => p === '/catalog' || p.startsWith('/courses/') },
  ],
}

const ROLE_LABEL: Record<string, string> = { instructor: 'Instructor', admin: 'Admin' }

/** One header for every role: same brand, same placement, nav items chosen by role. */
export function AppHeader({ bell }: { bell?: ReactNode }) {
  const { user, signOut } = useAuth()
  const { pathname, navigate } = useRouter()
  const role = user?.role ?? 'learner'
  const items = NAV[role] ?? NAV.learner
  const name = user?.full_name ?? 'Account'

  return (
    <header className={styles.header}>
      <Link className={styles.brand} to="/dashboard">
        <span className={styles.brandMark} aria-hidden="true">C</span>
        <span>CO3103 · Group 6</span>
        {ROLE_LABEL[role] && <span className={styles.role}>{ROLE_LABEL[role]}</span>}
      </Link>
      <nav className={styles.nav} aria-label="Main navigation">
        {items.map((item) => (
          <Link key={item.to} to={item.to} className={item.match(pathname) ? styles.active : undefined} aria-current={item.match(pathname) ? 'page' : undefined}>
            {item.label}
          </Link>
        ))}
      </nav>
      <div className={styles.profile}>
        {bell}
        <span className={styles.avatar} aria-hidden="true">{name.slice(0, 1).toUpperCase()}</span>
        <span className={styles.name}>{name}</span>
        <button className={styles.signOut} type="button" onClick={() => { void signOut(); navigate('/') }}>Sign out</button>
      </div>
    </header>
  )
}
