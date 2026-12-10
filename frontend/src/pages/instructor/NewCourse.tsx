import React, { useState, useEffect } from 'react';
import { FormInput } from '../../components';
import type { TopicOut, CourseCreate } from '../../types/course';
import { courseService } from '../../services/courseService';
import { errorMessage } from '../../api';
import styles from './InstructorWorkspace.module.css';
import { Icon } from '../../components/Icon'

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
    courseService.getTopics()
      .then((res) => {
        setTopics(res);
        if (res.length > 0) setSelectedTopicId(res[0].id);
      })
      .catch((cause) => setError(errorMessage(cause, 'Could not load topics.')));
  }, []);

  const handleSaveDraft = async () => {
    if (!title.trim()) {
      setError('Please enter a course title.');
      return;
    }

    // Bỏ dấu tiếng Việt trước, vì slug chỉ nhận chữ thường không dấu, số và gạch nối.
    const slug = title
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/đ/gi, 'd')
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

    try {
      const created = await courseService.createCourse(newCourseData);
      onCourseCreated(created.id);
    } catch (cause) {
      setError(errorMessage(cause, 'Could not create the course.'));
    }
  };

  return (
    <div className={styles.container} style={{ maxWidth: '840px' }}>
      {/* Header & Breadcrumb */}
      <div style={{ marginBottom: '24px' }}>
        <span className={styles.eyebrow}>INSTRUCTOR</span>
        <h1 className={styles.title}>New Course</h1>
        <p className={styles.subtitle}>My Courses / New Course</p>
      </div>

      <div className={styles.formCard}>
        <h2 className={styles.formCardTitle}>Course details</h2>

        {error && (
          <div className={styles.alertError} role="alert">
            {error}
          </div>
        )}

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
          <label style={{ display: 'block', fontSize: '0.875rem', fontWeight: 500, color: 'var(--ink)', marginBottom: '6px' }}>
            Cover image
          </label>
          <div className={styles.uploadBox}>
            <span style={{ display: 'block', marginBottom: '4px', color: 'var(--ink-faint)' }}><Icon name="upload" size={24} /></span>
            <span style={{ fontSize: '0.875rem', fontWeight: 500, color: 'var(--ink-soft)' }}>Drop an image here or browse files</span>
            <p style={{ fontSize: '0.75rem', color: 'var(--ink-ghost)', margin: '4px 0 0 0' }}>PNG or JPG · Maximum 10 MB</p>
          </div>
        </div>

        {/* Category & Difficulty level */}
        <div className={styles.twoColRow}>
          <FormInput
            label="Category"
            name="category"
            type="select"
            value={selectedTopicId}
            onChange={(e) => setSelectedTopicId(Number(e.target.value))}
            options={topics.map((t) => ({ value: t.id, label: t.name }))}
          />

          <div>
            <label style={{ display: 'block', fontSize: '0.875rem', fontWeight: 500, color: 'var(--ink)', marginBottom: '8px' }}>
              Difficulty level
            </label>
            <div className={styles.radioGroup}>
              {(['beginner', 'intermediate', 'advanced'] as const).map((lvl) => (
                <label key={lvl} className={styles.radioLabel}>
                  <input
                    type="radio"
                    name="level"
                    value={lvl}
                    checked={level === lvl}
                    onChange={() => setLevel(lvl)}
                    style={{ cursor: 'pointer' }}
                  />
                  {lvl}
                </label>
              ))}
            </div>
          </div>
        </div>

        {/* Action Buttons */}
        <div className={styles.actionRow}>
          <button
            type="button"
            onClick={onCancel}
            className={styles.btnOutline}
            aria-label="Cancel course creation"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleSaveDraft}
            className={styles.btnPrimary}
            aria-label="Save course draft"
          >
            Save Draft
          </button>
        </div>
      </div>

      <p className={styles.hintText}>
        Creates empty course shell → opens Course Editor
      </p>
    </div>
  );
};