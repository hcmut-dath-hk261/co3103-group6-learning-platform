import { useState, useEffect } from 'react';
import { courseService, type AttemptOut } from '../../services/courseService';
import { formatDateTime } from '../../format'
import { Icon } from '../../components/Icon'

export function SubmissionGrading({ assessmentId }: { assessmentId: number | string }) {
  const [attempts, setAttempts] = useState<AttemptOut[]>([]);
  const [grades, setGrades] = useState<{
    [id: number]: { score: string; max_score: string; feedback: string };
  }>({});
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<'submitted' | 'graded' | 'all'>('submitted');

  const fetchAttempts = async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const items = await courseService.getAssessmentAttempts(assessmentId);
      setAttempts(items);

      const initialGrades: {
        [id: number]: { score: string; max_score: string; feedback: string };
      } = {};
      items.forEach((att) => {
        initialGrades[att.id] = {
          score: att.score !== null ? String(att.score) : '',
          max_score: att.max_score !== null ? String(att.max_score) : '10',
          feedback: att.feedback || '',
        };
      });
      setGrades(initialGrades);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to load student submissions.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (assessmentId) fetchAttempts();
  }, [assessmentId]);

  const handleSaveGrade = async (attemptId: number) => {
    const input = grades[attemptId];
    if (!input || input.score === '') {
      setErrorMessage('Please enter a score before saving.');
      return;
    }

    const numScore = parseFloat(input.score);
    const numMaxScore = parseFloat(input.max_score || '10');

    if (isNaN(numMaxScore) || numMaxScore <= 0) {
      setErrorMessage('Max score must be greater than 0.');
      return;
    }

    if (isNaN(numScore) || numScore < 0 || numScore > numMaxScore) {
      setErrorMessage(`Score must be a valid number between 0 and ${numMaxScore}.`);
      return;
    }

    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await courseService.gradeAttempt(attemptId, {
        score: numScore,
        max_score: numMaxScore,
        feedback: input.feedback || '',
      });
      setSuccessMessage(`Grade and feedback saved for submission #${attemptId}.`);
      fetchAttempts();
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to save grade.');
    }
  };

  const handleDownloadFile = async (attempt: AttemptOut) => {
    setErrorMessage(null);
    try {
      await courseService.downloadAttemptFile(
        attempt.id,
        attempt.file_name || `attempt_${attempt.id}_file`
      );
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to download submission file.');
    }
  };

  const visibleAttempts = attempts.filter((att) => {
    const status = (att as AttemptOut & { status?: string }).status;
    if (status === 'in_progress') return false;
    if (statusFilter === 'all') return true;
    return !status || status === statusFilter;
  });

  return (

    <div style={{ background: 'var(--sheet)', padding: 24, borderRadius: 8, border: '1px solid var(--rule)' }}>
      <h3 style={{ marginTop: 0, marginBottom: 16 }}>Submission Grading</h3>

      <div style={{ marginBottom: 16 }}>
        <select
          aria-label="Filter submissions by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as 'submitted' | 'graded' | 'all')}
          style={{ padding: '6px 12px', borderRadius: 4, border: '1px solid var(--rule-strong)', background: 'var(--sheet)' }}
        >
          <option value="submitted">Pending Grading (Submitted)</option>
          <option value="graded">Graded (Read-only)</option>
          <option value="all">All Submitted &amp; Graded</option>
        </select>
      </div>

      {errorMessage && (
        <div
          role="alert"
          style={{ background: 'var(--danger-wash)', border: '1px solid var(--danger)', color: 'var(--danger-deep)', padding: '10px 14px', borderRadius: 6, marginBottom: 16 }}
        >
          <Icon name="alert" /> {errorMessage}
        </div>
      )}

      {successMessage && (
        <div
          role="status"
          style={{ background: 'var(--ok-wash)', border: '1px solid var(--ok)', color: 'var(--ok-deep)', padding: '10px 14px', borderRadius: 6, marginBottom: 16 }}
        >
          <Icon name="check" /> {successMessage}
        </div>
      )}

      {loading ? (
        <p style={{ color: 'var(--ink-faint)' }}>Loading submissions...</p>
      ) : visibleAttempts.length === 0 ? (
        <p style={{ color: 'var(--ink-faint)', fontStyle: 'italic' }}>No student submissions found for this assessment.</p>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
          <thead>
            <tr style={{ background: 'var(--sheet-tint)', borderBottom: '2px solid var(--rule)', color: 'var(--ink-soft)', fontSize: '0.875rem' }}>
              <th style={{ padding: '12px' }}>Learner</th>
              <th style={{ padding: '12px' }}>Submitted At</th>
              <th style={{ padding: '12px' }}>Submission File</th>
              <th style={{ padding: '12px', width: 90 }}>Score</th>
              <th style={{ padding: '12px', width: 90 }}>Max</th>
              <th style={{ padding: '12px' }}>Feedback</th>
              <th style={{ padding: '12px', textAlign: 'center' }}>Action</th>
            </tr>
          </thead>
          <tbody>
            {visibleAttempts.map((att) => {
              const isGraded = (att as AttemptOut & { status?: string }).status === 'graded';
              return (
                <tr key={att.id} style={{ borderBottom: '1px solid var(--sheet-sunk)' }}>
                  <td style={{ padding: '12px' }}>
                    <div style={{ fontWeight: 500 }}>
                      {att.learner_name || `Learner #${att.learner_id || att.user_id || att.id}`}
                    </div>
                    {att.learner_email && <small style={{ color: 'var(--ink-faint)' }}>{att.learner_email}</small>}
                  </td>
                  <td style={{ padding: '12px', fontSize: '0.85rem', color: 'var(--ink-faint)' }}>
                    {att.submitted_at ? formatDateTime(att.submitted_at) : '—'}
                  </td>
                  <td style={{ padding: '12px' }}>
                    {att.file_name ? (
                      <button
                        type="button"
                        onClick={() => handleDownloadFile(att)}
                        style={{
                          background: 'none',
                          border: 'none',
                          padding: 0,
                          color: 'var(--accent)',
                          textDecoration: 'underline',
                          cursor: 'pointer',
                          fontSize: '0.9rem',
                        }}
                      >
                        <Icon name="download" /> {att.file_name}
                      </button>
                    ) : (
                      <span style={{ color: 'var(--ink-ghost)', fontSize: '0.85rem' }}>No file</span>
                    )}
                  </td>
                  <td style={{ padding: '12px' }}>
                    <input
                      type="number"
                      step="0.25"
                      min="0"
                      disabled={isGraded}
                      aria-label={`Score for attempt ${att.id}`}
                      value={grades[att.id]?.score ?? ''}
                      onChange={(e) =>
                        setGrades({
                          ...grades,
                          [att.id]: { ...grades[att.id], score: e.target.value },
                        })
                      }
                      style={{ width: '70px', padding: '6px', border: '1px solid var(--rule-strong)', borderRadius: 4, background: isGraded ? 'var(--sheet-tint)' : 'var(--sheet)' }}
                    />
                  </td>
                  <td style={{ padding: '12px' }}>
                    <input
                      type="number"
                      step="1"
                      min="1"
                      disabled={isGraded}
                      aria-label={`Max score for attempt ${att.id}`}
                      value={grades[att.id]?.max_score ?? '10'}
                      onChange={(e) =>
                        setGrades({
                          ...grades,
                          [att.id]: { ...grades[att.id], max_score: e.target.value },
                        })
                      }
                      style={{ width: '70px', padding: '6px', border: '1px solid var(--rule-strong)', borderRadius: 4, background: isGraded ? 'var(--sheet-tint)' : 'var(--sheet)' }}
                    />
                  </td>
                  <td style={{ padding: '12px' }}>
                    <input
                      type="text"
                      disabled={isGraded}
                      placeholder="Enter feedback for learner..."
                      aria-label={`Feedback for attempt ${att.id}`}
                      value={grades[att.id]?.feedback ?? ''}
                      onChange={(e) =>
                        setGrades({
                          ...grades,
                          [att.id]: { ...grades[att.id], feedback: e.target.value },
                        })
                      }
                      style={{ width: '100%', padding: '6px 10px', border: '1px solid var(--rule-strong)', borderRadius: 4, background: isGraded ? 'var(--sheet-tint)' : 'var(--sheet)' }}
                    />
                  </td>
                  <td style={{ padding: '12px', textAlign: 'center' }}>
                    {isGraded ? (
                      <span style={{ background: 'var(--ok-wash)', color: 'var(--ok-deep)', padding: '4px 10px', borderRadius: 4, fontSize: '0.8rem', fontWeight: 600 }}>
                        Graded
                      </span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => handleSaveGrade(att.id)}
                        style={{
                          background: 'var(--ok-deep)',
                          color: 'var(--sheet)',
                          border: 'none',
                          padding: '6px 12px',
                          borderRadius: 4,
                          cursor: 'pointer',
                          fontSize: '0.85rem',
                          fontWeight: 500,
                        }}
                      >
                        Save Grade
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}