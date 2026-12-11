from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.courses import CourseLevel, CourseStatus, EnrolmentStatus, MaterialKind
from app.models.recommender import TopicRole
from app.pagination import PageParams

SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


def _trimmed_title(value: str | None) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    if not (1 <= len(trimmed) <= 200):
        raise ValueError("title must be 1 to 200 characters after trimming spaces")
    return trimmed


class CourseListParams(PageParams):
    q: str | None = None
    topic: str | None = None
    level: CourseLevel | None = None
    sort: Literal["-published_at", "title", "-created_at"] = "-published_at"


class MyCourseListParams(PageParams):
    q: str | None = None
    status: CourseStatus | None = None
    level: CourseLevel | None = None
    sort: Literal["-updated_at", "-created_at", "title"] = "-updated_at"


class AdminCourseListParams(PageParams):
    q: str | None = None
    status: CourseStatus | None = None
    level: CourseLevel | None = None
    instructor_id: int | None = None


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


class MyCourseOut(CourseOut):
    """Thẻ khoá học trong trang của giảng viên: thêm số học viên đang học hoặc đã hoàn thành."""

    learner_count: int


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


class CourseAdminOut(BaseModel):
    """Số liệu báo cáo theo khoá học cho màn hình quản trị (#64)."""

    id: int
    slug: str
    title: str
    level: CourseLevel
    status: CourseStatus
    instructor_id: int
    instructor_name: str
    enrolled_count: int
    completed_count: int
    completion_rate: float
    average_score: float | None = None
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime


class MaterialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lesson_id: int
    position: int
    kind: MaterialKind
    title: str
    body: str | None = None
    url: str | None = None
    # Tên file gốc khi kind là file, tải bytes qua GET /api/materials/{id}/file.
    file_name: str | None = None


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


class CourseTopicIn(BaseModel):
    topic_id: int
    role: TopicRole
    weight: float = Field(1.0, gt=0.0, le=1.0)


def _distinct_course_topics(topics: list[CourseTopicIn] | None) -> list[CourseTopicIn] | None:
    if topics is None:
        return None
    if len({(t.topic_id, t.role) for t in topics}) != len(topics):
        raise ValueError("duplicate (topic_id, role) in course topics")
    return topics


class CourseCreate(BaseModel):
    slug: str = Field(min_length=1, max_length=120, pattern=SLUG_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    summary: str = ""
    level: CourseLevel
    topics: list[CourseTopicIn] = Field(default_factory=list)

    _check_title = field_validator("title")(_trimmed_title)
    _check_topics = field_validator("topics")(_distinct_course_topics)


class CourseUpdate(BaseModel):
    slug: str = Field(None, min_length=1, max_length=120, pattern=SLUG_PATTERN)
    title: str = Field(None, min_length=1, max_length=200)
    summary: str = None
    level: CourseLevel = None
    topics: list[CourseTopicIn] = None
    instructor_id: int = None

    _check_title = field_validator("title")(_trimmed_title)
    _check_topics = field_validator("topics")(_distinct_course_topics)


class ChapterCreate(BaseModel):
    position: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)

    _check_title = field_validator("title")(_trimmed_title)


class ChapterUpdate(BaseModel):
    position: int = Field(None, ge=1)
    title: str = Field(None, min_length=1, max_length=200)

    _check_title = field_validator("title")(_trimmed_title)


class LessonCreate(BaseModel):
    position: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    summary: str = ""

    _check_title = field_validator("title")(_trimmed_title)


class LessonUpdate(BaseModel):
    position: int = Field(None, ge=1)
    title: str = Field(None, min_length=1, max_length=200)
    summary: str = None

    _check_title = field_validator("title")(_trimmed_title)


class MaterialCreate(BaseModel):
    position: int = Field(ge=1)
    kind: MaterialKind
    title: str = Field(min_length=1, max_length=200)
    body: str | None = None
    url: str | None = Field(None, max_length=500)

    _check_title = field_validator("title")(_trimmed_title)


class MaterialUpdate(BaseModel):
    position: int = Field(None, ge=1)
    kind: MaterialKind = None
    title: str = Field(None, min_length=1, max_length=200)
    body: str | None = None
    url: str | None = Field(None, max_length=500)

    _check_title = field_validator("title")(_trimmed_title)
