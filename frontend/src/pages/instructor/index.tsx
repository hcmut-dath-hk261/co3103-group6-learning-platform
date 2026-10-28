import React, { useState } from 'react';
import { MyCourses } from './MyCourses';
import { NewCourse } from './NewCourse';
import { CourseEditor } from './CourseEditor';
import { QuizEditor } from './QuizEditor';

export const InstructorWorkspace: React.FC = () => {
  const [view, setView] = useState<'my_courses' | 'new_course' | 'editor' | 'quiz'>('my_courses');
  const [activeCourseId, setActiveCourseId] = useState<number>(1);

  return (
    <div style={{ minHeight: '100vh', backgroundColor: '#f9fafb' }}>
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
          onOpenQuiz={(id) => {
            setActiveCourseId(id);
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
    </div>
  );
};