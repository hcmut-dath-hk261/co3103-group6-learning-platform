from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.models.courses import CourseLevel, CourseStatus, EnrolmentStatus, MaterialKind
from app.models.recommender import TopicRole
from app.pagination import PageParams


class CourseListParams(PageParams):
    q: str | None = None
    topic: str | None = None
    level: CourseLevel | None = None
    sort: Literal["-published_at", "title", "-created_at"] = "-published_at"


class EnrolmentListParams(PageParams):
    status: EnrolmentStatus | None = None


class TopicOut(BaseModel):
    """Một chủ đề lập trình, dùng cho bộ lọc danh mục và form gắn topic."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    description: str


class CourseTopicOut(BaseModel):
    """Chủ đề gắn với một khoá học: khoá dạy chủ đề đó (`teaches`) hay đòi nó làm tiên quyết."""

    topic_id: int
    slug: str
    name: str
    role: TopicRole
    weight: float


class CourseOut(BaseModel):
    """Thẻ khoá học trong danh mục. `topics` để vùng 6 lấy ứng viên gợi ý mà không cần API riêng."""

    id: int
    slug: str
    title: str
    summary: str
    level: CourseLevel
    status: CourseStatus
    instructor_id: int
    instructor_name: str
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    topics: list[CourseTopicOut]


class CourseSummaryOut(BaseModel):
    """Một khoá học xuất hiện như khoá nên học trước, kèm chủ đề tiên quyết mà nó dạy."""

    id: int
    slug: str
    title: str
    level: CourseLevel
    topic_slugs: list[str]


class LessonOut(BaseModel):
    """Bài học trong đề cương. Chỉ có loại học liệu, không có nội dung, để đề cương nhẹ."""

    id: int
    chapter_id: int
    position: int
    title: str
    summary: str
    material_kinds: list[MaterialKind]


class ChapterOut(BaseModel):
    id: int
    course_id: int
    position: int
    title: str
    lessons: list[LessonOut]


class CourseDetailOut(CourseOut):
    prerequisite_courses: list[CourseSummaryOut]
    chapters: list[ChapterOut]


class MaterialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lesson_id: int
    position: int
    kind: MaterialKind
    title: str
    body: str | None = None
    url: str | None = None


class LessonDetailOut(BaseModel):
    id: int
    chapter_id: int
    course_id: int
    position: int
    title: str
    summary: str
    materials: list[MaterialOut]
    prev_lesson_id: int | None = None
    next_lesson_id: int | None = None


class EnrolmentUpdate(BaseModel):
    last_lesson_id: int


class EnrolmentOut(BaseModel):
    id: int
    user_id: int
    course_id: int
    course: CourseOut
    status: EnrolmentStatus
    enrolled_at: datetime
    completed_at: datetime | None = None
    last_lesson_id: int | None = None
    completed_lesson_ids: list[int]
    total_lessons: int
