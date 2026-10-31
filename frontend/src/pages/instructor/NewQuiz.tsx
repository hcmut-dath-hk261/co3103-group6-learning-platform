import React, { useState } from 'react';
import { FormInput } from '../../components';
import styles from './InstructorWorkspace.module.css';

interface NewQuizProps {
  courseId: number;
  onCancel: () => void;
  onCreateQuiz: (quizTitle: string) => void;
}

export const NewQuiz: React.FC<NewQuizProps> = ({ onCancel, onCreateQuiz }) => {
  const [title, setTitle] = useState('');
  const [deadline, setDeadline] = useState('');
  const [timeLimit, setTimeLimit] = useState('');
  const [passingScore, setPassingScore] = useState('');
  const [attempts, setAttempts] = useState('3');
  const [error, setError] = useState('');

  const handleCreate = () => {
    if (!title.trim()) {
      setError('Please enter a quiz title.');
      return;
    }
    onCreateQuiz(title.trim());
  };

  return (
    <div className={styles.container} style={{ maxWidth: '840px' }}>
      <div style={{ marginBottom: '24px' }}>
        <span className={styles.eyebrow}>INSTRUCTOR</span>
        <h1 className={styles.title}>New Quiz</h1>
        <p className={styles.subtitle}>My Courses / Course Editor / New Quiz</p>
      </div>

      <div className={styles.formCard}>
        <h2 className={styles.formCardTitle}>Quiz details</h2>

        {error && (
          <div className={styles.alertError} role="alert">
            {error}
          </div>
        )}

        <FormInput
          label="Quiz title"
          name="quiz_title"
          type="text"
          value={title}
          onChange={(e) => {
            setTitle(e.target.value);
            setError('');
          }}
          placeholder="Enter quiz title"
          required
        />

        <FormInput
          label="Deadline"
          name="deadline"
          type="text"
          value={deadline}
          onChange={(e) => setDeadline(e.target.value)}
          placeholder="Select deadline date"
        />

        <div className={styles.threeColRow}>
          <FormInput
            label="Time limit (minutes)"
            name="time_limit"
            type="number"
            value={timeLimit}
            onChange={(e) => setTimeLimit(e.target.value)}
            placeholder="e.g. 30"
          />
          <FormInput
            label="Passing score (%)"
            name="passing_score"
            type="number"
            value={passingScore}
            onChange={(e) => setPassingScore(e.target.value)}
            placeholder="e.g. 80"
          />
          <FormInput
            label="Attempts allowed"
            name="attempts"
            type="number"
            value={attempts}
            onChange={(e) => setAttempts(e.target.value)}
            placeholder="e.g. 3"
          />
        </div>

        <div className={styles.actionRow}>
          <button
            type="button"
            onClick={onCancel}
            className={styles.btnOutline}
            aria-label="Cancel quiz creation"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleCreate}
            className={styles.btnPrimary}
            aria-label="Create Quiz"
          >
            Create Quiz
          </button>
        </div>
      </div>

      <p className={styles.hintText}>
        After create → redirects to Quiz Editor where each question needs Topic Tags
      </p>
    </div>
  );
};