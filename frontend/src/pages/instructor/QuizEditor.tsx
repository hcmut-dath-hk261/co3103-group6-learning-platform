import React, { useState, useEffect, useCallback } from 'react';
import { FormInput } from '../../components';
import type { QuizOut, QuizQuestion } from '../../types/assessment';
import type { TopicOut } from '../../types/course';
import { courseService } from '../../services/courseService';
import { errorMessage } from '../../api';
import styles from './InstructorWorkspace.module.css';
import Toast from '../../components/Toast';

interface QuizEditorProps {
  courseId: number;
  onBack: () => void;
}

export const QuizEditor: React.FC<QuizEditorProps> = ({ courseId, onBack }) => {
  const [quiz, setQuiz] = useState<QuizOut | null>(null);
  const [topics, setTopics] = useState<TopicOut[]>([]);
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const hideSaved = useCallback(() => setSaved(false), []);

  useEffect(() => {
    Promise.all([
      courseService.getCourseQuiz(courseId),
      courseService.getTopics()
    ]).then(([q, t]) => {
      setQuiz(q);
      setTopics(t);
    }).catch((cause) => setError(errorMessage(cause, 'Could not load the quiz.')));
  }, [courseId]);

  const handleAddQuestion = () => {
    if (!quiz) return;
    // Id âm đánh dấu câu chưa lưu; Save Quiz tạo câu trên server và nhận id thật.
    const newQ: QuizQuestion = {
      id: -Date.now(),
      quiz_id: quiz.id,
      position: quiz.questions.length + 1,
      kind: 'multiple_choice',
      prompt: '',
      topic_id: topics[0]?.id || 1,
      options: [
        { text: '', is_correct: true },
        { text: '', is_correct: false },
      ],
    };
    setQuiz({ ...quiz, questions: [...quiz.questions, newQ] });
  };

  const handleRemoveQuestion = (qId: number) => {
    if (!quiz) return;
    setQuiz({ ...quiz, questions: quiz.questions.filter((q) => q.id !== qId) });
  };

  const updateQuestion = (qId: number, field: string, val: unknown) => {
    if (!quiz) return;
    const updated = {
      ...quiz,
      questions: quiz.questions.map((q) => (q.id === qId ? { ...q, [field]: val } : q)),
    };
    setQuiz(updated);
  };

  const updateOptionText = (qId: number, oIdx: number, text: string) => {
    if (!quiz) return;
    const q = quiz.questions.find((item) => item.id === qId);
    if (!q) return;
    const newOptions = [...q.options];
    newOptions[oIdx].text = text;
    updateQuestion(qId, 'options', newOptions);
  };

  const toggleOptionCorrect = (qId: number, oIdx: number, kind: string) => {
    if (!quiz) return;
    const q = quiz.questions.find((item) => item.id === qId);
    if (!q) return;
    const newOptions = q.options.map((opt, i) => {
      if (kind === 'single_choice') {
        return { ...opt, is_correct: i === oIdx };
      }
      return i === oIdx ? { ...opt, is_correct: !opt.is_correct } : opt;
    });
    updateQuestion(qId, 'options', newOptions);
  };

  const handleSaveAll = async () => {
    if (!quiz || saving) return;
    setError('');
    setSaving(true);
    try {
      setQuiz(await courseService.saveCourseQuiz(quiz));
      setSaved(true);
    } catch (cause) {
      setError(errorMessage(cause, 'Could not save the quiz.'));
    } finally {
      setSaving(false);
    }
  };

  if (!quiz) {
    return (
      <div className={styles.container}>
        {error && <div className={styles.alertError} role="alert">{error}</div>}
        <p style={{ color: 'var(--ink-faint)', fontSize: '0.875rem' }}>Loading the quiz editor…</p>
      </div>
    );
  }

  return (
    <div className={styles.container} style={{ maxWidth: '960px' }}>
      {saved && <Toast type="success" message="Quiz saved with its topics." onClose={hideSaved} />}
      {/* 1. Header */}
      <div className={styles.editorHeader}>
        <div>
          <button type="button" onClick={onBack} className={styles.backLink}>
            ← Return to Course Editor
          </button>
          <h1 className={styles.title}>Quiz Editor</h1>
          <p className={styles.subtitle}>{quiz.title}</p>
        </div>
        <button
          type="button"
          onClick={handleSaveAll}
          className={styles.btnPrimary}
          aria-label="Save Quiz"
          disabled={saving}
        >
          {saving ? 'Saving…' : 'Save Quiz'}
        </button>
      </div>

      {error && (
        <div className={styles.alertError} role="alert">
          {error}
        </div>
      )}

      {/* 2. Quiz details */}
      <div className={styles.formCard} style={{ marginBottom: '24px' }}>
        <div className={styles.twoColRow}>
          <FormInput
            label="Quiz Title"
            name="quiz_name"
            type="text"
            value={quiz.title}
            onChange={(e) => setQuiz({ ...quiz, title: e.target.value })}
          />
          <FormInput
            label="Deadline"
            name="quiz_deadline"
            type="text"
            value="Oct 21, 2026"
            onChange={() => {}}
          />
        </div>
      </div>

      {/* 3. Questions List */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h2 style={{ fontSize: '1.125rem', fontWeight: 600, color: 'var(--ink)', margin: 0 }}>
            Questions ({quiz.questions.length})
          </h2>
          <span style={{ fontSize: '0.75rem', color: 'var(--danger)' }}>* Required fields</span>
        </div>

        {quiz.questions.map((q, idx) => (
          <div key={q.id} className={styles.questionCard}>
            <div className={styles.questionCardHeader}>
              <span style={{ fontWeight: 600, fontSize: '0.875rem', color: 'var(--ink)' }}>
                Question {idx + 1}
              </span>
              <button
                type="button"
                onClick={() => handleRemoveQuestion(q.id)}
                className={styles.btnDangerLink}
              >
                Remove
              </button>
            </div>

            <div className={styles.questionPromptRow}>
              <div style={{ flex: 2 }}>
                <FormInput
                  label="Question Text"
                  name={`q_text_${q.id}`}
                  type="text"
                  value={q.prompt}
                  onChange={(e) => updateQuestion(q.id, 'prompt', e.target.value)}
                  placeholder="Which research method is best for understanding user motivations?"
                  required
                />
              </div>

              <div style={{ flex: 1 }}>
                <FormInput
                  label="Type"
                  name={`q_type_${q.id}`}
                  type="select"
                  value={q.kind}
                  onChange={(e) => updateQuestion(q.id, 'kind', e.target.value)}
                  options={[
                    { value: 'multiple_choice', label: 'Multiple Choice' },
                    { value: 'single_choice', label: 'Single Choice' },
                  ]}
                />
              </div>
            </div>

            {/* Answer Options & Topic Tags */}
            <div className={styles.twoColRow} style={{ marginTop: '12px' }}>
              <div>
                <label className={styles.fieldLabel}>
                  Answer Options · Select the correct answer
                </label>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginTop: '6px' }}>
                  {q.options.map((opt, oIdx) => (
                    <div key={oIdx} className={styles.optionRow}>
                      <input
                        type={q.kind === 'single_choice' ? 'radio' : 'checkbox'}
                        checked={opt.is_correct}
                        onChange={() => toggleOptionCorrect(q.id, oIdx, q.kind)}
                        style={{ width: '16px', height: '16px', cursor: 'pointer' }}
                        aria-label="Mark option as correct"
                      />
                      <input
                        type="text"
                        value={opt.text}
                        onChange={(e) => updateOptionText(q.id, oIdx, e.target.value)}
                        placeholder={`Option ${oIdx + 1}`}
                        className={styles.optionInput}
                      />
                      {opt.is_correct && (
                        <span className={styles.correctTag}>Correct</span>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <label className={styles.fieldLabel}>
                  Topic Tags * (Required)
                </label>
                <select
                  value={q.topic_id}
                  onChange={(e) => updateQuestion(q.id, 'topic_id', Number(e.target.value))}
                  className={styles.topicSelect}
                  aria-label="Assign topic to question"
                >
                  {topics.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name} ({t.slug})
                    </option>
                  ))}
                </select>
                <p className={styles.hintText} style={{ marginTop: '6px' }}>
                  Topic Tags feed the recommendation engine.
                </p>
              </div>
            </div>
          </div>
        ))}

        <div style={{ paddingTop: '8px' }}>
          <button
            type="button"
            onClick={handleAddQuestion}
            className={styles.btnOutline}
            style={{ fontWeight: 600 }}
          >
            + Add Question
          </button>
        </div>
      </div>
    </div>
  );
};