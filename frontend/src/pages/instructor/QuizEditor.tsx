import { useState, useEffect } from 'react';
import { Button, FormInput } from '../../components';
import type { QuizOut, QuizQuestion } from '../../types/assessment';
import type { TopicOut } from '../../types/course';
import { courseService } from '../../services/courseService';

interface QuizEditorProps {
  courseId: number;
  onBack: () => void;
}

export const QuizEditor = ({ courseId, onBack }: QuizEditorProps) => {
  const [quiz, setQuiz] = useState<QuizOut | null>(null);
  const [topics, setTopics] = useState<TopicOut[]>([]);

  useEffect(() => {
    Promise.all([
      courseService.getCourseQuiz(courseId),
      courseService.getTopics()
    ]).then(([q, t]) => {
      setQuiz(q);
      setTopics(t);
    });
  }, [courseId]);

  const handleAddQuestion = () => {
    if (!quiz) return;
    const newQ: QuizQuestion = {
      id: Date.now(),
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
    const updated = { ...quiz, questions: [...quiz.questions, newQ] };
    setQuiz(updated);
    courseService.saveCourseQuiz(updated);
  };

  const handleRemoveQuestion = (qId: number) => {
    if (!quiz) return;
    const updated = { ...quiz, questions: quiz.questions.filter((q) => q.id !== qId) };
    setQuiz(updated);
    courseService.saveCourseQuiz(updated);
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

  const handleSaveAll = () => {
    if (quiz) {
      courseService.saveCourseQuiz(quiz);
      alert('Quiz and topic tags saved successfully!');
    }
  };

  if (!quiz) return <div className="p-8">Loading Quiz Editor...</div>;

  return (
    <div className="p-8 max-w-5xl mx-auto space-y-6">
      {/* 1. Header */}
      <div className="flex justify-between items-center border-b pb-4">
        <div>
          <button onClick={onBack} className="text-xs text-blue-600 hover:underline mb-1">
            ← Return to Course Editor
          </button>
          <h1 className="text-2xl font-bold text-gray-900">Quiz Editor</h1>
          <p className="text-sm text-gray-500">{quiz.title}</p>
        </div>
        <Button type="button" onClick={handleSaveAll} ariaLabel="Save Quiz">
          Save Quiz
        </Button>
      </div>

      {/* 2. Quiz details */}
      <div className="bg-white p-4 border rounded-lg shadow-sm grid grid-cols-1 md:grid-cols-2 gap-4">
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

      {/* 3. Questions List */}
      <div className="space-y-4">
        <div className="flex justify-between items-center">
          <h2 className="font-semibold text-lg text-gray-800">Questions ({quiz.questions.length})</h2>
          <span className="text-xs text-red-500">* Required fields</span>
        </div>

        {quiz.questions.map((q, idx) => (
          <div key={q.id} className="bg-white border border-gray-200 rounded-lg p-5 space-y-4 shadow-sm">
            <div className="flex justify-between items-center border-b pb-2">
              <span className="font-semibold text-sm">Question {idx + 1}</span>
              <button
                type="button"
                onClick={() => handleRemoveQuestion(q.id)}
                className="text-xs text-red-500 hover:underline"
              >
                Remove
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="md:col-span-2">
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

              <div>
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
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
              <div className="space-y-2">
                <label className="block text-xs font-semibold text-gray-700">Answer Options · Select the correct answer</label>
                {q.options.map((opt, oIdx) => (
                  <div key={oIdx} className="flex items-center gap-2">
                    <input
                      type={q.kind === 'single_choice' ? 'radio' : 'checkbox'}
                      checked={opt.is_correct}
                      onChange={() => toggleOptionCorrect(q.id, oIdx, q.kind)}
                      className="h-4 w-4"
                      aria-label="Mark option as correct"
                    />
                    <input
                      type="text"
                      value={opt.text}
                      onChange={(e) => updateOptionText(q.id, oIdx, e.target.value)}
                      placeholder={`Option ${oIdx + 1}`}
                      className="flex-1 text-sm border rounded px-2.5 py-1.5"
                    />
                    {opt.is_correct && (
                      <span className="text-[10px] font-bold text-green-700 bg-green-50 px-1.5 py-0.5 rounded">
                        Correct
                      </span>
                    )}
                  </div>
                ))}
              </div>

              <div className="space-y-2">
                <label className="block text-xs font-semibold text-gray-700">Topic Tags * (Required)</label>
                <select
                  value={q.topic_id}
                  onChange={(e) => updateQuestion(q.id, 'topic_id', Number(e.target.value))}
                  className="w-full text-sm border rounded px-3 py-2 bg-white"
                  aria-label="Assign topic to question"
                >
                  {topics.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name} ({t.slug})
                    </option>
                  ))}
                </select>
                <p className="text-[11px] text-gray-400">Topic Tags feed the recommendation engine.</p>
              </div>
            </div>
          </div>
        ))}

        <div className="pt-2">
          <Button type="button" onClick={handleAddQuestion} ariaLabel="Add Question">
            + Add Question
          </Button>
        </div>
      </div>
    </div>
  );
};