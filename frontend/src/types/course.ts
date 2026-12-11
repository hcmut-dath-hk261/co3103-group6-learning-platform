export interface TopicOut {
  id: number;
  slug: string;
  name: string;
  description: string;
}

export interface CourseTopicIn {
  topic_id: number;
  role: 'teaches' | 'requires';
  weight: number;
}

export interface CourseTopicOut {
  topic_id: number;
  slug: string;
  name: string;
  role: 'teaches' | 'requires';
  weight: number;
}

export interface MaterialOut {
  id: number;
  lesson_id: number;
  position: number;
  kind: 'text' | 'video';
  title: string;
  body: string | null;
  url: string | null;
}

export interface LessonOut {
  id: number;
  chapter_id: number;
  position: number;
  title: string;
  summary: string;
  material_kinds: ('text' | 'video')[];
  materials?: MaterialOut[];
}

export interface LessonDetailOut {
  id: number;
  chapter_id: number;
  course_id: number;
  position: number;
  title: string;
  summary: string;
  materials: MaterialOut[];
  prev_lesson_id: number | null;
  next_lesson_id: number | null;
}

export interface ChapterOut {
  id: number;
  course_id: number;
  position: number;
  title: string;
  lessons: LessonOut[];
}

export interface CourseOut {
  id: number;
  slug: string;
  title: string;
  summary: string;
  level: 'beginner' | 'intermediate' | 'advanced';
  status: 'draft' | 'published' | 'unpublished';
  instructor_id: number;
  instructor_name: string;
  published_at: string | null;
  created_at: string;
  updated_at: string;
  topics: CourseTopicOut[];
}

/** A card on the instructor's own course list, with how many learners are active or finished. */
export interface MyCourseOut extends CourseOut {
  learner_count: number;
}

export interface CourseDetailOut extends CourseOut {
  chapters: ChapterOut[];
}

export interface CourseCreate {
  slug: string;
  title: string;
  summary: string;
  level: 'beginner' | 'intermediate' | 'advanced';
  topics: CourseTopicIn[];
}