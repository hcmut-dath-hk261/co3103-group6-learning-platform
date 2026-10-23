from app.recommender.personalized import CandidateCourse, rank_courses

TARGETS = {1: 0.8, 2: 0.8}


def test_gap_times_weight_orders_courses():
    candidates = [
        CandidateCourse(10, [], [(1, 1.0)]),
        CandidateCourse(11, [], [(1, 1.0), (2, 1.0)]),
    ]
    ranked = rank_courses(candidates, TARGETS, {1: 0.2, 2: 0.2})
    assert [s.course_id for s in ranked] == [11, 10]
    assert ranked[0].score > ranked[1].score


def test_unmet_prerequisite_is_dropped_and_missing_mastery_counts_as_zero():
    candidates = [CandidateCourse(10, [5], [(1, 1.0)])]
    assert rank_courses(candidates, TARGETS, {}) == []
    assert rank_courses(candidates, TARGETS, {5: 0.6}) != []


def test_course_without_gap_or_outside_goal_is_dropped():
    candidates = [CandidateCourse(10, [], [(1, 1.0)]), CandidateCourse(11, [], [(9, 1.0)])]
    assert rank_courses(candidates, TARGETS, {1: 0.9}) == []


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


def test_returns_at_most_n():
    candidates = [CandidateCourse(i, [], [(1, 1.0)]) for i in range(1, 6)]
    assert len(rank_courses(candidates, TARGETS, {})) == 3
