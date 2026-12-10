import React, { useState, useEffect } from 'react';
import { FormInput, Modal } from '../../components';
import type { CourseDetailOut, LessonOut } from '../../types/course';
import { courseService, type AssessmentOut, type FileMaterial } from '../../services/courseService';
import { errorMessage } from '../../api';
import styles from './InstructorWorkspace.module.css';
import { FileMaterialUploader } from './FileMaterialUploader';
import { SubmissionGrading } from './SubmissionGrading';
import { Icon } from '../../components/Icon'
import { Notice } from '../../components/Notice';
import Button from '../../components/Button';
import { NewAssignmentForm } from './NewAssignmentForm';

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
  const [existingFileMaterial, setExistingFileMaterial] = useState<FileMaterial | null>(null);

  // Grading sub-view state (#55)
  const [showGradingView, setShowGradingView] = useState(false);
  const [assignments, setAssignments] = useState<AssessmentOut[]>([]);
  const [selectedAssignmentId, setSelectedAssignmentId] = useState<number | null>(null);
  const [creatingAssignment, setCreatingAssignment] = useState(false);
  const [loadingAssignments, setLoadingAssignments] = useState(false);

  // Modals
  const [showChapterModal, setShowChapterModal] = useState(false);
  const [newChapterTitle, setNewChapterTitle] = useState('');
  const [showLessonModal, setShowLessonModal] = useState(false);
  const [newLessonTitle, setNewLessonTitle] = useState('');

  // Publish confirmation modal
  const [showPublishModal, setShowPublishModal] = useState(false);
  const [publishError, setPublishError] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');

  useEffect(() => {
    loadCourse();
  }, [courseId]);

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

  const selectLesson = async (lesson: LessonOut) => {
    setSelectedLessonId(lesson.id);
    setLessonTitle(lesson.title);
    setMaterialBody('');
    setMaterialUrl('');
    setExistingFileMaterial(null);
    setSuccessMessage('');
    try {
      const detail = await courseService.getLesson(lesson.id);
      const text = detail.materials.find((m) => m.kind === 'text');
      const video = detail.materials.find((m) => m.kind === 'video');
      const file = detail.materials.find((m) => (m.kind as string)  === 'file');
      setMaterialBody(text?.body || '');
      setMaterialUrl(video?.url || '');
      if (file) {
        setExistingFileMaterial({
          id: file.id,
          lesson_id: lesson.id,
          title: file.title,
          file_url: file.url ?? undefined,
          kind: 'file',
        });
      }
      setMaterialType(video ? 'video' : file || text ? 'text' : 'video');
    } catch (cause) {
      setError(errorMessage(cause, 'Could not load this lesson.'));
    }
  };

  const handleOpenGrading = async () => {
    setError('');
    setShowGradingView(true);
    setLoadingAssignments(true);
    try {
      const list = await courseService.getCourseAssessments(courseId);
      const assignmentList = list.filter((a) => a.kind === 'assignment');
      setAssignments(assignmentList);
      setSelectedAssignmentId(assignmentList.length > 0 ? assignmentList[0].id : null);
    } catch (cause) {
      setError(errorMessage(cause, 'Could not load course assignments.'));
    } finally {
      setLoadingAssignments(false);
    }
  };

  const run = async (action: () => Promise<unknown>) => {
    setError('');
    setSuccessMessage('');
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
      courseService.saveLesson(
        selectedLessonId,
        lessonTitle,
        materialBody,
        materialType === 'video' ? materialUrl : ''
      )
    );
    if (!saved) return;
    await loadCourse();
    setSuccessMessage('Lesson saved successfully.');
  };

  const handlePublishClick = () => {
    setPublishError(null);
    setShowPublishModal(true);
  };

  const confirmPublish = async () => {
    const res = await courseService.publishCourse(courseId);
    if (!res.success) {
      setPublishError(res.error || 'Cannot publish an empty course.');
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
        <p style={{ color: 'var(--ink-faint)', fontSize: '0.875rem' }}>Loading course content...</p>
      </div>
    );
  }

  // Sub-view chấm bài nộp file cho Giảng viên (#55)
  if (showGradingView) {
    return (
      <div className={styles.container}>
        <div className={styles.editorHeader}>
          <div>
            <button
              type="button"
              onClick={() => setShowGradingView(false)}
              className={styles.backLink}
            >
              ← {course.title}
            </button>
            <h1 className={styles.title} style={{ marginTop: 6 }}>
              Assignments
            </h1>
          </div>
          {!creatingAssignment && (
            <Button onClick={() => setCreatingAssignment(true)}>New assignment</Button>
          )}
        </div>

        {creatingAssignment && (
          <NewAssignmentForm
            courseId={courseId}
            chapters={course.chapters}
            onCancel={() => setCreatingAssignment(false)}
            onCreated={(created) => {
              setCreatingAssignment(false);
              setAssignments((list) => [...list, created]);
              setSelectedAssignmentId(created.id);
            }}
          />
        )}

        {error && (
          <div className={styles.alertError} role="alert">
            {error}
          </div>
        )}

        {loadingAssignments ? (
          <p style={{ color: 'var(--ink-faint)' }}>Loading assignments...</p>
        ) : assignments.length === 0 ? (
          !creatingAssignment && (
            <div className={styles.emptyState}>
              <p style={{ margin: 0, fontWeight: 600, color: 'var(--ink)' }}>No assignments yet</p>
              <p style={{ margin: '6px 0 0' }}>Create one and learners can upload their work from the course page.</p>
            </div>
          )
        ) : (
          <div>
            {assignments.length > 0 && (
              <div style={{ marginBottom: 16 }}>
                <label htmlFor="assignment-select" style={{ marginRight: 10, fontWeight: 500 }}>
                  Assignment
                </label>
                <select
                  id="assignment-select"
                  value={selectedAssignmentId ?? ''}
                  onChange={(e) => setSelectedAssignmentId(Number(e.target.value))}
                  style={{ padding: '6px 12px', border: '1px solid var(--rule-strong)', borderRadius: 4 }}
                >
                  {assignments.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.title}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {selectedAssignmentId && <SubmissionGrading assessmentId={selectedAssignmentId} />}
          </div>
        )}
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
            {course.chapters.length} chapters
          </p>
        </div>

        <div className={styles.actionGroup}>
          <button
            type="button"
            onClick={handleOpenGrading}
            className={styles.btnOutline}
          >
            <Icon name="grade" /> Assignments
          </button>

          <button
            type="button"
            onClick={() => onOpenQuiz(courseId)}
            className={styles.btnOutline}
          >
            <Icon name="quiz" /> Quiz editor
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

      {successMessage && (
        <Notice tone="success">{successMessage}</Notice>
      )}

      {/* 2-Column Main Workspace */}
      <div className={styles.editorLayout}>
        {/* Left: Course outline */}
        <div className={styles.outlineCard}>
          <div className={styles.outlineHeader}>
            <h2 style={{ fontSize: '0.9375rem', fontWeight: 600, color: 'var(--ink)', margin: 0 }}>
              Course outline
            </h2>
            <span style={{ fontSize: '0.75rem', color: 'var(--ink-faint)' }}>
              {course.chapters.length} chapters
            </span>
          </div>

          <div className={styles.outlineBody}>
            {course.chapters.length === 0 ? (
              <p className={styles.emptyText}>No chapters yet. Click + Add Chapter.</p>
            ) : (
              course.chapters.map((chap, cIdx) => (
                <div key={chap.id} style={{ marginBottom: '8px' }}>
                  <button
                    type="button"
                    onClick={() => setSelectedChapterId(chap.id)}
                    className={`${styles.chapterHeader} ${selectedChapterId === chap.id ? styles.chapterHeaderActive : ''}`}
                    style={{ width: '100%', textAlign: 'left', border: 'none', background: 'transparent' }}
                  >
                    <span>▾ Chapter {cIdx + 1} - {chap.title}</span>
                  </button>

                  <div className={styles.lessonList}>
                    {chap.lessons.map((ls) => (
                      <button
                        key={ls.id}
                        type="button"
                        onClick={() => {
                          setSelectedChapterId(chap.id);
                          selectLesson(ls);
                        }}
                        className={`${styles.lessonItem} ${selectedLessonId === ls.id ? styles.lessonItemActive : ''}`}
                        style={{ width: '100%', textAlign: 'left', border: 'none', background: 'transparent' }}
                      >
                        • {ls.title}
                      </button>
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

        {/* Right: Edit lesson */}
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
                placeholder="In this lesson, you will explore..."
              />

              <FormInput
                label="Material Type"
                name="mat_type"
                type="select"
                value={materialType}
                onChange={(e) => setMaterialType(e.target.value as 'text' | 'video')}
                options={[
                  { value: 'video', label: 'Video' },
                  { value: 'text', label: 'PDF / File / Text Document' },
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
                
                  key={`${selectedLessonId}-${existingFileMaterial?.id ?? 'new'}`}
                  lessonId={selectedLessonId}
                  existingMaterial={existingFileMaterial}
                  onUploadSuccess={async () => {
                    if (!selectedLessonId) return;
                    const detail = await courseService.getLesson(selectedLessonId)
                    const file = detail.materials.find((m) => (m.kind as string) === 'file');
                    if (file) {
                      setExistingFileMaterial({
                        id: file.id,
                        lesson_id: selectedLessonId,
                        title: file.title,
                        file_url: file.url ?? undefined,
                        kind: 'file',
                      });
                    }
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
        title="Publish this course?"
        confirmText="Publish course"
      >
        <p style={{ fontSize: '0.875rem', color: 'var(--ink-soft)', marginBottom: '8px' }}>
          Learners will be able to find this course in the catalog and enroll in it.
        </p>
        {publishError && (
          <Notice tone="error" compact>{publishError}</Notice>
        )}
      </Modal>
    </div>
  );
};