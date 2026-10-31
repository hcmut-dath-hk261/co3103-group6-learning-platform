from app.recommender.personalized import (
    TIER_FOUNDATION,
    TIER_GOAL,
    TIER_NEXT_STEP,
    TIER_OTHER,
    CandidateCourse,
    rank_courses,
)

TARGETS = {1: 0.8, 2: 0.8}


def test_gap_times_weight_orders_courses():
    candidates = [
        CandidateCourse(10, [], [(1, 1.0)]),
        CandidateCourse(11, [], [(1, 1.0), (2, 1.0)]),
    ]
    ranked = rank_courses(candidates, TARGETS, {1: 0.2, 2: 0.2})
    assert [s.course_id for s in ranked] == [11, 10]
    assert ranked[0].score > ranked[1].score


def test_unmet_prerequisite_is_penalized_not_dropped():
    candidates = [
        CandidateCourse(10, [5], [(1, 1.0)]),
        CandidateCourse(11, [], [(1, 1.0)]),
    ]
    # Chưa có mastery cho topic 5: khoá 10 vẫn được gợi ý nhưng điểm bằng một nửa khoá 11.
    ranked = rank_courses(candidates, TARGETS, {})
    assert [s.course_id for s in ranked] == [11, 10]
    assert ranked[1].tier == TIER_GOAL
    assert ranked[1].score == ranked[0].score * 0.5
    # Đủ nền thì không bị phạt, bằng điểm nên course_id nhỏ đứng trước.
    ranked = rank_courses(candidates, TARGETS, {5: 0.6})
    assert [s.course_id for s in ranked] == [10, 11]
    assert ranked[0].score == ranked[1].score


def test_each_unmet_prerequisite_multiplies_the_penalty():
    candidates = [CandidateCourse(10, [5, 6], [(1, 1.0)])]
    (scored,) = rank_courses(candidates, TARGETS, {})
    assert scored.score == 0.8 * 0.5 * 0.5


def test_foundation_course_follows_goal_courses_and_names_the_course_it_prepares_for():
    candidates = [
        CandidateCourse(20, [], [(5, 1.0)]),  # dạy topic 5, ngoài mục tiêu
        CandidateCourse(10, [5], [(1, 1.0)]),  # bậc 1, cần topic 5
    ]
    ranked = rank_courses(candidates, TARGETS, {})
    assert [(s.course_id, s.tier) for s in ranked] == [(10, TIER_GOAL), (20, TIER_FOUNDATION)]
    assert ranked[1].reason_topic_id == 5
    assert ranked[1].because_course_id == 10


def test_foundation_course_is_skipped_once_the_prerequisite_is_met():
    candidates = [
        CandidateCourse(20, [], [(5, 1.0)]),
        CandidateCourse(10, [5], [(1, 1.0)]),
    ]
    ranked = rank_courses(candidates, TARGETS, {5: 0.9})
    assert [(s.course_id, s.tier) for s in ranked] == [(10, TIER_GOAL), (20, TIER_OTHER)]


def test_next_step_course_requires_a_goal_topic():
    candidates = [
        CandidateCourse(30, [1], [(9, 1.0)]),  # cần topic 1 của mục tiêu
        CandidateCourse(31, [], [(8, 1.0)]),  # không liên quan
        CandidateCourse(10, [], [(1, 1.0)]),
    ]
    ranked = rank_courses(candidates, TARGETS, {})
    assert [(s.course_id, s.tier) for s in ranked] == [
        (10, TIER_GOAL),
        (30, TIER_NEXT_STEP),
        (31, TIER_OTHER),
    ]
    assert ranked[1].reason_topic_id == 1
    # Khoá bậc 4 lấy chủ đề đầu tiên (id nhỏ nhất) khoá dạy làm lý do.
    assert ranked[2].reason_topic_id == 8


def test_course_without_gap_falls_to_the_last_tier():
    candidates = [CandidateCourse(10, [], [(1, 1.0)]), CandidateCourse(11, [], [(9, 1.0)])]
    ranked = rank_courses(candidates, TARGETS, {1: 0.9})
    assert [(s.course_id, s.tier) for s in ranked] == [(10, TIER_OTHER), (11, TIER_OTHER)]


def test_higher_tier_always_beats_a_better_score_in_a_lower_tier():
    candidates = [
        CandidateCourse(1, [], [(9, 1.0)]),  # bậc 4
        CandidateCourse(2, [5, 6, 7], [(1, 0.1)]),  # bậc 1 nhưng điểm rất thấp
    ]
    assert [s.course_id for s in rank_courses(candidates, TARGETS, {})] == [2, 1]


def test_reason_topic_is_largest_contribution_and_ties_use_course_id():
    candidates = [
        CandidateCourse(12, [], [(1, 1.0)]),
        CandidateCourse(11, [], [(1, 0.5), (2, 1.0)]),
        CandidateCourse(10, [], [(1, 1.0)]),
    ]
    ranked = rank_courses(candidates, TARGETS, {1: 0.0, 2: 0.0}, n=3)
    assert [s.course_id for s in ranked] == [11, 10, 12]
    by_id = {s.course_id: s for s in ranked}
    assert by_id[11].reason_topic_id == 2


def test_returns_n_courses_and_fewer_only_when_there_are_fewer_candidates():
    candidates = [CandidateCourse(i, [], [(1, 1.0)]) for i in range(1, 6)]
    assert len(rank_courses(candidates, TARGETS, {})) == 3
    assert len(rank_courses(candidates[:2], TARGETS, {})) == 2
    assert rank_courses([], TARGETS, {}) == []
