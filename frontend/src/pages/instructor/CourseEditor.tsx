import React, { useState, useEffect } from 'react';
import { FormInput, Modal } from '../../components';
import type { CourseDetailOut } from '../../types/course';
import { courseService } from '../../services/courseService';
import styles from './InstructorWorkspace.module.css';

interface CourseEditorProps {
  courseId: number;
  onBack: () => void;
  onOpenQuiz: (courseId: number) => void;
}

export const CourseEditor: React.FC<CourseEditorProps> = ({ courseId, onBack, onOpenQuiz }) => {
  const [course, setCourse] = useState<CourseDetailOut | null>(null);
  const [selectedChapterId, setSelectedChapterId] = useState<number | null>(null);
  const [selectedLessonId, setSelectedLessonId] = useState<number | null>(null);

  // Lesson right-panel editing state
  const [lessonTitle, setLessonTitle] = useState('');
  const [materialBody, setMaterialBody] = useState('');
  const [materialType, setMaterialType] = useState<'text' | 'video'>('video');
  const [materialUrl, setMaterialUrl] = useState('');

  // Modals
  const [showChapterModal, setShowChapterModal] = useState(false);
  const [newChapterTitle, setNewChapterTitle] = useState('');
  const [showLessonModal, setShowLessonModal] = useState(false);
  const [newLessonTitle, setNewLessonTitle] = useState('');

  // Publish confirmation modal
  const [showPublishModal, setShowPublishModal] = useState(false);
  const [publishError, setPublishError] = useState<string | null>(null);

  useEffect(() => {
    loadCourse();
  }, [courseId]);

  const loadCourse = async () => {
    const data = await courseService.getCourseDetail(courseId);
    if (data) {
      setCourse(data);
      if (data.chapters.length > 0) {
        const firstChap = data.chapters[0];
        setSelectedChapterId(firstChap.id);
        if (firstChap.lessons.length > 0) {
          selectLesson(firstChap.lessons[0]);
        }
      }
    }
  };

  const selectLesson = (lesson: any) => {
    setSelectedLessonId(lesson.id);
    setLessonTitle(lesson.title);
    const mat = lesson.materials?.[0];
    if (mat) {
      setMaterialType(mat.kind);
      setMaterialBody(mat.body || '');
      setMaterialUrl(mat.url || '');
    } else {
      setMaterialBody('');
      setMaterialUrl('');
    }
  };

  const handleSaveLesson = async () => {
    if (!selectedChapterId || !selectedLessonId) return;
    await courseService.addMaterial(courseId, selectedChapterId, selectedLessonId, {
      kind: materialType,
      title: lessonTitle + ' Material',
      body: materialBody,
      url: materialUrl,
    });
    await loadCourse();
    alert('Đã lưu bài học thành công!');
  };

  const handlePublishClick = () => {
    setPublishError(null);
    setShowPublishModal(true);
  };

  const confirmPublish = async () => {
    const res = await courseService.publishCourse(courseId);
    if (!res.success) {
      setPublishError(res.error || 'Không thể xuất bản khóa học rỗng.');
    } else {
      setShowPublishModal(false);
      loadCourse();
    }
  };

  const handleUnpublish = async () => {
    await courseService.unpublishCourse(courseId);
    loadCourse();
  };

  const handleAddChapter = async () => {
    if (!newChapterTitle.trim()) return;
    await courseService.addChapter(courseId, newChapterTitle.trim());
    setNewChapterTitle('');
    setShowChapterModal(false);
    loadCourse();
  };

  const handleAddLesson = async () => {
    if (!newLessonTitle.trim() || !selectedChapterId) return;
    await courseService.addLesson(courseId, selectedChapterId, newLessonTitle.trim(), '');
    setNewLessonTitle('');
    setShowLessonModal(false);
    loadCourse();
  };

  if (!course) {
    return (
      <div className={styles.container}>
        <p style={{ color: '#71717a', fontSize: '0.875rem' }}>Đang tải nội dung khóa học...</p>
      </div>
    );
  }

  return (
    <div className={styles.container}>
      {/* Top Header */}
      <div className={styles.editorHeader}>
        <div>
          <button type="button" onClick={onBack} className={styles.backLink}>
            ← My Courses / {course.title}
          </button>
          <div className={styles.editorTitleRow}>
            <h1 className={styles.title}>{course.title}</h1>
            <span className={course.status === 'published' ? styles.badgePublished : styles.badgeDraft}>
              {course.status === 'published' ? 'Published' : 'Draft'}
            </span>
          </div>
          <p className={styles.editorMeta}>
            0 students · {course.chapters.length} chapters
          </p>
        </div>

        <div className={styles.actionGroup}>
          <button
            type="button"
            onClick={() => onOpenQuiz(courseId)}
            className={styles.btnOutline}
          >
            📝 Quiz Editor
          </button>

          {course.status === 'published' ? (
            <button
              type="button"
              onClick={handleUnpublish}
              className={styles.btnOutline}
            >
              Unpublish
            </button>
          ) : (
            <button
              type="button"
              onClick={handlePublishClick}
              className={styles.btnPrimary}
            >
              Publish
            </button>
          )}
        </div>
      </div>

      {/* 2-Column Main Workspace */}
      <div className={styles.editorLayout}>
        {/* Cột trái: Course outline */}
        <div className={styles.outlineCard}>
          <div className={styles.outlineHeader}>
            <h2 style={{ fontSize: '0.9375rem', fontWeight: 600, color: '#09090b', margin: 0 }}>
              Course outline
            </h2>
            <span style={{ fontSize: '0.75rem', color: '#71717a' }}>
              {course.chapters.length} chapters
            </span>
          </div>

          <div className={styles.outlineBody}>
            {course.chapters.length === 0 ? (
              <p className={styles.emptyText}>Chưa có chương nào. Bấm + Add Chapter.</p>
            ) : (
              course.chapters.map((chap, cIdx) => (
                <div key={chap.id} style={{ marginBottom: '8px' }}>
                  <div
                    onClick={() => setSelectedChapterId(chap.id)}
                    className={`${styles.chapterHeader} ${selectedChapterId === chap.id ? styles.chapterHeaderActive : ''}`}
                  >
                    <span>▾ Chapter {cIdx + 1} - {chap.title}</span>
                  </div>

                  <div className={styles.lessonList}>
                    {chap.lessons.map((ls) => (
                      <div
                        key={ls.id}
                        onClick={() => {
                          setSelectedChapterId(chap.id);
                          selectLesson(ls);
                        }}
                        className={`${styles.lessonItem} ${selectedLessonId === ls.id ? styles.lessonItemActive : ''}`}
                      >
                        • {ls.title}
                      </div>
                    ))}
                  </div>
                </div>
              ))
            )}
          </div>

          <div className={styles.outlineFooter}>
            <button
              type="button"
              onClick={() => setShowChapterModal(true)}
              className={styles.btnOutline}
              style={{ flex: 1, fontSize: '0.75rem' }}
            >
              + Add Chapter
            </button>
            <button
              type="button"
              disabled={!selectedChapterId}
              onClick={() => setShowLessonModal(true)}
              className={styles.btnOutline}
              style={{ flex: 1, fontSize: '0.75rem', opacity: !selectedChapterId ? 0.5 : 1 }}
            >
              + Add Lesson
            </button>
          </div>
        </div>

        {/* Cột phải: Edit lesson */}
        <div className={styles.editLessonCard}>
          <h2 className={styles.sectionTitle}>Edit lesson</h2>

          {selectedLessonId ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <FormInput
                label="Title"
                name="lesson_title"
                type="text"
                value={lessonTitle}
                onChange={(e) => setLessonTitle(e.target.value)}
                placeholder="Lesson title"
              />

              <FormInput
                label="Rich Text Content"
                name="lesson_content"
                type="textarea"
                value={materialBody}
                onChange={(e) => setMaterialBody(e.target.value)}
                placeholder="In this lesson, you will explore the role of UX..."
              />

              <FormInput
                label="Material Type"
                name="mat_type"
                type="select"
                value={materialType}
                onChange={(e) => setMaterialType(e.target.value as any)}
                options={[
                  { value: 'video', label: 'Video' },
                  { value: 'text', label: 'PDF / Text Document' },
                ]}
              />

              {materialType === 'video' ? (
                <FormInput
                  label="Video URL"
                  name="video_url"
                  type="text"
                  value={materialUrl}
                  onChange={(e) => setMaterialUrl(e.target.value)}
                  placeholder="https://youtube.com/..."
                />
              ) : (
                <div className={styles.uploadBox}>
                  <span style={{ fontSize: '28px', display: 'block', marginBottom: '8px' }}>📄</span>
                  <span style={{ fontSize: '0.875rem' }}>Drop a file here or browse files</span>
                </div>
              )}

              <div className={styles.saveRow}>
                <button
                  type="button"
                  onClick={handleSaveLesson}
                  className={styles.btnPrimary}
                >
                  Save Lesson
                </button>
              </div>
            </div>
          ) : (
            <div className={styles.emptyState}>
              <p>Select or add a lesson from the left panel to begin editing.</p>
            </div>
          )}
        </div>
      </div>

      {/* Modal Add Chapter */}
      <Modal
        isOpen={showChapterModal}
        onClose={() => setShowChapterModal(false)}
        onConfirm={handleAddChapter}
        title="Add New Chapter"
        confirmText="Add Chapter"
      >
        <FormInput
          label="Chapter Title"
          name="new_chap_title"
          type="text"
          value={newChapterTitle}
          onChange={(e) => setNewChapterTitle(e.target.value)}
          placeholder="e.g. Chapter 1 - Getting started"
          required
        />
      </Modal>

      {/* Modal Add Lesson */}
      <Modal
        isOpen={showLessonModal}
        onClose={() => setShowLessonModal(false)}
        onConfirm={handleAddLesson}
        title="Add New Lesson"
        confirmText="Add Lesson"
      >
        <FormInput
          label="Lesson Title"
          name="new_ls_title"
          type="text"
          value={newLessonTitle}
          onChange={(e) => setNewLessonTitle(e.target.value)}
          placeholder="e.g. What is UX design?"
          required
        />
      </Modal>

      {/* Modal Publish Confirmation */}
      <Modal
        isOpen={showPublishModal}
        onClose={() => setShowPublishModal(false)}
        onConfirm={confirmPublish}
        title="Publish Course Confirmation"
        confirmText="Confirm Publish"
      >
        <p style={{ fontSize: '0.875rem', color: '#4b5563', marginBottom: '8px' }}>
          Are you sure you want to publish this course? Once published, learners will be able to discover and enroll in it.
        </p>
        {publishError && (
          <div className={styles.alertError}>
            ⚠️ {publishError}
          </div>
        )}
      </Modal>
    </div>
  );
};