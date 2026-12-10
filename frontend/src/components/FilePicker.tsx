import { forwardRef, useId, useState } from 'react'
import { Icon } from './Icon'
import styles from './FilePicker.module.css'

type Props = { label?: string; accept?: string; disabled?: boolean; onChange: (file: File | null) => void; ariaLabel?: string; fileName?: string | null }

/**
 * A file input that reads the same in every browser language. The native input stays in the page
 * (visually hidden) so keyboard, screen readers and drag-free selection keep working.
 */
export const FilePicker = forwardRef<HTMLInputElement, Props>(function FilePicker({ label = 'Choose file', accept, disabled, onChange, ariaLabel, fileName }, ref) {
  const id = useId()
  const [picked, setPicked] = useState('')
  // A parent that clears its file after an upload passes fileName, so the label never shows a stale name.
  const name = fileName === undefined ? picked : fileName ?? ''
  return (
    <div className={`${styles.picker} ${disabled ? styles.disabled : ''}`}>
      <input
        ref={ref}
        id={id}
        className={styles.input}
        type="file"
        accept={accept}
        disabled={disabled}
        aria-label={ariaLabel}
        onChange={(event) => { const file = event.target.files?.[0] ?? null; setPicked(file?.name ?? ''); onChange(file) }}
      />
      <label htmlFor={id} className={styles.button}><Icon name="upload" size={14} />{label}</label>
      <span className={`${styles.name} ${name ? styles.chosen : ''}`}>{name || 'No file chosen'}</span>
    </div>
  )
})
