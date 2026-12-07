"""Danh mục 30 khoá trong backend/seed (#63), kiểm trên CSV, không cần database.

Quy mô và trọng số chốt ở #61: 10 khoá lộ trình giữ nguyên slug, 8 khoá tổng quan trọng số 0.4,
12 khoá chuyên sâu trọng số 1.0, và topic nào cũng có ít nhất hai khoá dạy.
"""

from collections import Counter

from app.seed import SEED_DIR, _read_csv

TRACK_SLUGS = [
    "python-foundations",
    "python-loops-functions",
    "python-intermediate",
    "python-oop-testing",
    "sql-querying",
    "sql-joins-subqueries",
    "sql-database-design",
    "web-http-routing",
    "web-fastapi",
    "web-flask-django",
]

COURSES = _read_csv(SEED_DIR / "courses.csv")
TOPICS = [row["slug"] for row in _read_csv(SEED_DIR / "topics.csv")]


def _teaches(row: dict[str, str]) -> list[str]:
    return row["teaches"].split(";")


def test_catalog_has_thirty_courses_with_the_track_first():
    assert len(COURSES) == 30
    assert [row["slug"] for row in COURSES[:10]] == TRACK_SLUGS


def test_track_and_focused_courses_weigh_one_and_survey_courses_weigh_0_4():
    # So theo số, vì seed nhận cả "1" lẫn "0.40".
    weights = Counter(float(row["weight"]) for row in COURSES)
    assert weights == {1.0: 22, 0.4: 8}
    assert all(float(row["weight"]) == 1.0 for row in COURSES[:10])


def test_survey_courses_teach_many_topics_and_focused_courses_one_or_two():
    for row in COURSES[10:]:
        count = len(_teaches(row))
        if float(row["weight"]) == 0.4:
            assert count >= 3, row["slug"]
        else:
            assert count in (1, 2), row["slug"]


def test_every_topic_is_taught_by_at_least_two_courses():
    taught = Counter(topic for row in COURSES for topic in _teaches(row))
    assert {topic: taught[topic] for topic in TOPICS if taught[topic] < 2} == {}
