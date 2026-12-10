import { useState } from 'react';
import { useAuth } from '../../auth';
import { useRouter } from '../../router';
import styles from './InstructorWorkspace.module.css';
import { MyCourses } from './MyCourses';
import { NewCourse } from './NewCourse';
import { CourseEditor } from './CourseEditor';
import { QuizEditor } from './QuizEditor';
import { NewQuiz } from './NewQuiz';
import { LessonDiscussions } from './LessonDiscussions';

export const InstructorWorkspace = () => {
  const [view, setView] = useState<'my_courses' | 'new_course' | 'editor' | 'quiz' | 'new_quiz' | 'discussions'>('my_courses');
  const [activeCourseId, setActiveCourseId] = useState<number>(1);
  const { user, signOut } = useAuth();
  const { navigate } = useRouter();
  const userName = user?.full_name || 'Instructor';

  const handleSignOut = () => {
    signOut();
    navigate('/login');
  };

  const initialChar = userName.charAt(0).toUpperCase() || 'I';

  return (
    <div className={styles.workspace}>
      <header className={styles.header}>
        <div className={styles.headerContainer}>
          <div className={styles.headerLeft}>
            <div className={styles.brand} onClick={() => setView('my_courses')} role="button" tabIndex={0}>
              <div className={styles.brandIcon}>C</div>
              <span className={styles.brandText}>CO3103 · Group 6</span>
            </div>

            {/* Menu điều hướng */}
            <nav className={styles.navMenu}>
              <button
                type="button"
                className={`${styles.navLink} ${view === 'my_courses' ? styles.navLinkActive : ''}`}
                onClick={() => setView('my_courses')}
              >
                Course Authoring
              </button>
              <button
                type="button"
                className={`${styles.navLink} ${view === 'discussions' ? styles.navLinkActive : ''}`}
                onClick={() => setView('discussions')}
              >
                Discussions
              </button>
              <button
                type="button"
                className={styles.navLink}
                onClick={() => { window.location.href = '/catalog'; }}
              >
                Course Catalog
              </button>
              <button
                type="button"
                className={styles.navLink}
                onClick={() => { window.location.href = '/dashboard'; }}
              >
                Dashboard
              </button>
            </nav>
          </div>

          <div className={styles.headerRight}>
            <div className={styles.userProfile}>
              <div className={styles.userAvatar}>{initialChar}</div>
              <span className={styles.userName}>{userName}</span>
            </div>
            <div className={styles.divider} />
            <button
              type="button"
              className={styles.signOutBtn}
              onClick={handleSignOut}
            >
              Sign out
            </button>
          </div>
        </div>
      </header>

      <main className={styles.mainContent}>
        {view === 'my_courses' && (
          <MyCourses
            onCreateCourse={() => setView('new_course')}
            onEditCourse={(id) => {
              setActiveCourseId(id);
              setView('editor');
            }}
          />
        )}

        {view === 'new_course' && (
          <NewCourse
            onCancel={() => setView('my_courses')}
            onCourseCreated={(id) => {
              setActiveCourseId(id);
              setView('editor');
            }}
          />
        )}

        {view === 'editor' && (
          <CourseEditor
            courseId={activeCourseId}
            onBack={() => setView('my_courses')}
            onOpenQuiz={() => {
              setView('quiz');
            }}
          />
        )}

        {view === 'quiz' && (
          <QuizEditor
            courseId={activeCourseId}
            onBack={() => setView('editor')}
          />
        )}

        {view === 'discussions' && <LessonDiscussions />}

        {view === 'new_quiz' && (
          <NewQuiz
            courseId={activeCourseId}
            onCancel={() => setView('editor')}
            onCreateQuiz={() => setView('quiz')}
          />
        )}
      </main>
    </div>
  );
};