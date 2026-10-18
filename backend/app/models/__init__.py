"""Import mọi model ở đây để Base.metadata và Alembic thấy đủ bảng."""

from app.models.admin import AuditLog
from app.models.assessment import (
    AnswerSelection,
    Assessment,
    Attempt,
    AttemptAnswer,
    Question,
    QuestionOption,
)
from app.models.courses import Chapter, Course, Enrolment, Lesson, LessonProgress, Material
from app.models.interaction import ContentReport, Notification, Post, Thread
from app.models.recommender import (
    CourseTopic,
    Goal,
    GoalTopic,
    QuestionTopic,
    Recommendation,
    Topic,
    TopicMastery,
)
from app.models.users import User

__all__ = [
    "AnswerSelection",
    "Assessment",
    "Attempt",
    "AttemptAnswer",
    "AuditLog",
    "Chapter",
    "ContentReport",
    "Course",
    "CourseTopic",
    "Enrolment",
    "Goal",
    "GoalTopic",
    "Lesson",
    "LessonProgress",
    "Material",
    "Notification",
    "Post",
    "Question",
    "QuestionOption",
    "QuestionTopic",
    "Recommendation",
    "Thread",
    "Topic",
    "TopicMastery",
    "User",
]
