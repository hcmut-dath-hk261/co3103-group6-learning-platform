import { useState, useEffect } from 'react';
import { Button, FormInput, Modal } from '../../components';
import type { CourseDetailOut } from '../../types/course';
import { courseService } from '../../services/courseService';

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
    alert('Lesson saved successfully!');
  };

  const handlePublishClick = () => {
    setPublishError(null);
    setShowPublishModal(true);
  };

  const confirmPublish = async () => {
    const res = await courseService.publishCourse(courseId);
    if (!res.success) {
      setPublishError(res.error || 'Cannot publish empty course.');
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

  if (!course) return <div className="p-8">Loading course editor...</div>;

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-6">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 border-b pb-4">
        <div>
          <button onClick={onBack} className="text-xs text-blue-600 hover:underline mb-1">
            ← My Courses / {course.title}
          </button>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-gray-900">{course.title}</h1>
            <span className={`text-xs px-2 py-0.5 rounded font-medium ${course.status === 'published' ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-700'}`}>
              {course.status === 'published' ? 'Published' : 'Draft'}
            </span>
          </div>
          <span className="text-xs text-gray-500">0 students · {course.chapters.length} chapters</span>
        </div>

        <div className="flex items-center gap-3">
          <Button type="button" onClick={() => onOpenQuiz(courseId)} ariaLabel="Open Quiz Editor">
            📝 Quiz Editor
          </Button>

          {course.status === 'published' ? (
            <Button type="button" onClick={handleUnpublish} ariaLabel="Unpublish course">
              Unpublish
            </Button>
          ) : (
            <Button type="button" onClick={handlePublishClick} ariaLabel="Publish course">
              Publish
            </Button>
          )}
        </div>
      </div>

      {/* 2-Column Main Workspace */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Left Column: Course outline */}
        <div className="bg-white border border-gray-200 rounded-lg p-4 space-y-4 shadow-sm md:col-span-1">
          <div className="flex justify-between items-center border-b pb-2">
            <h2 className="font-semibold text-gray-900">Course outline</h2>
            <span className="text-xs text-gray-500">{course.chapters.length} chapters</span>
          </div>

          <div className="space-y-3 max-h-[60vh] overflow-y-auto">
            {course.chapters.length === 0 ? (
              <p className="text-xs text-gray-400 py-4 text-center">No chapters yet. Click + Add Chapter.</p>
            ) : (
              course.chapters.map((chap, cIdx) => (
                <div key={chap.id} className="space-y-1">
                  <div
                    onClick={() => setSelectedChapterId(chap.id)}
                    className={`font-medium text-sm p-2 rounded cursor-pointer flex justify-between ${selectedChapterId === chap.id ? 'bg-gray-100 text-gray-900 font-semibold' : 'text-gray-700'}`}
                  >
                    <span>▾ Chapter {cIdx + 1} - {chap.title}</span>
                  </div>

                  <div className="pl-4 space-y-1">
                    {chap.lessons.map((ls) => (
                      <div
                        key={ls.id}
                        onClick={() => {
                          setSelectedChapterId(chap.id);
                          selectLesson(ls);
                        }}
                        className={`text-xs p-1.5 rounded cursor-pointer ${selectedLessonId === ls.id ? 'bg-blue-50 text-blue-700 font-semibold' : 'text-gray-600 hover:bg-gray-50'}`}
                      >
                        • {ls.title}
                      </div>
                    ))}
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="pt-2 border-t flex gap-2">
            <Button type="button" onClick={() => setShowChapterModal(true)} ariaLabel="Add chapter">
              + Add Chapter
            </Button>
            <Button
              type="button"
              disabled={!selectedChapterId}
              onClick={() => setShowLessonModal(true)}
              ariaLabel="Add lesson"
            >
              + Add Lesson
            </Button>
          </div>
        </div>

        {/* Right Column: Edit lesson */}
        <div className="bg-white border border-gray-200 rounded-lg p-6 space-y-5 shadow-sm md:col-span-2">
          <h2 className="font-semibold text-gray-900 border-b pb-2">Edit lesson</h2>

          {selectedLessonId ? (
            <div className="space-y-4">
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
                <div className="border-2 border-dashed border-gray-300 rounded p-6 text-center text-gray-500">
                  <span className="text-xl block">📄</span>
                  <span className="text-sm">Drop a file here or browse files</span>
                </div>
              )}

              <div className="flex justify-end pt-3">
                <Button type="button" onClick={handleSaveLesson} ariaLabel="Save lesson changes">
                  Save Lesson
                </Button>
              </div>
            </div>
          ) : (
            <p className="text-gray-400 text-sm py-12 text-center">Select or add a lesson from the left panel to begin editing.</p>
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
        <p className="text-sm text-gray-600 mb-2">
          Are you sure you want to publish this course? Once published, learners will be able to discover and enroll in it.
        </p>
        {publishError && (
          <div className="p-3 bg-red-50 text-red-700 text-xs rounded border border-red-200 mt-2">
            ⚠️ {publishError}
          </div>
        )}
      </Modal>
    </div>
  );
};