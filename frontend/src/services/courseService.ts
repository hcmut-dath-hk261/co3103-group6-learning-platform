import type { CourseDetailOut, CourseOut, TopicOut, CourseCreate, ChapterOut, LessonOut, MaterialOut } from '../types/course';
import type { QuizOut } from '../types/assessment';

const STORAGE_KEY = 'mock_instructor_courses';
const QUIZ_STORAGE_KEY = 'mock_course_quizzes';

const defaultTopics: TopicOut[] = [
  { id: 1, slug: 'web.react', name: 'React Framework', description: '' },
  { id: 2, slug: 'web.typescript', name: 'TypeScript Basics', description: '' },
  { id: 3, slug: 'web.javascript', name: 'JavaScript Modern', description: '' },
  { id: 4, slug: 'ui.ux-design', name: 'UI/UX Design Fundamentals', description: '' },
  { id: 5, slug: 'db.sql', name: 'Relational Database & SQL', description: '' },
  { id: 6, slug: 'python.basics', name: 'Python Basics', description: '' },
];

let cachedTopics: TopicOut[] = [];

const initialCourses: CourseDetailOut[] = [
  {
    id: 1,
    slug: 'react-co-ban-cho-nguoi-moi',
    title: 'React Cơ Bản Cho Người Mới',
    summary: 'Khóa học nhập môn React từ cơ bản tới nâng cao.',
    level: 'beginner',
    status: 'draft',
    instructor_id: 101,
    instructor_name: 'Giảng viên Vùng 2',
    published_at: null,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    topics: [
      { topic_id: 1, slug: 'web.react', name: 'React Framework', role: 'teaches', weight: 1.0 },
    ],
    chapters: []
  }
];

function getStoredCourses(): CourseDetailOut[] {
  const data = localStorage.getItem(STORAGE_KEY);
  if (!data) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(initialCourses));
    return initialCourses;
  }
  return JSON.parse(data);
}

function saveCourses(courses: CourseDetailOut[]) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(courses));
}

export const courseService = {
  getTopics: async (): Promise<TopicOut[]> => {
    try {
      const res = await fetch('/api/topics');
      if (res.ok) {
        cachedTopics = await res.json();
        return cachedTopics;
      }
    } catch (err) {
      console.warn('Chưa kết nối được API /api/topics, dùng fallback:', err);
    }
    return cachedTopics.length > 0 ? cachedTopics : defaultTopics;
  },

  getMyCourses: async (): Promise<CourseOut[]> => {
    return Promise.resolve(getStoredCourses());
  },

  getCourseDetail: async (id: number): Promise<CourseDetailOut | null> => {
    const list = getStoredCourses();
    return Promise.resolve(list.find((c: CourseDetailOut) => c.id === id) || null);
  },

  createCourse: async (data: CourseCreate): Promise<CourseDetailOut> => {
    const list = getStoredCourses();
    const newCourse: CourseDetailOut = {
      id: Date.now(),
      slug: data.slug,
      title: data.title,
      summary: data.summary,
      level: data.level,
      status: 'draft',
      instructor_id: 101,
      instructor_name: 'Giảng viên Hiện Tại',
      published_at: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      topics: data.topics.map((t) => {
        const found = cachedTopics.find((m) => m.id === t.topic_id);
        return {
          topic_id: t.topic_id,
          slug: found?.slug || 'topic',
          name: found?.name || 'Topic',
          role: t.role,
          weight: t.weight
        };
      }),
      chapters: []
    };
    list.unshift(newCourse);
    saveCourses(list);
    return Promise.resolve(newCourse);
  },

  updateCourse: async (id: number, data: Partial<CourseCreate>): Promise<CourseDetailOut> => {
    const list = getStoredCourses();
    const idx = list.findIndex((c: CourseDetailOut) => c.id === id);
    if (idx === -1) throw new Error('Course not found');
    const current = list[idx];
    
    const updatedTopics = data.topics
      ? data.topics.map((t) => {
          const found = cachedTopics.find((m) => m.id === t.topic_id);
          return {
            topic_id: t.topic_id,
            slug: found?.slug || 'topic',
            name: found?.name || 'Topic',
            role: t.role,
            weight: t.weight
          };
        })
      : current.topics;

    list[idx] = {
      ...current,
      ...data,
      topics: updatedTopics,
      updated_at: new Date().toISOString()
    };
    saveCourses(list);
    return Promise.resolve(list[idx]);
  },

  publishCourse: async (id: number): Promise<{ success: boolean; error?: string }> => {
    const list = getStoredCourses();
    const course = list.find((c: CourseDetailOut) => c.id === id);
    if (!course) return { success: false, error: 'Không tìm thấy khoá học.' };

    const hasChapter = course.chapters.length > 0;
    const hasLesson = hasChapter && course.chapters.some((ch: ChapterOut) => ch.lessons.length > 0);
    const hasMaterial = hasLesson && course.chapters.some((ch: ChapterOut) => 
      ch.lessons.some((ls: LessonOut) => (ls.materials?.length || 0) > 0)
    );

    if (!hasMaterial) {
      return { success: false, error: 'Để xuất bản, khoá học cần ít nhất 1 chương, 1 bài học và 1 học liệu!' };
    }

    course.status = 'published';
    course.published_at = new Date().toISOString();
    saveCourses(list);
    return { success: true };
  },

  unpublishCourse: async (id: number): Promise<void> => {
    const list = getStoredCourses();
    const course = list.find((c: CourseDetailOut) => c.id === id);
    if (course) {
      course.status = 'unpublished';
      saveCourses(list);
    }
  },

  addChapter: async (courseId: number, title: string): Promise<CourseDetailOut> => {
    const list = getStoredCourses();
    const course = list.find((c: CourseDetailOut) => c.id === courseId);
    if (!course) throw new Error('Course not found');
    const newChapter: ChapterOut = {
      id: Date.now(),
      course_id: courseId,
      position: course.chapters.length + 1,
      title,
      lessons: []
    };
    course.chapters.push(newChapter);
    saveCourses(list);
    return course;
  },

  addLesson: async (courseId: number, chapterId: number, title: string, summary: string): Promise<CourseDetailOut> => {
    const list = getStoredCourses();
    const course = list.find((c: CourseDetailOut) => c.id === courseId);
    if (!course) throw new Error('Course not found');
    const chapter = course.chapters.find((ch: ChapterOut) => ch.id === chapterId);
    if (!chapter) throw new Error('Chapter not found');

    const newLesson: LessonOut = {
      id: Date.now(),
      chapter_id: chapterId,
      position: chapter.lessons.length + 1,
      title,
      summary,
      material_kinds: [],
      materials: []
    };
    chapter.lessons.push(newLesson);
    saveCourses(list);
    return course;
  },

  addMaterial: async (
    courseId: number,
    chapterId: number,
    lessonId: number,
    material: { kind: 'text' | 'video'; title: string; body?: string; url?: string }
  ): Promise<CourseDetailOut> => {
    const list = getStoredCourses();
    const course = list.find((c: CourseDetailOut) => c.id === courseId);
    if (!course) throw new Error('Course not found');
    const chapter = course.chapters.find((ch: ChapterOut) => ch.id === chapterId);
    const lesson = chapter?.lessons.find((l: LessonOut) => l.id === lessonId);
    if (!lesson) throw new Error('Lesson not found');

    if (!lesson.materials) lesson.materials = [];
    const newMat: MaterialOut = {
      id: Date.now(),
      lesson_id: lessonId,
      position: lesson.materials.length + 1,
      kind: material.kind,
      title: material.title,
      body: material.kind === 'text' ? (material.body || '') : null,
      url: material.kind === 'video' ? (material.url || '') : null
    };
    lesson.materials.push(newMat);
    if (!lesson.material_kinds.includes(material.kind)) {
      lesson.material_kinds.push(material.kind);
    }
    saveCourses(list);
    return course;
  },

  // Đọc Quiz theo đúng chuẩn assessment.md
  getCourseQuiz: async (courseId: number): Promise<QuizOut> => {
    try {
      const res = await fetch(`/api/courses/${courseId}/assessments`);
      if (res.ok) {
        const data = await res.json();
        const assessments = Array.isArray(data) ? data : (data.items || []);
        if (assessments.length > 0) {
          // Lấy chi tiết câu hỏi từ assessment đầu tiên
          const detailRes = await fetch(`/api/assessments/${assessments[0].id}`);
          if (detailRes.ok) {
            return await detailRes.json();
          }
        }
      }
    } catch (err) {
      console.warn('Lấy quiz từ API thất bại, chuyển sang bộ nhớ đệm:', err);
    }

    const raw = localStorage.getItem(`${QUIZ_STORAGE_KEY}_${courseId}`);
    if (raw) return JSON.parse(raw);
    return {
      id: courseId,
      course_id: courseId,
      title: 'UX Foundations - Knowledge Check',
      instructions: 'Trả lời các câu hỏi sau để hoàn thành bài test.',
      questions: [],
      is_published: false
    };
  },

  saveCourseQuiz: async (quiz: QuizOut): Promise<void> => {
    localStorage.setItem(`${QUIZ_STORAGE_KEY}_${quiz.course_id}`, JSON.stringify(quiz));

    try {
      const res = await fetch(`/api/courses/${quiz.course_id}/assessments`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          kind: 'quiz',
          title: quiz.title,
          instructions: quiz.instructions || '',
          is_published: false
        })
      });

      if (res.ok) {
        const assessment = await res.json();
        const assessmentId = assessment.id || quiz.id;

        if (quiz.questions && quiz.questions.length > 0) {
          for (let i = 0; i < quiz.questions.length; i++) {
            const q = quiz.questions[i];
            await fetch(`/api/assessments/${assessmentId}/questions`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                position: i + 1,
                kind: q.kind || 'multiple_choice',
                prompt: q.prompt,
                points: 1.0,
                explanation: '',
                topic_ids: [q.topic_id || 1],
                options: q.options.map((opt, oIdx) => ({
                  position: oIdx + 1,
                  text: opt.text,
                  is_correct: !!opt.is_correct
                }))
              })
            }).catch(() => undefined);
          }
        }

        await fetch(`/api/assessments/${assessmentId}`, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ is_published: true })
        }).catch(() => undefined);
      }
    } catch (err) {
      console.warn('Lỗi gọi API lưu quiz, giữ lại bản sao lưu localStorage:', err);
    }
  }
};