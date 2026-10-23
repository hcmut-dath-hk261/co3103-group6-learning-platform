"""Gợi ý cá nhân hoá bản v0: xếp khoá học theo khoảng cách giữa mục tiêu và mức nắm vững.

Hàm thuần, không đụng database, để test không cần PostgreSQL. Các giá trị mục tiêu và ngưỡng sẽ
chốt ở tuần 45.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

# Chủ đề tiên quyết coi là đủ nền khi mastery từ mức này trở lên. Chưa có dòng mastery thì tính 0.
PREREQUISITE_MASTERY = 0.5
TOP_N = 3


@dataclass(frozen=True)
class CandidateCourse:
    course_id: int
    requires: Sequence[int]
    # (topic_id, weight) của các chủ đề khoá học dạy
    teaches: Sequence[tuple[int, float]]


@dataclass(frozen=True)
class Scored:
    course_id: int
    score: float
    reason_topic_id: int
    reason_gap: float


def rank_courses(
    candidates: Sequence[CandidateCourse],
    goal_targets: Mapping[int, float],
    mastery: Mapping[int, float],
    n: int = TOP_N,
) -> list[Scored]:
    """Trả tối đa n khoá, điểm cao trước, bằng điểm thì course_id nhỏ trước."""
    scored: list[Scored] = []
    for course in candidates:
        if any(mastery.get(t, 0.0) < PREREQUISITE_MASTERY for t in course.requires):
            continue
        total = 0.0
        best: tuple[float, int, float] | None = None  # (đóng góp, topic_id, gap)
        for topic_id, weight in course.teaches:
            target = goal_targets.get(topic_id)
            if target is None:
                continue
            gap = max(0.0, target - mastery.get(topic_id, 0.0))
            contribution = weight * gap
            total += contribution
            if contribution > 0 and (
                best is None or (contribution, -topic_id) > (best[0], -best[1])
            ):
                best = (contribution, topic_id, gap)
        if best is None:
            continue
        scored.append(Scored(course.course_id, total, best[1], best[2]))
    scored.sort(key=lambda s: (-s.score, s.course_id))
    return scored[:n]
