from app.recommender import recommend_most_enrolled, recommend_track_order
from app.recommender.types import ALGORITHM_MOST_ENROLLED, ALGORITHM_TRACK_ORDER

# Course 1 has 3 enrollments, course 2 has 2, course 3 has 2, course 4 has 1.
ENROLLMENTS = [(10, 1), (11, 1), (12, 1), (10, 2), (11, 2), (12, 3), (13, 3), (13, 4)]
CATALOG = [1, 2, 3, 4, 5]


def test_most_enrolled_orders_by_count_with_id_tiebreak():
    rows = recommend_most_enrolled(99, ENROLLMENTS, [], CATALOG)
    assert [r.course_id for r in rows] == [1, 2, 3]
    assert [r.rank for r in rows] == [1, 2, 3]
    assert all(r.algorithm == ALGORITHM_MOST_ENROLLED for r in rows)
    assert all(r.user_id == 99 for r in rows)
    assert rows[0].score == 3.0


def test_most_enrolled_skips_courses_the_learner_has():
    rows = recommend_most_enrolled(99, ENROLLMENTS, [1], CATALOG)
    assert [r.course_id for r in rows] == [2, 3, 4]


def test_most_enrolled_includes_unenrolled_courses_when_needed():
    rows = recommend_most_enrolled(99, ENROLLMENTS, [1, 2, 3], CATALOG)
    assert [r.course_id for r in rows] == [4, 5]


def test_most_enrolled_only_recommends_catalog_courses():
    rows = recommend_most_enrolled(99, [(1, 777)] * 5, [], [1, 2])
    assert [r.course_id for r in rows] == [1, 2]


def test_most_enrolled_has_a_reason():
    rows = recommend_most_enrolled(99, ENROLLMENTS, [], CATALOG)
    assert all(r.reason for r in rows)


def test_most_enrolled_empty_catalog():
    assert recommend_most_enrolled(99, ENROLLMENTS, [], []) == []


TRACK = [5, 3, 1, 2, 4]


def test_track_order_follows_the_fixed_order():
    rows = recommend_track_order(99, TRACK, [])
    assert [r.course_id for r in rows] == [5, 3, 1]
    assert [r.rank for r in rows] == [1, 2, 3]
    assert all(r.algorithm == ALGORITHM_TRACK_ORDER for r in rows)


def test_track_order_skips_taken_and_keeps_order():
    rows = recommend_track_order(99, TRACK, [5, 1])
    assert [r.course_id for r in rows] == [3, 2, 4]


def test_track_order_returns_fewer_when_track_is_nearly_finished():
    rows = recommend_track_order(99, TRACK, [5, 3, 1, 2])
    assert [r.course_id for r in rows] == [4]


def test_track_order_ignores_duplicates_in_the_track():
    rows = recommend_track_order(99, [1, 1, 2, 2, 3], [])
    assert [r.course_id for r in rows] == [1, 2, 3]


def test_track_order_everything_taken():
    assert recommend_track_order(99, TRACK, TRACK) == []
