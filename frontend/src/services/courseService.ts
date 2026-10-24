import type { CourseDetailOut, CourseOut, TopicOut, CourseCreate, ChapterOut, LessonOut, MaterialOut } from '../types/course';
import type { QuizOut } from '../types/assessment';

const STORAGE_KEY = 'mock_instructor_courses';
const QUIZ_STORAGE_KEY = 'mock_course_quizzes';

export const mockTopics: TopicOut[] = [
  { id: 1, slug: 'web.react', name: 'React Framework', description: 'Kiến thức React và Hook' },
  { id: 2, slug: 'web.typescript', name: 'TypeScript Cơ bản', description: 'Type, Interface và Generic' },
  { id: 3, slug: 'prog.algorithms', name: 'Thuật toán & Cấu trúc dữ liệu', description: 'Nền tảng CS' },
  { id: 4, slug: 'web.css', name: 'CSS & Flexbox', description: 'Dựng giao diện web' },
];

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
    return Promise.resolve(mockTopics);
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
        const found = mockTopics.find((m) => m.id === t.topic_id);
        return {
          topic_id: t.topic_id,
          slug: found?.slug || 'unknown',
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
          const found = mockTopics.find((m) => m.id === t.topic_id);
          return {
            topic_id: t.topic_id,
            slug: found?.slug || 'unknown',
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
    const course = list.find((c: CourseDetailOut) => c.id === id(courseId));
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

  getCourseQuiz: async (courseId: number): Promise<QuizOut> => {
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
  }
};

function id(n: number) {
  return n;
}