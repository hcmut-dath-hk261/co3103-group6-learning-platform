import { useCallback, useEffect, useRef, useState } from 'react'
import Modal from './Modal'
import { createContentReport, type ReportTarget } from '../services/interactionService'
import styles from './ContentReportAction.module.css'

export function ContentReportAction({ targetType, targetId, targetLabel }: { targetType: ReportTarget; targetId: number; targetLabel: string }) {
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const close = useCallback(() => {
    if (busy) return
    setOpen(false)
    setError('')
  }, [busy])

  useEffect(() => {
    if (open) inputRef.current?.focus()
  }, [open])

  async function submit() {
    const trimmed = reason.trim()
    if (busy) return
    if (!trimmed) { setError('Enter a reason for this report.'); return }
    if (trimmed.length > 1000) { setError('Keep the reason to 1,000 characters or fewer.'); return }
    setBusy(true)
    setError('')
    try {
      await createContentReport({ target_type: targetType, target_id: targetId, reason: trimmed })
      setMessage(`Report submitted for ${targetLabel}.`)
      setReason('')
      setOpen(false)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not submit this report.')
    } finally {
      setBusy(false)
    }
  }

  return <>
    <button type="button" className={styles.trigger} onClick={() => { setMessage(''); setError(''); setOpen(true) }}>Report</button>
    {message && <span className={styles.success} role="status">{message}</span>}
    <Modal isOpen={open} onClose={close} onConfirm={() => void submit()} title={`Report ${targetLabel}`} confirmText={busy ? 'Submitting…' : 'Submit report'} cancelText="Cancel" closeOnBackdrop={!busy}>
      <label className={styles.label} htmlFor={`report-reason-${targetType}-${targetId}`}>Why are you reporting this {targetType}?</label>
      <textarea className={styles.reportTextarea} ref={inputRef} id={`report-reason-${targetType}-${targetId}`} value={reason} maxLength={1000} rows={5} onChange={(event) => setReason(event.target.value)} aria-describedby={`report-count-${targetType}-${targetId}`} />
      <div className={styles.formFooter}><span id={`report-count-${targetType}-${targetId}`}>{reason.length}/1000</span>{error && <span className={styles.error} role="alert">{error}</span>}</div>
    </Modal>
  </>
}
