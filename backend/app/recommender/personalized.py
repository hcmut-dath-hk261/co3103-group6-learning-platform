"""Gợi ý cá nhân hoá bản v0: xếp khoá học theo khoảng cách giữa mục tiêu và mức nắm vững.

Hàm thuần, không đụng database, để test không cần PostgreSQL. Các giá trị mục tiêu, ngưỡng và hệ số
phạt sẽ chốt ở tuần 45.

Học viên có mục tiêu luôn nhận đủ n khoá nếu còn đủ n khoá ứng viên. Khoá được chia thành bốn bậc,
bậc thấp luôn đứng trước bậc cao; trong cùng bậc xếp theo điểm giảm dần, bằng điểm thì course_id nhỏ
trước:

1. Dạy chủ đề của mục tiêu mà học viên còn thiếu. Chủ đề tiên quyết chưa đủ nền không loại khoá,
   chỉ nhân điểm với UNMET_PREREQUISITE_FACTOR cho mỗi chủ đề thiếu.
2. Khoá nền: dạy một chủ đề tiên quyết (còn thiếu) của khoá bậc 1.
3. Khoá bước tiếp: có chủ đề tiên quyết nằm trong mục tiêu.
4. Mọi khoá còn lại.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

# Chủ đề tiên quyết coi là đủ nền khi mastery từ mức này trở lên. Chưa có dòng mastery thì tính 0.
PREREQUISITE_MASTERY = 0.5
# Mỗi chủ đề tiên quyết chưa đủ nền nhân điểm của khoá bậc 1 với hệ số này.
UNMET_PREREQUISITE_FACTOR = 0.5
TOP_N = 3

TIER_GOAL = 1
TIER_FOUNDATION = 2
TIER_NEXT_STEP = 3
TIER_OTHER = 4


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
    tier: int = TIER_GOAL
    # Chỉ có ở bậc 2: khoá bậc 1 mà khoá này là nền cho
    because_course_id: int | None = None


def _goal_score(
    course: CandidateCourse,
    goal_targets: Mapping[int, float],
    mastery: Mapping[int, float],
) -> tuple[float, int, float] | None:
    """(điểm chưa phạt, chủ đề lý do, gap của chủ đề đó), None nếu khoá không có gap nào."""
    total = 0.0
    best: tuple[float, int, float] | None = None  # (đóng góp, topic_id, gap)
    for topic_id, weight in course.teaches:
        target = goal_targets.get(topic_id)
        if target is None:
            continue
        gap = max(0.0, target - mastery.get(topic_id, 0.0))
        contribution = weight * gap
        total += contribution
        if contribution > 0 and (best is None or (contribution, -topic_id) > (best[0], -best[1])):
            best = (contribution, topic_id, gap)
    if best is None:
        return None
    return total, best[1], best[2]


def rank_courses(
    candidates: Sequence[CandidateCourse],
    goal_targets: Mapping[int, float],
    mastery: Mapping[int, float],
    n: int = TOP_N,
) -> list[Scored]:
    """Trả tối đa n khoá: bậc thấp trước, trong bậc điểm cao trước, bằng điểm thì course_id nhỏ."""
    tier1: dict[int, Scored] = {}
    for course in candidates:
        found = _goal_score(course, goal_targets, mastery)
        if found is None:
            continue
        total, topic_id, gap = found
        unmet = sum(1 for t in course.requires if mastery.get(t, 0.0) < PREREQUISITE_MASTERY)
        score = total * UNMET_PREREQUISITE_FACTOR**unmet
        tier1[course.course_id] = Scored(course.course_id, score, topic_id, gap, TIER_GOAL)

    by_id = {c.course_id: c for c in candidates}

    # Bậc 2: topic còn thiếu -> khoá bậc 1 tốt nhất cần nó (điểm cao nhất, bằng điểm thì id nhỏ).
    needed_by: dict[int, Scored] = {}
    for scored in sorted(tier1.values(), key=lambda s: (-s.score, s.course_id)):
        for topic_id in by_id[scored.course_id].requires:
            if mastery.get(topic_id, 0.0) < PREREQUISITE_MASTERY:
                needed_by.setdefault(topic_id, scored)

    tier2: dict[int, Scored] = {}
    for course in candidates:
        if course.course_id in tier1:
            continue
        taught = {topic_id for topic_id, _ in course.teaches}
        options = [t for t in needed_by if t in taught]
        if not options:
            continue
        # Chủ đề lý do: phục vụ khoá bậc 1 điểm cao nhất, rồi chủ đề còn yếu nhất, rồi id nhỏ.
        topic_id = min(
            options,
            key=lambda t: (-needed_by[t].score, needed_by[t].course_id, mastery.get(t, 0.0), t),
        )
        target = needed_by[topic_id]
        tier2[course.course_id] = Scored(
            course.course_id,
            target.score,
            topic_id,
            PREREQUISITE_MASTERY - mastery.get(topic_id, 0.0),
            TIER_FOUNDATION,
            target.course_id,
        )

    # Bậc 3: có chủ đề tiên quyết nằm trong mục tiêu. Điểm là tổng gap của các chủ đề đó.
    tier3: dict[int, Scored] = {}
    for course in candidates:
        if course.course_id in tier1 or course.course_id in tier2:
            continue
        gaps = {
            t: max(0.0, goal_targets[t] - mastery.get(t, 0.0))
            for t in course.requires
            if t in goal_targets
        }
        if not gaps:
            continue
        topic_id = min(gaps, key=lambda t: (-gaps[t], t))
        tier3[course.course_id] = Scored(
            course.course_id, sum(gaps.values()), topic_id, gaps[topic_id], TIER_NEXT_STEP
        )

    # Bậc 4: phần còn lại, lý do là chủ đề đầu tiên (id nhỏ nhất) mà khoá dạy.
    tier4: dict[int, Scored] = {}
    for course in candidates:
        taken = course.course_id in tier1 or course.course_id in tier2 or course.course_id in tier3
        if taken or not course.teaches:
            continue
        topic_id = min(topic_id for topic_id, _ in course.teaches)
        tier4[course.course_id] = Scored(course.course_id, 0.0, topic_id, 0.0, TIER_OTHER)

    ranked: list[Scored] = []
    for tier in (tier1, tier2, tier3, tier4):
        ranked.extend(sorted(tier.values(), key=lambda s: (-s.score, s.course_id)))
    return ranked[:n]
