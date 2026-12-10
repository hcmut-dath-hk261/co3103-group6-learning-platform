import { useEffect, useState } from 'react';
import { errorMessage } from '../../api';
import { FormInput } from '../../components';
import { LessonDiscussion } from '../../components/LessonDiscussion';
import { courseService } from '../../services/courseService';
import type { CourseDetailOut, CourseOut } from '../../types/course';
import styles from './InstructorWorkspace.module.css';

// Learner questions on the instructor's own lessons; the API lets the course owner read and reply.
export const LessonDiscussions = () => {
  const [courses, setCourses] = useState<CourseOut[] | null>(null);
  const [courseId, setCourseId] = useState<number | null>(null);
  const [course, setCourse] = useState<CourseDetailOut | null>(null);
  const [lessonId, setLessonId] = useState<number | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    courseService.getMyCourses()
      .then((items) => {
        if (!active) return;
        setCourses(items);
        setCourseId(items[0]?.id ?? null);
      })
      .catch((cause) => { if (active) setError(errorMessage(cause, 'Could not load your courses.')); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (courseId === null) return;
    let active = true;
    courseService.getCourseDetail(courseId)
      .then((detail) => {
        if (!active) return;
        setCourse(detail);
        setLessonId(detail.chapters.flatMap((chapter) => chapter.lessons)[0]?.id ?? null);
      })
      .catch((cause) => { if (active) setError(errorMessage(cause, 'Could not load this course.')); });
    return () => { active = false; };
  }, [courseId]);

  const lessonOptions = (course?.chapters ?? []).flatMap((chapter) =>
    chapter.lessons.map((lesson) => ({ value: lesson.id, label: `${chapter.title} · ${lesson.title}` })),
  );

  return (
    <div className={styles.container}>
      <div className={styles.headerRow}>
        <div>
          <span className={styles.eyebrow}>INSTRUCTOR</span>
          <h1 className={styles.title}>Lesson Discussions</h1>
          <p className={styles.subtitle}>Read and answer learner questions on your lessons.</p>
        </div>
      </div>

      {error && <div className={styles.alertError} role="alert">{error}</div>}

      {courses === null && !error && <p className={styles.subtitle}>Loading your courses…</p>}
      {courses?.length === 0 && <p className={styles.subtitle}>You have no courses yet.</p>}

      {courses && courses.length > 0 && (
        <>
          <FormInput
            label="Course"
            name="discussion_course"
            type="select"
            value={courseId ?? ''}
            onChange={(event) => {
              setError('');
              setCourse(null);
              setLessonId(null);
              setCourseId(Number(event.target.value));
            }}
            options={courses.map((item) => ({ value: item.id, label: item.title }))}
          />
          {course && lessonOptions.length === 0 && <p className={styles.subtitle}>This course has no lessons yet.</p>}
          {lessonOptions.length > 0 && (
            <FormInput
              label="Lesson"
              name="discussion_lesson"
              type="select"
              value={lessonId ?? ''}
              onChange={(event) => setLessonId(Number(event.target.value))}
              options={lessonOptions}
            />
          )}
          {lessonId !== null && <LessonDiscussion lessonId={lessonId} allowQuestions={false} />}
        </>
      )}
    </div>
  );
};
