"""Gợi ý cá nhân hoá: đọc dữ liệu học viên, xếp hạng, ghi ba dòng vào recommendations."""

import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.courses import Course, CourseLevel, CourseStatus, Enrolment
from app.models.recommender import (
    Algorithm,
    CourseTopic,
    GoalTopic,
    Recommendation,
    RecommendationContext,
    Topic,
    TopicMastery,
    TopicRole,
)
from app.models.users import User
from app.recommender.baselines import recommend_most_enrolled, recommend_track_order
from app.recommender.personalized import (
    PREREQUISITE_MASTERY,
    TIER_FOUNDATION,
    TIER_GOAL,
    TIER_NEXT_STEP,
    CandidateCourse,
    Scored,
    rank_courses,
)


@dataclass(frozen=True)
class RecommendedCourse:
    rank: int
    course: Course
    score: float
    reason: str
    reason_topic: Topic


def _reason(topic: Topic, mastery: float, target: float) -> str:
    return (
        f"Recommended because you are still building {topic.name} "
        f"(mastery {mastery:.2f}, your goal needs {target:.2f})."
    )


def _reason_for(
    scored: Scored,
    topic: Topic,
    mastery: float,
    goal_targets: dict[int, float],
    courses: dict[int, Course],
) -> str:
    if scored.tier == TIER_GOAL:
        return _reason(topic, mastery, goal_targets[topic.id])
    if scored.tier == TIER_FOUNDATION and scored.because_course_id is not None:
        return (
            f"Learn {topic.name} first to be ready for {courses[scored.because_course_id].title} "
            f"(mastery {mastery:.2f}, that course needs {PREREQUISITE_MASTERY:.2f})."
        )
    if scored.tier == TIER_NEXT_STEP:
        return (
            f"A next step after your goal: this course builds on {topic.name} "
            f"(mastery {mastery:.2f}, your goal needs {goal_targets[topic.id]:.2f})."
        )
    return f"Also worth a look: this course teaches {topic.name}."


_LEVEL_ORDER = {CourseLevel.BEGINNER: 0, CourseLevel.INTERMEDIATE: 1, CourseLevel.ADVANCED: 2}


def log_baselines(
    session: Session,
    user: User,
    batch_id: uuid.UUID,
    context: RecommendationContext = RecommendationContext.DASHBOARD,
) -> None:
    """Ghi top 3 của hai baseline vào recommendations, cùng batch_id với gợi ý cá nhân hoá.

    Hai baseline chạy trên cùng trạng thái học viên nhưng không hiện ra cho học viên, chỉ ghi
    để so sánh. Chúng không xét chủ đề nên score (track_order) và reason_topic_id để rỗng.
    Thứ tự lộ trình chuẩn của baseline 2: cấp độ khoá học từ dễ đến khó, rồi theo course id.
    Không commit: người gọi commit chung với các dòng cá nhân hoá.
    """
    catalog = session.execute(
        select(Course.id, Course.level).where(Course.status == CourseStatus.PUBLISHED)
    ).all()
    catalog_ids = [cid for cid, _ in catalog]
    track_order = [cid for cid, level in sorted(catalog, key=lambda r: (_LEVEL_ORDER[r[1]], r[0]))]
    learner_courses = list(
        session.scalars(select(Enrolment.course_id).where(Enrolment.user_id == user.id))
    )
    enrollments = session.execute(select(Enrolment.user_id, Enrolment.course_id)).all()
    rows = [
        *recommend_most_enrolled(user.id, enrollments, learner_courses, catalog_ids),
        *recommend_track_order(user.id, track_order, learner_courses),
    ]
    for row in rows:
        session.add(
            Recommendation(
                batch_id=batch_id,
                user_id=user.id,
                course_id=row.course_id,
                algorithm=Algorithm(row.algorithm),
                context=context,
                rank=row.rank,
                score=None if row.score is None else Decimal(str(round(row.score, 5))),
                reason=row.reason,
                reason_topic_id=None,
            )
        )


def recommend_for_dashboard(
    session: Session, user: User
) -> tuple[uuid.UUID, list[RecommendedCourse]]:
    batch_id = uuid.uuid4()
    if user.goal_id is None:
        return batch_id, []

    goal_targets = {
        row.topic_id: row.target_mastery
        for row in session.scalars(select(GoalTopic).where(GoalTopic.goal_id == user.goal_id))
    }
    mastery = {
        row.topic_id: row.mastery
        for row in session.scalars(select(TopicMastery).where(TopicMastery.user_id == user.id))
    }
    # Có dòng ghi danh bất kỳ trạng thái nào (kể cả đã rời) là đã ghi danh.
    enrolled = select(Enrolment.course_id).where(Enrolment.user_id == user.id)
    courses = {
        c.id: c
        for c in session.scalars(
            select(Course).where(
                Course.status == CourseStatus.PUBLISHED, Course.id.not_in(enrolled)
            )
        )
    }
    requires: dict[int, list[int]] = {cid: [] for cid in courses}
    teaches: dict[int, list[tuple[int, float]]] = {cid: [] for cid in courses}
    for ct in session.scalars(select(CourseTopic).where(CourseTopic.course_id.in_(courses))):
        if ct.role == TopicRole.REQUIRES:
            requires[ct.course_id].append(ct.topic_id)
        else:
            teaches[ct.course_id].append((ct.topic_id, ct.weight))

    candidates = [CandidateCourse(cid, requires[cid], teaches[cid]) for cid in sorted(courses)]
    top = rank_courses(candidates, goal_targets, mastery)

    topics = {
        t.id: t
        for t in session.scalars(
            select(Topic).where(Topic.id.in_([s.reason_topic_id for s in top]))
        )
    }
    result: list[RecommendedCourse] = []
    for rank, scored in enumerate(top, start=1):
        topic = topics[scored.reason_topic_id]
        reason = _reason_for(scored, topic, mastery.get(topic.id, 0.0), goal_targets, courses)
        score = round(scored.score, 5)
        session.add(
            Recommendation(
                batch_id=batch_id,
                user_id=user.id,
                course_id=scored.course_id,
                algorithm=Algorithm.PERSONALIZED,
                context=RecommendationContext.DASHBOARD,
                rank=rank,
                score=Decimal(str(score)),
                reason=reason,
                reason_topic_id=topic.id,
            )
        )
        result.append(RecommendedCourse(rank, courses[scored.course_id], score, reason, topic))
    log_baselines(session, user, batch_id)
    session.commit()
    return batch_id, result
