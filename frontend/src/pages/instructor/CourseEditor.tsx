import React, { useState, useEffect } from 'react';
import { FormInput, Modal } from '../../components';
import type { CourseDetailOut, LessonOut } from '../../types/course';
import { courseService } from '../../services/courseService';
import { errorMessage } from '../../api';
import styles from './InstructorWorkspace.module.css';
import { FileMaterialUploader } from './FileMaterialUploader';
import { CourseReport } from './CourseReport';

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
  const [showReportModal, setShowReportModal] = useState(false);
  // Modals
  const [showChapterModal, setShowChapterModal] = useState(false);
  const [newChapterTitle, setNewChapterTitle] = useState('');
  const [showLessonModal, setShowLessonModal] = useState(false);
  const [newLessonTitle, setNewLessonTitle] = useState('');

  // Publish confirmation modal
  const [showPublishModal, setShowPublishModal] = useState(false);
  const [publishError, setPublishError] = useState<string | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    loadCourse();
  }, [courseId]);

  // Tải lại khoá sau mỗi thao tác; chỉ chọn bài đầu tiên khi chưa chọn bài nào.
  const loadCourse = async () => {
    try {
      const data = await courseService.getCourseDetail(courseId);
      setCourse(data);
      if (selectedChapterId === null && data.chapters.length > 0) {
        const firstChap = data.chapters[0];
        setSelectedChapterId(firstChap.id);
        if (firstChap.lessons.length > 0) {
          await selectLesson(firstChap.lessons[0]);
        }
      }
    } catch (cause) {
      setError(errorMessage(cause, 'Could not load this course.'));
    }
  };

  // Danh sách bài trong CourseDetailOut không kèm học liệu, nên đọc chi tiết bài để điền form.
  const selectLesson = async (lesson: LessonOut) => {
    setSelectedLessonId(lesson.id);
    setLessonTitle(lesson.title);
    setMaterialBody('');
    setMaterialUrl('');
    try {
      const detail = await courseService.getLesson(lesson.id);
      const text = detail.materials.find((m) => m.kind === 'text');
      const video = detail.materials.find((m) => m.kind === 'video');
      setMaterialBody(text?.body || '');
      setMaterialUrl(video?.url || '');
      setMaterialType(text && !video ? 'text' : 'video');
    } catch (cause) {
      setError(errorMessage(cause, 'Could not load this lesson.'));
    }
  };

  const run = async (action: () => Promise<unknown>) => {
    setError('');
    try {
      await action();
      return true;
    } catch (cause) {
      setError(errorMessage(cause, 'The change could not be saved.'));
      return false;
    }
  };

  const handleSaveLesson = async () => {
    if (!selectedLessonId) return;
    if (!materialBody.trim() && !(materialType === 'video' && materialUrl.trim())) {
      setError('Add lesson text or a video URL before saving.');
      return;
    }
    const saved = await run(() =>
      courseService.saveLesson(selectedLessonId, lessonTitle, materialBody, materialType === 'video' ? materialUrl : ''),
    );
    if (!saved) return;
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
    await run(() => courseService.unpublishCourse(courseId));
    loadCourse();
  };

  const handleAddChapter = async () => {
    if (!newChapterTitle.trim()) return;
    if (!(await run(() => courseService.addChapter(courseId, newChapterTitle.trim())))) return;
    setNewChapterTitle('');
    setShowChapterModal(false);
    loadCourse();
  };

  const handleAddLesson = async () => {
    if (!newLessonTitle.trim() || !selectedChapterId) return;
    if (!(await run(() => courseService.addLesson(courseId, selectedChapterId, newLessonTitle.trim(), '')))) return;
    setNewLessonTitle('');
    setShowLessonModal(false);
    loadCourse();
  };

  if (!course) {
    return (
      <div className={styles.container}>
        {error && <div className={styles.alertError} role="alert">{error}</div>}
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
          {/* 👉 THÊM NÚT BÁO CÁO KHOÁ HỌC (#64) TẠI ĐÂY */}
          <button
            type="button"
            onClick={() => setShowReportModal(true)}
            className={styles.btnOutline}
          >
            📊 Báo cáo khoá học
          </button>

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

      {error && (
        <div className={styles.alertError} role="alert">
          {error}
        </div>
      )}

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
               <FileMaterialUploader
                  lessonId={selectedLessonId}
                  onUploadSuccess={() => {
                    loadCourse(); 
                  }}
                />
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
       {showReportModal && (
        <Modal
          isOpen={showReportModal}
          onClose={() => setShowReportModal(false)}
          title={`Báo cáo phân tích: ${course.title}`}
          confirmText="Đóng"
          onConfirm={() => setShowReportModal(false)}
        >
          <CourseReport courseId={courseId} />
        </Modal>
      )}
    </div>
  );
};