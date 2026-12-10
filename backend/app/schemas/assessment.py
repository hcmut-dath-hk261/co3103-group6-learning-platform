from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from app import storage
from app.models.assessment import AssessmentKind, AttemptStatus, QuestionKind
from app.pagination import PageParams

# Khớp cột Numeric(6, 2) của points, score và max_score.
Points = Annotated[Decimal, Field(gt=0, max_digits=6, decimal_places=2)]
Score = Annotated[Decimal, Field(ge=0, max_digits=6, decimal_places=2)]


class AssessmentCreate(BaseModel):
    chapter_id: int | None = None
    kind: AssessmentKind
    title: str = Field(min_length=1, max_length=200)
    instructions: str = ""
    due_at: datetime | None = None
    max_attempts: int | None = Field(None, ge=1)
    is_published: bool = False


class AssessmentUpdate(BaseModel):
    # Trường mà cột không nhận null thì khai kiểu không có None: bỏ trống là giữ nguyên, gửi null
    # là 422 thay vì lỗi 500 từ database.
    chapter_id: int | None = None
    title: str = Field(None, min_length=1, max_length=200)
    instructions: str = None
    due_at: datetime | None = None
    max_attempts: int | None = Field(None, ge=1)
    is_published: bool = None


class AssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    chapter_id: int | None
    kind: AssessmentKind
    title: str
    instructions: str
    due_at: datetime | None
    max_attempts: int | None
    is_published: bool
    created_at: datetime
    updated_at: datetime


class OptionCreate(BaseModel):
    position: int
    text: str = Field(min_length=1)
    is_correct: bool


def _distinct_positions(options: list[OptionCreate]) -> list[OptionCreate]:
    if len({o.position for o in options}) != len(options):
        raise ValueError("option positions must be distinct")
    return options


class QuestionCreate(BaseModel):
    position: int
    kind: QuestionKind
    prompt: str = Field(min_length=1)
    points: Points = Decimal("1.00")
    explanation: str = ""
    options: list[OptionCreate] = Field(min_length=2)
    topic_ids: list[int]

    _check_options = field_validator("options")(_distinct_positions)


class QuestionUpdate(BaseModel):
    """Gửi `options` hay `topic_ids` là thay cả danh sách cũ của câu hỏi."""

    position: int = None
    kind: QuestionKind = None
    prompt: str = Field(None, min_length=1)
    points: Points = None
    explanation: str = None
    options: list[OptionCreate] = Field(None, min_length=2)
    topic_ids: list[int] = None

    _check_options = field_validator("options")(_distinct_positions)


class OptionOut(BaseModel):
    id: int
    position: int
    text: str


class OptionInstructorOut(OptionOut):
    is_correct: bool


class QuestionOut(BaseModel):
    """Câu hỏi học viên thấy: không có đáp án đúng, không có lời giải."""

    id: int
    assessment_id: int
    position: int
    kind: QuestionKind
    prompt: str
    points: float
    options: list[OptionOut]
    topic_ids: list[int]


class QuestionInstructorOut(QuestionOut):
    explanation: str
    options: list[OptionInstructorOut]


class AssessmentDetailOut(AssessmentOut):
    # Thử bản của giảng viên trước. Câu hỏi của học viên thiếu is_correct và explanation nên rơi
    # xuống QuestionOut, không bao giờ bị nâng thành bản có đáp án.
    questions: list[
        Annotated[QuestionInstructorOut | QuestionOut, Field(union_mode="left_to_right")]
    ]


class AttemptUpdate(BaseModel):
    answer_ids: list[int]


class AttemptGradeIn(BaseModel):
    score: Score
    max_score: Points | None = None
    feedback: str | None = None

    @field_validator("feedback")
    @classmethod
    def _clean_feedback(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None

    @model_validator(mode="after")
    def _score_within_max(self) -> Self:
        if self.max_score is not None and self.score > self.max_score:
            raise ValueError("score must be less than or equal to max_score")
        return self


class AssessmentAttemptListParams(PageParams):
    status: AttemptStatus | None = None


class AttemptListParams(PageParams):
    course_id: int | None = None
    status: AttemptStatus | None = None


class AttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    user_id: int
    status: AttemptStatus
    started_at: datetime
    submitted_at: datetime | None
    score: float | None
    max_score: float | None
    file_key: str | None
    feedback: str | None
    graded_by_id: int | None
    graded_at: datetime | None

    @computed_field
    @property
    def file_name(self) -> str | None:
        if not self.file_key:
            return None
        return storage.file_name(self.file_key) if "/" in self.file_key else self.file_key


class AttemptListOut(AttemptOut):
    """Một lượt làm trong danh sách chấm bài, kèm tên học viên để giảng viên khỏi đoán theo id."""

    learner_name: str | None = None


class MyAttemptOut(AttemptOut):
    assessment_title: str
    assessment_kind: AssessmentKind
    course_id: int
    course_title: str


class AttemptAnswerOut(BaseModel):
    question_id: int
    selected_option_ids: list[int]
    is_correct: bool | None
    points_awarded: float | None
    explanation: str | None


class AttemptDetailOut(AttemptOut):
    answers: list[AttemptAnswerOut]
