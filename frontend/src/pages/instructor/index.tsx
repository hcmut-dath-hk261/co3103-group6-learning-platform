import { useRouter } from '../../router';
import { AppHeader } from '../../components/AppHeader';
import { NotificationBell } from '../../components/NotificationBell';
import styles from './InstructorWorkspace.module.css';
import { MyCourses } from './MyCourses';
import { NewCourse } from './NewCourse';
import { CourseEditor } from './CourseEditor';
import { QuizEditor } from './QuizEditor';
import { NewQuiz } from './NewQuiz';
import { LessonDiscussions } from './LessonDiscussions';

type View =
  | { name: 'my_courses' }
  | { name: 'new_course' }
  | { name: 'discussions' }
  | { name: 'editor' | 'quiz' | 'new_quiz'; courseId: number };

// The address bar is the source of truth, so Back, reload and shared links all land on the same screen.
function viewFromPath(pathname: string): View {
  if (pathname === '/instructor/courses/new') return { name: 'new_course' };
  if (pathname === '/instructor/discussions') return { name: 'discussions' };
  const course = pathname.match(/^\/instructor\/courses\/(\d+)(?:\/(quiz|quizzes\/new))?/);
  if (course) {
    const courseId = Number(course[1]);
    if (course[2] === 'quiz') return { name: 'quiz', courseId };
    if (course[2] === 'quizzes/new') return { name: 'new_quiz', courseId };
    return { name: 'editor', courseId };
  }
  return { name: 'my_courses' };
}

export const InstructorWorkspace = () => {
  const { pathname, navigate } = useRouter();
  const view = viewFromPath(pathname);
  const editCourse = (id: number) => navigate(`/instructor/courses/${id}`);

  return (
    <div className={styles.workspace}>
      <AppHeader bell={<NotificationBell />} />

      <main className={styles.mainContent}>
        {view.name === 'my_courses' && (
          <MyCourses onCreateCourse={() => navigate('/instructor/courses/new')} onEditCourse={editCourse} />
        )}

        {view.name === 'new_course' && (
          <NewCourse onCancel={() => navigate('/instructor')} onCourseCreated={editCourse} />
        )}

        {view.name === 'editor' && (
          <CourseEditor
            key={view.courseId}
            courseId={view.courseId}
            onBack={() => navigate('/instructor')}
            onOpenQuiz={(id) => navigate(`/instructor/courses/${id}/quiz`)}
          />
        )}

        {view.name === 'quiz' && (
          <QuizEditor courseId={view.courseId} onBack={() => editCourse(view.courseId)} />
        )}

        {view.name === 'new_quiz' && (
          <NewQuiz
            courseId={view.courseId}
            onCancel={() => editCourse(view.courseId)}
            onCreateQuiz={() => navigate(`/instructor/courses/${view.courseId}/quiz`)}
          />
        )}

        {view.name === 'discussions' && <LessonDiscussions />}
      </main>
    </div>
  );
};

export default InstructorWorkspace;
