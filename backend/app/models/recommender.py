"""Bốn phần proposal thêm cho hướng nâng cao 2. Owner: recommender."""

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models._types import CreatedAt, str_enum


class TopicRole(enum.StrEnum):
    TEACHES = "teaches"
    REQUIRES = "requires"  # chủ đề tiên quyết, dùng để loại ứng viên chưa đủ nền


class Algorithm(enum.StrEnum):
    PERSONALIZED = "personalized"
    MOST_ENROLLED = "most_enrolled"  # baseline 1
    TRACK_ORDER = "track_order"  # baseline 2


class RecommendationContext(enum.StrEnum):
    DASHBOARD = "dashboard"
    COURSE_COMPLETION = "course_completion"
    SIMULATION = "simulation"  # học viên giả lập khi đánh giá, không hiện cho người thật


class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")


class CourseTopic(Base):
    __tablename__ = "course_topics"

    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[TopicRole] = mapped_column(str_enum(TopicRole), primary_key=True)
    # Khoá học dạy chủ đề này nhiều hay ít, từ 0 đến 1. Là một chiều của vector chủ đề khoá học.
    weight: Mapped[float] = mapped_column(Float, default=1.0)


class QuestionTopic(Base):
    """Giảng viên gắn chủ đề cho từng câu hỏi (user story của giảng viên trong proposal)."""

    __tablename__ = "question_topics"

    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True
    )


class Goal(Base):
    """Mục tiêu học viên chọn khi đăng ký, ví dụ 'Build a small web service'. Nhóm seed sẵn."""

    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")


class GoalTopic(Base):
    """Mục tiêu cần những chủ đề nào, ở mức nào. Khoảng cách giữa mức này và mức hiện tại là gap."""

    __tablename__ = "goal_topics"

    goal_id: Mapped[int] = mapped_column(
        ForeignKey("goals.id", ondelete="CASCADE"), primary_key=True
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True
    )
    target_mastery: Mapped[float] = mapped_column(Float, default=0.8)


class TopicMastery(Base):
    """Mức nắm vững từng chủ đề của từng học viên, cập nhật sau mỗi lượt quiz được chấm.

    Giữ số liệu thô bên cạnh điểm, để đổi công thức thì tính lại được từ đầu.
    """

    __tablename__ = "topic_mastery"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True
    )
    correct_count: Mapped[int] = mapped_column(Integer, default=0)
    answered_count: Mapped[int] = mapped_column(Integer, default=0)
    mastery: Mapped[float] = mapped_column(Float)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Recommendation(CreatedAt, Base):
    """Mỗi khoá học được gợi ý là một dòng. Một lần gợi ý (cùng batch_id) thường có ba dòng."""

    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, default=uuid.uuid4)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"))
    algorithm: Mapped[Algorithm] = mapped_column(str_enum(Algorithm))
    context: Mapped[RecommendationContext] = mapped_column(str_enum(RecommendationContext))
    rank: Mapped[int] = mapped_column(Integer)
    # Baseline track_order không có điểm, nên score có thể rỗng.
    score: Mapped[Decimal | None] = mapped_column(Numeric(8, 5))
    # Tiêu chí nghiệm thu: mỗi gợi ý cá nhân hoá nêu ít nhất một chủ đề làm lý do. Hai baseline
    # (most_enrolled, track_order) không xét chủ đề nên reason_topic_id để rỗng.
    reason: Mapped[str] = mapped_column(Text)
    reason_topic_id: Mapped[int | None] = mapped_column(
        ForeignKey("topics.id", ondelete="RESTRICT")
    )
    # Ba mốc để đo tỉ lệ học viên làm theo gợi ý.
    shown_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    clicked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    enrolled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
