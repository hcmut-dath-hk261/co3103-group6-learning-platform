import { errorMessage, request } from '../api';
import type { CourseDetailOut, CourseOut, TopicOut, CourseCreate, LessonDetailOut, MaterialOut } from '../types/course';
import type { QuizOut, QuizQuestion } from '../types/assessment';

type Page<T> = { items: T[]; total: number; page: number; page_size: number };

type AssessmentOut = {
  id: number;
  course_id: number;
  kind: 'quiz' | 'assignment';
  title: string;
  instructions: string;
  is_published: boolean;
};

type QuestionInstructorOut = {
  id: number;
  assessment_id: number;
  position: number;
  kind: 'single_choice' | 'multiple_choice';
  prompt: string;
  options: { id: number; position: number; text: string; is_correct: boolean }[];
  topic_ids: number[];
};

type AssessmentDetailOut = AssessmentOut & { questions: QuestionInstructorOut[] };

const DEFAULT_QUIZ_TITLE = 'Knowledge Check';

function json(method: string, body?: unknown): RequestInit {
  return body === undefined ? { method } : { method, body: JSON.stringify(body) };
}

function nextPosition(items: { position: number }[]): number {
  return items.reduce((max, item) => Math.max(max, item.position), 0) + 1;
}

function toQuiz(detail: AssessmentDetailOut): QuizOut {
  return {
    id: detail.id,
    course_id: detail.course_id,
    title: detail.title,
    instructions: detail.instructions,
    is_published: detail.is_published,
    questions: detail.questions.map((q) => ({
      id: q.id,
      quiz_id: detail.id,
      position: q.position,
      kind: q.kind,
      prompt: q.prompt,
      topic_id: q.topic_ids[0] ?? 0,
      options: q.options.map((o) => ({ id: o.id, text: o.text, is_correct: o.is_correct })),
    })),
  };
}

function questionBody(q: QuizQuestion, position: number) {
  return {
    position,
    kind: q.kind,
    prompt: q.prompt,
    points: 1,
    options: q.options.map((opt, i) => ({ position: i + 1, text: opt.text, is_correct: opt.is_correct })),
    topic_ids: [q.topic_id],
  };
}

// Sau khi đã có người làm bài, server từ chối sửa câu hỏi (409), nên câu không đổi thì không gửi lại.
function isUnchanged(saved: QuestionInstructorOut, body: ReturnType<typeof questionBody>): boolean {
  return saved.position === body.position
    && saved.kind === body.kind
    && saved.prompt === body.prompt
    && saved.topic_ids.join() === body.topic_ids.join()
    && saved.options.length === body.options.length
    && saved.options.every((o, i) => o.text === body.options[i].text && o.is_correct === body.options[i].is_correct);
}

async function upsertMaterial(
  lesson: LessonDetailOut,
  kind: 'text' | 'video',
  title: string,
  content: string,
): Promise<void> {
  if (!content) return;
  const body = kind === 'text' ? { title, body: content, url: null } : { title, body: null, url: content };
  const existing = lesson.materials.find((m) => m.kind === kind);
  if (existing) {
    await request<MaterialOut>(`/api/materials/${existing.id}`, json('PATCH', body));
  } else {
    const created = await request<MaterialOut>(
      `/api/lessons/${lesson.id}/materials`,
      json('POST', { ...body, kind, position: nextPosition(lesson.materials) }),
    );
    lesson.materials.push(created);
  }
}

// Mọi hàm gọi API thật qua request(), hàm này tự gắn token của phiên đăng nhập.
export const courseService = {
  getTopics: (): Promise<TopicOut[]> => request<TopicOut[]>('/api/topics'),

  getMyCourses: async (): Promise<CourseOut[]> =>
    (await request<Page<CourseOut>>('/api/me/courses?page_size=100')).items,

  getCourseDetail: (id: number): Promise<CourseDetailOut> => request<CourseDetailOut>(`/api/courses/${id}`),

  createCourse: (data: CourseCreate): Promise<CourseDetailOut> =>
    request<CourseDetailOut>('/api/courses', json('POST', data)),

  updateCourse: (id: number, data: Partial<CourseCreate>): Promise<CourseDetailOut> =>
    request<CourseDetailOut>(`/api/courses/${id}`, json('PATCH', data)),

  // Server trả 409 empty_course khi chưa có chương, bài và học liệu; màn hình hiện nguyên lời báo đó.
  publishCourse: async (id: number): Promise<{ success: boolean; error?: string }> => {
    try {
      await request<CourseDetailOut>(`/api/courses/${id}/publish`, json('POST'));
      return { success: true };
    } catch (cause) {
      return { success: false, error: errorMessage(cause, 'Could not publish this course.') };
    }
  },

  unpublishCourse: async (id: number): Promise<void> => {
    await request<CourseDetailOut>(`/api/courses/${id}/unpublish`, json('POST'));
  },

  addChapter: async (courseId: number, title: string): Promise<void> => {
    const course = await request<CourseDetailOut>(`/api/courses/${courseId}`);
    await request(`/api/courses/${courseId}/chapters`, json('POST', { title, position: nextPosition(course.chapters) }));
  },

  addLesson: async (courseId: number, chapterId: number, title: string, summary: string): Promise<void> => {
    const course = await request<CourseDetailOut>(`/api/courses/${courseId}`);
    const chapter = course.chapters.find((ch) => ch.id === chapterId);
    if (!chapter) throw new Error('Chapter not found.');
    await request(`/api/chapters/${chapterId}/lessons`, json('POST', { title, summary, position: nextPosition(chapter.lessons) }));
  },

  // Giảng viên sở hữu khoá được đọc bài mà không cần ghi danh, kèm toàn bộ học liệu.
  getLesson: (lessonId: number): Promise<LessonDetailOut> => request<LessonDetailOut>(`/api/lessons/${lessonId}`),

  // Mỗi bài giữ tối đa một học liệu chữ và một video: có rồi thì sửa, chưa có thì tạo.
  saveLesson: async (lessonId: number, title: string, text: string, videoUrl: string): Promise<LessonDetailOut> => {
    const lesson = await request<LessonDetailOut>(`/api/lessons/${lessonId}`);
    if (title.trim() && title.trim() !== lesson.title) {
      await request(`/api/lessons/${lessonId}`, json('PATCH', { title: title.trim() }));
    }
    const name = title.trim() || lesson.title;
    await upsertMaterial(lesson, 'text', `${name} · Reading`, text.trim());
    await upsertMaterial(lesson, 'video', `${name} · Video`, videoUrl.trim());
    return request<LessonDetailOut>(`/api/lessons/${lessonId}`);
  },

  // Màn hình soạn quiz làm việc với quiz đầu tiên của khoá; khoá chưa có quiz thì trả bản nháp id 0.
  getCourseQuiz: async (courseId: number): Promise<QuizOut> => {
    const assessments = await request<AssessmentOut[]>(`/api/courses/${courseId}/assessments`);
    const quiz = assessments.find((a) => a.kind === 'quiz');
    if (!quiz) {
      return { id: 0, course_id: courseId, title: DEFAULT_QUIZ_TITLE, instructions: '', questions: [], is_published: false };
    }
    return toQuiz(await request<AssessmentDetailOut>(`/api/assessments/${quiz.id}`));
  },

  // Đồng bộ quiz trên màn hình với server: xoá câu đã bỏ, sửa câu cũ, thêm câu mới, rồi xuất bản
  // khi quiz có ít nhất một câu. Trả về quiz đọc lại từ server để câu mới mang id thật.
  saveCourseQuiz: async (quiz: QuizOut): Promise<QuizOut> => {
    let assessmentId = quiz.id;
    if (assessmentId === 0) {
      const created = await request<AssessmentOut>(
        `/api/courses/${quiz.course_id}/assessments`,
        json('POST', { kind: 'quiz', title: quiz.title, instructions: quiz.instructions, is_published: false }),
      );
      assessmentId = created.id;
    } else {
      await request(`/api/assessments/${assessmentId}`, json('PATCH', { title: quiz.title, instructions: quiz.instructions }));
    }

    const saved = await request<AssessmentDetailOut>(`/api/assessments/${assessmentId}`);
    const keptIds = new Set(quiz.questions.map((q) => q.id));
    for (const q of saved.questions) {
      if (!keptIds.has(q.id)) await request(`/api/questions/${q.id}`, json('DELETE'));
    }
    // Chỉ có xoá và thêm cuối, không có kéo thả, nên gán lại vị trí theo thứ tự tăng dần không đụng chỗ của câu khác.
    const savedById = new Map(saved.questions.map((q) => [q.id, q]));
    for (const [i, q] of quiz.questions.entries()) {
      const body = questionBody(q, i + 1);
      const current = savedById.get(q.id);
      if (current) {
        if (!isUnchanged(current, body)) await request(`/api/questions/${q.id}`, json('PATCH', body));
      } else {
        await request(`/api/assessments/${assessmentId}/questions`, json('POST', body));
      }
    }

    const published = quiz.questions.length > 0;
    if (published !== saved.is_published) {
      await request(`/api/assessments/${assessmentId}`, json('PATCH', { is_published: published }));
    }
    return toQuiz(await request<AssessmentDetailOut>(`/api/assessments/${assessmentId}`));
  },

  // Thêm vào cho giảng viên đọc báo cáo khoá học (#64) và chấm bài nộp file (#55)
  // 1. Lấy báo cáo số liệu khoá học (#64)
  getCourseReport: (courseId: number | string) => {
    return request<CourseReportData>(`/api/courses/${courseId}/reports`);
  },

  // 2. Lấy danh sách bài nộp file của học viên (#55)
  getSubmissions: (assessmentId: number | string) => {
    return request<SubmissionItem[]>(`/api/assessments/${assessmentId}/submissions`);
  },

  // 3. Giảng viên chấm điểm và nhập phản hồi (#55)
  gradeSubmission: (submissionId: number | string, data: { grade: number; feedback: string }) => {
    return request(`/api/submissions/${submissionId}/grade`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  // 4. Upload hoặc Thay thế học liệu file (#64, #70)
  uploadFileMaterial: async (lessonId: number | string, file: File, title: string, materialId?: number) => {
    const token = localStorage.getItem('token') || localStorage.getItem('access_token') || '';
    const formData = new FormData();
    formData.append('file', file);
    formData.append('title', title);

    const url = materialId 
      ? `/api/materials/${materialId}/file`            // PUT thay thế file cũ (#70)
      : `/api/lessons/${lessonId}/materials/file`;      // POST tạo học liệu file mới (#70)

    const response = await fetch(url, {
      method: materialId ? 'PUT' : 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: formData,
    });

    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err.detail || err.message || 'Không thể tải file lên server');
    }
    return response.json();
  },
};

// Kiểu dữ liệu Báo cáo khoá học (#64)
export interface CourseReportData {
  total_enrollments: number; // Số ghi danh
  completion_rate: number;   // Tỉ lệ hoàn thành (%)
  average_grade: number;     // Điểm trung bình
}

// Kiểu dữ liệu Bài nộp file (#55)
export interface SubmissionItem {
  id: number;
  student_id: number;
  student_name: string;
  student_email?: string;
  file_url: string;
  file_name?: string;
  grade: number | null;
  feedback: string | null;
  submitted_at: string;
}

// Kiểu dữ liệu Học liệu file (#64, #70)
export interface FileMaterial {
  id: number;
  lesson_id: number;
  title: string;
  file_url?: string;
  file_size?: number;
  kind: 'file';
}


