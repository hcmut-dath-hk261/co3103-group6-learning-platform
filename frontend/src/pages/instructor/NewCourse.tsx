import { useState, useEffect } from 'react';
import { Button, FormInput } from '../../components';
import type { TopicOut, CourseCreate } from '../../types/course';
import { courseService } from '../../services/courseService';

interface NewCourseProps {
  onCancel: () => void;
  onCourseCreated: (createdCourseId: number) => void;
}

export const NewCourse: React.FC<NewCourseProps> = ({ onCancel, onCourseCreated }) => {
  const [title, setTitle] = useState('');
  const [subtitle, setSubtitle] = useState('');
  const [description, setDescription] = useState('');
  const [level, setLevel] = useState<'beginner' | 'intermediate' | 'advanced'>('beginner');
  const [selectedTopicId, setSelectedTopicId] = useState<number>(1);
  const [topics, setTopics] = useState<TopicOut[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    courseService.getTopics().then((res) => {
      setTopics(res);
      if (res.length > 0) setSelectedTopicId(res[0].id);
    });
  }, []);

  const handleSaveDraft = async () => {
    if (!title.trim()) {
      setError('Please enter a course title.');
      return;
    }

    const slug = title
      .toLowerCase()
      .trim()
      .replace(/[^\w\s-]/g, '')
      .replace(/[\s_-]+/g, '-')
      .replace(/^-+|-+$/g, '') || 'course-' + Date.now();

    const newCourseData: CourseCreate = {
      title: title.trim(),
      slug,
      summary: subtitle.trim() || description.trim(),
      level,
      topics: [
        {
          topic_id: selectedTopicId,
          role: 'teaches',
          weight: 1.0,
        },
      ],
    };

    const created = await courseService.createCourse(newCourseData);
    onCourseCreated(created.id);
  };

  return (
    <div className="p-8 max-w-4xl mx-auto space-y-6">
      {/* Header & Breadcrumb */}
      <div>
        <span className="text-xs uppercase tracking-wider text-gray-500 font-semibold">INSTRUCTOR</span>
        <h1 className="text-2xl font-bold text-gray-900 mt-1">New Course</h1>
        <p className="text-sm text-gray-500">My Courses / New Course</p>
      </div>

      <div className="bg-white border border-gray-200 rounded-lg p-6 space-y-6 shadow-sm">
        <h2 className="text-lg font-semibold text-gray-800 border-b pb-3">Course details</h2>

        {error && <p className="text-sm text-red-600 bg-red-50 p-2 rounded">{error}</p>}

        <FormInput
          label="Course title"
          name="course_title"
          type="text"
          value={title}
          onChange={(e) => {
            setTitle(e.target.value);
            setError('');
          }}
          placeholder="Enter course title"
          required
        />

        <FormInput
          label="Subtitle"
          name="subtitle"
          type="text"
          value={subtitle}
          onChange={(e) => setSubtitle(e.target.value)}
          placeholder="Add a short subtitle"
        />

        <FormInput
          label="Description"
          name="description"
          type="textarea"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Describe what students will learn in this course."
        />

        {/* Cover Image Placeholder */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Cover image</label>
          <div className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center text-gray-500 hover:border-gray-400 cursor-pointer">
            <span className="text-2xl block mb-1">📤</span>
            <span className="text-sm font-medium">Drop an image here or browse files</span>
            <p className="text-xs text-gray-400 mt-1">PNG or JPG · Maximum 10 MB</p>
          </div>
        </div>

        {/* Category & Difficulty level */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-start">
          <FormInput
            label="Category"
            name="category"
            type="select"
            value={selectedTopicId}
            onChange={(e) => setSelectedTopicId(Number(e.target.value))}
            options={topics.map((t) => ({ value: t.id, label: t.name }))}
          />

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Difficulty level</label>
            <div className="flex gap-4 items-center pt-2">
              {(['beginner', 'intermediate', 'advanced'] as const).map((lvl) => (
                <label key={lvl} className="flex items-center gap-1.5 text-sm cursor-pointer capitalize">
                  <input
                    type="radio"
                    name="level"
                    value={lvl}
                    checked={level === lvl}
                    onChange={() => setLevel(lvl)}
                    className="h-4 w-4 text-blue-600"
                  />
                  {lvl}
                </label>
              ))}
            </div>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex justify-end gap-3 pt-4 border-t">
          <Button type="button" onClick={onCancel} ariaLabel="Cancel course creation">
            Cancel
          </Button>
          <Button type="button" onClick={handleSaveDraft} ariaLabel="Save course draft">
            Save Draft
          </Button>
        </div>
      </div>
      <p className="text-xs text-gray-400">Creates empty course shell → opens Course Editor</p>
    </div>
  );
};