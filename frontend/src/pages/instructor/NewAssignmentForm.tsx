import { useState, type FormEvent } from 'react';
import FormInput from '../../components/FormInput';
import Button from '../../components/Button';
import { Notice } from '../../components/Notice';
import { errorMessage } from '../../api';
import { courseService, type AssessmentOut } from '../../services/courseService';
import type { ChapterOut } from '../../types/course';
import styles from './InstructorWorkspace.module.css';

type Props = {
  courseId: number;
  chapters: ChapterOut[];
  onCreated: (assignment: AssessmentOut) => void;
  onCancel: () => void;
};

/** Sets a file-upload assignment on a course. Learners see it in the course outline once it is published. */
export function NewAssignmentForm({ courseId, chapters, onCreated, onCancel }: Props) {
  const [title, setTitle] = useState('');
  const [instructions, setInstructions] = useState('');
  const [chapterId, setChapterId] = useState<string>('');
  const [dueAt, setDueAt] = useState('');
  const [maxAttempts, setMaxAttempts] = useState<string>('');
  const [publish, setPublish] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (saving) return;
    if (!title.trim()) {
      setError('Give the assignment a title.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const created = await courseService.createAssignment(courseId, {
        title: title.trim(),
        instructions: instructions.trim(),
        chapter_id: chapterId ? Number(chapterId) : null,
        // datetime-local has no zone; reading it as local time keeps the deadline the instructor picked.
        due_at: dueAt ? new Date(dueAt).toISOString() : null,
        max_attempts: maxAttempts ? Number(maxAttempts) : null,
        is_published: publish,
      });
      onCreated(created);
    } catch (cause) {
      setError(errorMessage(cause, 'Could not create the assignment.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className={styles.formCard} onSubmit={(event) => void submit(event)} style={{ marginBottom: 24 }} noValidate>
      <h2 className={styles.formCardTitle}>New assignment</h2>
      {error && <Notice tone="error" compact>{error}</Notice>}

      <FormInput label="Title" name="assignment_title" value={title} required maxLength={200}
        placeholder="For example: Build a to-do list API"
        onChange={(e) => { setTitle(e.target.value); setError(''); }} />

      <FormInput label="Instructions" name="assignment_instructions" type="textarea" value={instructions}
        placeholder="What to build, what to upload, how it will be graded"
        onChange={(e) => setInstructions(e.target.value)} />

      <div className={styles.threeColRow}>
        <FormInput label="Chapter" name="assignment_chapter" type="select" value={chapterId}
          placeholder="Whole course" options={chapters.map((c) => ({ value: c.id, label: c.title }))}
          onChange={(e) => setChapterId(e.target.value)} />
        <FormInput label="Due" name="assignment_due" type="datetime-local" value={dueAt}
          helperText="Optional" onChange={(e) => setDueAt(e.target.value)} />
        <FormInput label="Attempts allowed" name="assignment_attempts" type="number" value={maxAttempts} min={1}
          helperText="Leave empty for unlimited" onChange={(e) => setMaxAttempts(e.target.value)} />
      </div>

      <label style={{ display: 'flex', alignItems: 'center', gap: 8, margin: '4px 0 16px', fontSize: '0.875rem', color: 'var(--ink-soft)' }}>
        <input type="checkbox" checked={publish} onChange={(e) => setPublish(e.target.checked)} />
        Publish now so learners can submit
      </label>

      <div className={styles.actionRow}>
        <Button variant="secondary" onClick={onCancel} disabled={saving}>Cancel</Button>
        <Button type="submit" disabled={saving}>{saving ? 'Creating…' : 'Create assignment'}</Button>
      </div>
    </form>
  );
}
