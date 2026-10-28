import { useRouter } from '../../router'
import { MyCourses } from './MyCourses'
import { NewCourse } from './NewCourse'
import { CourseEditor } from './CourseEditor'
import { NewQuiz } from './NewQuiz'
import { QuizEditor } from './QuizEditor'

export function InstructorCoursesPage() {
  const { pathname, navigate } = useRouter()

  if (pathname === '/instructor/courses/new') {
    return (
      <NewCourse
        onCancel={() => navigate('/instructor/courses')}
        onCourseCreated={(id) => navigate(`/instructor/courses/${id}/edit`)}
      />
    )
  }

  const courseMatch = pathname.match(/\/instructor\/courses\/(\d+)/)
  if (courseMatch) {
    const courseId = Number(courseMatch[1])

    if (pathname.includes('/quizzes/new')) {
      return (
        <NewQuiz
          courseId={courseId}
          onCancel={() => navigate(`/instructor/courses/${courseId}/edit`)}
          onCreateQuiz={() => navigate(`/instructor/courses/${courseId}/edit`)}
        />
      )
    }

    if (pathname.includes('/quizzes/') && pathname.endsWith('/edit')) {
      return (
        <QuizEditor
          courseId={courseId}
          onBack={() => navigate(`/instructor/courses/${courseId}/edit`)}
        />
      )
    }

    return (
      <CourseEditor
        courseId={courseId}
        onBack={() => navigate('/instructor/courses')}
        onOpenQuiz={(quizId) => navigate(`/instructor/courses/${courseId}/quizzes/${quizId}/edit`)}
      />
    )
  }

  return (
    <MyCourses
      onCreateCourse={() => navigate('/instructor/courses/new')}
      onEditCourse={(id) => navigate(`/instructor/courses/${id}/edit`)}
    />
  )
}