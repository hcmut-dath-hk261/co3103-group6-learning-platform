import styles from './CourseArt.module.css'

const TONES = ['', styles.tone1, styles.tone2]

/** The cover every course card shares, learner and instructor alike: level, main topic and a quiet shape. */
export function CourseArt({ id, level, topic, className = '' }: { id: number; level: string; topic?: string; className?: string }) {
  return (
    <div className={`${styles.art} ${TONES[id % TONES.length]} ${className}`}>
      <span className={styles.badge}>{level}</span>
      <div className={styles.shape} aria-hidden="true"><span /></div>
      <span className={styles.label}>{topic ?? 'Programming'}</span>
    </div>
  )
}
