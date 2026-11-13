"""Bộ mô phỏng M1 (#63, đặc tả ở comment giá trị mục tiêu của #67), chạy trên danh mục nhỏ tự dựng.

Danh mục thử: topic a, b (cần a), c (cần b); mục tiêu g gồm a và b. Bốn khoá theo thứ tự file:
c-ab lộ trình dạy a, b; c-c lộ trình dạy c; s-abc tổng quan (0.4) dạy cả ba; f-b chuyên sâu dạy b.
"""

import random
from pathlib import Path

import pytest

from app.recommender.simulation import (
    beginner_check,
    correct_courses,
    evaluate_m1,
    load_catalog,
    one_gap_learners,
    random_hit_probability,
)

TOPICS_CSV = """slug,name,area,level,prerequisites
a,Topic A,python,beginner,
b,Topic B,python,beginner,a
c,Topic C,python,beginner,b
"""

GOALS_CSV = """goal_slug,goal_name,topic_slug,target_mastery
g,Goal G,a,0.7
g,Goal G,b,0.8
"""

COURSES_CSV = """slug,title,level,summary,teaches,requires,weight
c-ab,AB,beginner,,a;b,,1.0
c-c,C,beginner,,c,b,1.0
s-abc,ABC tour,beginner,,a;b;c,,0.4
f-b,B in depth,beginner,,b,a,1.0
"""


@pytest.fixture
def catalog(tmp_path: Path):
    (tmp_path / "topics.csv").write_text(TOPICS_CSV, encoding="utf-8")
    (tmp_path / "goals.csv").write_text(GOALS_CSV, encoding="utf-8")
    (tmp_path / "courses.csv").write_text(COURSES_CSV, encoding="utf-8")
    return load_catalog(tmp_path)


def _slugs(catalog, course_ids) -> set[str]:
    by_id = {course.id: course.slug for course in catalog.courses}
    return {by_id[course_id] for course_id in course_ids}


def test_ids_follow_file_order_like_the_seed(catalog):
    assert catalog.topic_ids == {"a": 1, "b": 2, "c": 3}
    assert [(c.id, c.slug) for c in catalog.courses] == [
        (1, "c-ab"),
        (2, "c-c"),
        (3, "s-abc"),
        (4, "f-b"),
    ]
    assert catalog.courses[2].teaches == ((1, 0.4), (2, 0.4), (3, 0.4))
    assert catalog.courses[1].requires == (2,)
    assert catalog.goals == {"g": {1: 0.7, 2: 0.8}}


def test_missing_weight_column_means_full_weight(tmp_path):
    (tmp_path / "topics.csv").write_text(TOPICS_CSV, encoding="utf-8")
    (tmp_path / "goals.csv").write_text(GOALS_CSV, encoding="utf-8")
    (tmp_path / "courses.csv").write_text(
        "slug,title,level,summary,teaches,requires\nc-ab,AB,beginner,,a;b,\n", encoding="utf-8"
    )

    assert load_catalog(tmp_path).courses[0].teaches == ((1, 1.0), (2, 1.0))


def test_five_learners_per_goal_topic_pair(catalog):
    learners = one_gap_learners(catalog, random.Random(1), per_pair=5)

    assert len(learners) == 10
    assert [(learner.goal, learner.gap_topic) for learner in learners[::5]] == [("g", 1), ("g", 2)]
    assert len({learner.id for learner in learners}) == 10


def test_gap_topic_is_low_and_the_rest_of_the_goal_is_mastered(catalog):
    for learner in one_gap_learners(catalog, random.Random(2), per_pair=20):
        other = 2 if learner.gap_topic == 1 else 1
        assert 0.0 <= learner.mastery[learner.gap_topic] <= 0.4
        assert max(catalog.goals["g"][other], 0.6) <= learner.mastery[other] <= 1.0
        # c không thuộc mục tiêu và không là tiên quyết của topic nào trong mục tiêu
        assert 3 not in learner.mastery


def test_prerequisites_outside_the_goal_are_mastered_from_0_6(tmp_path):
    (tmp_path / "topics.csv").write_text(TOPICS_CSV, encoding="utf-8")
    (tmp_path / "goals.csv").write_text(
        "goal_slug,goal_name,topic_slug,target_mastery\nh,Goal H,c,0.7\n", encoding="utf-8"
    )
    (tmp_path / "courses.csv").write_text(COURSES_CSV, encoding="utf-8")
    catalog = load_catalog(tmp_path)

    for learner in one_gap_learners(catalog, random.Random(3), per_pair=20):
        assert learner.gap_topic == 3
        # a là tiên quyết của tiên quyết: vẫn tính
        assert 0.6 <= learner.mastery[1] <= 1.0
        assert 0.6 <= learner.mastery[2] <= 1.0


def test_courses_teaching_only_mastered_topics_count_as_enrolled(catalog):
    learners = one_gap_learners(catalog, random.Random(4), per_pair=1)
    gap_a, gap_b = learners

    assert _slugs(catalog, gap_a.enrolled) == {"f-b"}
    assert gap_b.enrolled == frozenset()


def test_correct_courses_teach_the_gap_at_full_weight_and_are_not_enrolled(catalog):
    gap_a, gap_b = one_gap_learners(catalog, random.Random(5), per_pair=1)

    # s-abc dạy cả a và b nhưng trọng số 0.4, nên không bao giờ là khoá đúng
    assert _slugs(catalog, correct_courses(catalog, gap_a)) == {"c-ab"}
    assert _slugs(catalog, correct_courses(catalog, gap_b)) == {"c-ab", "f-b"}


def test_same_seed_gives_the_same_population(catalog):
    first = one_gap_learners(catalog, random.Random(6), per_pair=3)
    second = one_gap_learners(catalog, random.Random(6), per_pair=3)

    assert first == second


@pytest.mark.parametrize(
    ("candidates", "correct", "expected"),
    [(10, 1, 0.3), (4, 1, 0.75), (5, 2, 0.9), (2, 1, 1.0), (5, 0, 0.0)],
)
def test_random_hit_probability(candidates, correct, expected):
    assert random_hit_probability(candidates, correct) == pytest.approx(expected)


def test_evaluate_m1_counts_hits_for_every_algorithm(catalog):
    learners = one_gap_learners(catalog, random.Random(7), per_pair=1)

    result = evaluate_m1(catalog, learners)

    assert result.learners == 2
    assert result.hit_rate == {"personalized": 1.0, "most_enrolled": 1.0, "track_order": 1.0}
    # gap a: 3 khoá chưa ghi danh, 1 khoá đúng; gap b: 4 khoá, 2 khoá đúng
    assert result.random_hit_rate == pytest.approx(1.0)
    assert result.by_goal == {
        "g": {"personalized": 1.0, "most_enrolled": 1.0, "track_order": 1.0, "random": 1.0}
    }


def test_evaluate_m1_reports_a_miss(tmp_path):
    # Thứ tự file đặt ba khoá không liên quan lên đầu, nên baseline lộ trình trượt.
    (tmp_path / "topics.csv").write_text(TOPICS_CSV, encoding="utf-8")
    (tmp_path / "goals.csv").write_text(
        "goal_slug,goal_name,topic_slug,target_mastery\ng,Goal G,a,0.7\n", encoding="utf-8"
    )
    (tmp_path / "courses.csv").write_text(
        "slug,title,level,summary,teaches,requires,weight\n"
        "x1,X1,beginner,,c,,1.0\nx2,X2,beginner,,c,,1.0\nx3,X3,beginner,,c,,1.0\n"
        "fix,Fix A,beginner,,a,,1.0\n",
        encoding="utf-8",
    )
    catalog = load_catalog(tmp_path)

    result = evaluate_m1(catalog, one_gap_learners(catalog, random.Random(8), per_pair=4))

    assert result.hit_rate["personalized"] == 1.0
    assert result.hit_rate["track_order"] == 0.0
    assert result.random_hit_rate == pytest.approx(0.75)


def test_beginner_check_lists_three_courses_with_goal_reasons(catalog):
    check = beginner_check(catalog)

    # c-ab: 0.7 + 0.8; s-abc: 0.4 x 1.5; f-b: 0.8 nhân 0.5 vì chưa có nền a
    assert check == {
        "g": [("c-ab", "b", True), ("s-abc", "b", True), ("f-b", "b", True)],
    }
