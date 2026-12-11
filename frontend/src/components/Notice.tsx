import type { ReactNode } from 'react'
import { Icon } from './Icon'
import styles from './Notice.module.css'

/** Inline message under a form or above a table. Errors are announced at once, successes politely. */
export function Notice({ tone, children, compact = false }: { tone: 'error' | 'success'; children: ReactNode; compact?: boolean }) {
  return (
    <div className={`${styles.notice} ${styles[tone]} ${compact ? styles.compact : ''}`} role={tone === 'error' ? 'alert' : 'status'}>
      <Icon name={tone === 'error' ? 'alert' : 'check'} />
      <div>{children}</div>
    </div>
  )
}
