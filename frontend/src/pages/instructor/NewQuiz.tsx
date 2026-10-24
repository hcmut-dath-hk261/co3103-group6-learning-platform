import { useState } from 'react';
import { Button, FormInput } from '../../components';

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
    <div className="p-8 max-w-4xl mx-auto space-y-6">
      <div>
        <span className="text-xs uppercase tracking-wider text-gray-500 font-semibold">INSTRUCTOR</span>
        <h1 className="text-2xl font-bold text-gray-900 mt-1">New Quiz</h1>
        <p className="text-sm text-gray-500">My Courses / Course Editor / New Quiz</p>
      </div>

      <div className="bg-white border border-gray-200 rounded-lg p-6 space-y-5 shadow-sm">
        <h2 className="text-lg font-semibold text-gray-800 border-b pb-3">Quiz details</h2>

        {error && <p className="text-sm text-red-600">{error}</p>}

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

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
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

        <div className="flex justify-end gap-3 pt-4 border-t">
          <Button type="button" onClick={onCancel} ariaLabel="Cancel quiz creation">
            Cancel
          </Button>
          <Button type="button" onClick={handleCreate} ariaLabel="Create Quiz">
            Create Quiz
          </Button>
        </div>
      </div>
      <p className="text-xs text-gray-400">After create → redirects to Quiz Editor where each question needs Topic Tags</p>
    </div>
  );
};