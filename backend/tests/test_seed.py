"""Seed đợt đầu (#15), chạy trên PostgreSQL thật.

Database máy mình có thể đã chạy seed thật, nên phần lớn test dùng CSV, email và slug khoá học
riêng của test để lần chạy đầu tiên đúng là lần đầu.
"""

from pathlib import Path

import pytest
from sqlalchemy import func, select

from app import seed as seed_module
from app.config import settings
from app.models.assessment import Assessment, Question, QuestionKind, QuestionOption
from app.models.courses import Chapter, Course, CourseStatus, Lesson, Material, MaterialKind
from app.models.recommender import CourseTopic, Goal, GoalTopic, QuestionTopic, Topic, TopicRole
from app.models.users import Role, User
from app.security import verify_password
from app.seed import SEED_DIR, SeedError, _read_csv, seed
from tests.conftest import needs_db

pytestmark = needs_db

PASSWORDS = {
    "seed_learner_password": "learner password",
    "seed_instructor_password": "instructor password",
    "seed_admin_password": "admin password",
}

TOPICS_CSV = """slug,name,area,level,prerequisites
seedtest.loops,Loops,python,beginner,
seedtest.functions,Functions,python,beginner,seedtest.loops
"""

GOALS_CSV = """goal_slug,goal_name,topic_slug,target_mastery
seedtest-basics,Learn the basics,seedtest.loops,0.7
seedtest-basics,Learn the basics,seedtest.functions,0.6
"""

COURSES_CSV = """slug,title,level,summary,teaches,requires,weight
seedtest-python,Seed test Python,beginner,"Loops, functions",seedtest.loops;seedtest.functions,,0.4
seedtest-next,Seed test next,intermediate,Functions again,seedtest.functions,seedtest.loops,1.0
"""


@pytest.fixture
def trial_accounts(monkeypatch: pytest.MonkeyPatch) -> None:
    """Đặt mật khẩu thử và đổi email ba tài khoản sang email riêng của test."""
    for field, value in PASSWORDS.items():
        monkeypatch.setattr(settings, field, value)
    monkeypatch.setattr(
        seed_module,
        "TRIAL_ACCOUNTS",
        tuple(
            (email.replace("@example.com", "@seed.test"), *rest)
            for email, *rest in seed_module.TRIAL_ACCOUNTS
        ),
    )


@pytest.fixture
def seed_dir(tmp_path: Path) -> Path:
    (tmp_path / "topics.csv").write_text(TOPICS_CSV, encoding="utf-8")
    (tmp_path / "goals.csv").write_text(GOALS_CSV, encoding="utf-8")
    (tmp_path / "courses.csv").write_text(COURSES_CSV, encoding="utf-8")
    return tmp_path


def _row_counts(session) -> dict[str, int]:
    tables = {
        "topics": Topic,
        "goals": Goal,
        "goal_topics": GoalTopic,
        "users": User,
        "courses": Course,
        "course_topics": CourseTopic,
        "chapters": Chapter,
        "lessons": Lesson,
        "materials": Material,
        "assessments": Assessment,
        "questions": Question,
        "question_options": QuestionOption,
        "question_topics": QuestionTopic,
    }
    return {
        name: session.scalar(select(func.count()).select_from(model))
        for name, model in tables.items()
    }


def _goal_topics(session, goal_slug: str) -> dict[str, float]:
    rows = session.execute(
        select(Topic.slug, GoalTopic.target_mastery)
        .join(GoalTopic, GoalTopic.topic_id == Topic.id)
        .join(Goal, Goal.id == GoalTopic.goal_id)
        .where(Goal.slug == goal_slug)
    )
    return dict(rows.all())


def test_first_run_loads_topics_goals_and_trial_accounts(db_session, trial_accounts, seed_dir):
    report = seed(db_session, seed_dir)

    assert (report.topics, report.goals, report.goal_topics) == (2, 1, 2)
    assert db_session.scalars(select(Topic.name).where(Topic.slug == "seedtest.loops")).one() == (
        "Loops"
    )
    goal = db_session.scalars(select(Goal).where(Goal.slug == "seedtest-basics")).one()
    assert (goal.title, goal.description) == ("Learn the basics", "")
    assert _goal_topics(db_session, "seedtest-basics") == {
        "seedtest.loops": 0.7,
        "seedtest.functions": 0.6,
    }

    assert len(report.created_accounts) == 3
    password_field = {email: field for email, *_, field in seed_module.TRIAL_ACCOUNTS}
    users = db_session.scalars(select(User).where(User.email.in_(password_field))).all()
    assert {user.role for user in users} == {Role.LEARNER, Role.INSTRUCTOR, Role.ADMIN}
    for user in users:
        password = PASSWORDS[password_field[user.email]]
        assert password not in user.password_hash
        assert verify_password(password, user.password_hash)


def test_second_run_adds_no_duplicate(db_session, trial_accounts, seed_dir):
    seed(db_session, seed_dir)
    before = _row_counts(db_session)

    report = seed(db_session, seed_dir)

    assert _row_counts(db_session) == before
    assert report.created_accounts == []
    assert report.created_courses == []


def test_rerun_matches_by_slug_and_takes_new_names_from_csv(db_session, trial_accounts, seed_dir):
    seed(db_session, seed_dir)
    topic_id = db_session.scalars(select(Topic.id).where(Topic.slug == "seedtest.loops")).one()
    (seed_dir / "topics.csv").write_text(TOPICS_CSV.replace(",Loops,", ",For and while loops,"))
    (seed_dir / "goals.csv").write_text(GOALS_CSV.replace("0.7", "0.9"))

    seed(db_session, seed_dir)

    db_session.expire_all()
    topic = db_session.scalars(select(Topic).where(Topic.slug == "seedtest.loops")).one()
    assert (topic.id, topic.name) == (topic_id, "For and while loops")
    assert _goal_topics(db_session, "seedtest-basics")["seedtest.loops"] == 0.9


def test_existing_account_keeps_its_password(db_session, trial_accounts, seed_dir, monkeypatch):
    seed(db_session, seed_dir)
    monkeypatch.setattr(settings, "seed_admin_password", "a different password")

    seed(db_session, seed_dir)

    admin = db_session.scalars(select(User).where(User.email == "admin@seed.test")).one()
    assert verify_password(PASSWORDS["seed_admin_password"], admin.password_hash)


def _trial_goal_slugs(session) -> dict[str, str | None]:
    rows = session.execute(
        select(User.email, Goal.slug)
        .outerjoin(Goal, Goal.id == User.goal_id)
        .where(User.email.like("%@seed.test"))
    )
    return dict(rows.all())


def test_trial_learner_gets_the_trial_goal_and_others_none(
    db_session, trial_accounts, seed_dir, monkeypatch
):
    monkeypatch.setattr(seed_module, "TRIAL_LEARNER_GOAL", "seedtest-basics")

    seed(db_session, seed_dir)

    assert _trial_goal_slugs(db_session) == {
        "learner@seed.test": "seedtest-basics",
        "instructor@seed.test": None,
        "admin@seed.test": None,
    }


def test_rerun_fills_a_missing_trial_learner_goal(
    db_session, trial_accounts, seed_dir, monkeypatch
):
    seed(db_session, seed_dir)
    assert _trial_goal_slugs(db_session)["learner@seed.test"] is None

    monkeypatch.setattr(seed_module, "TRIAL_LEARNER_GOAL", "seedtest-basics")
    seed(db_session, seed_dir)

    assert _trial_goal_slugs(db_session)["learner@seed.test"] == "seedtest-basics"


def test_rerun_keeps_a_goal_the_trial_learner_already_has(
    db_session, trial_accounts, seed_dir, monkeypatch
):
    other = GOALS_CSV + "seedtest-other,Another goal,seedtest.loops,0.5\n"
    (seed_dir / "goals.csv").write_text(other, encoding="utf-8")
    monkeypatch.setattr(seed_module, "TRIAL_LEARNER_GOAL", "seedtest-other")
    seed(db_session, seed_dir)

    monkeypatch.setattr(seed_module, "TRIAL_LEARNER_GOAL", "seedtest-basics")
    seed(db_session, seed_dir)

    assert _trial_goal_slugs(db_session)["learner@seed.test"] == "seedtest-other"


def test_repository_trial_goal_exists_in_goals_csv():
    goal_slugs = {row["goal_slug"] for row in _read_csv(SEED_DIR / "goals.csv")}
    assert seed_module.TRIAL_LEARNER_GOAL in goal_slugs


def test_missing_password_stops_before_writing(db_session, trial_accounts, seed_dir, monkeypatch):
    monkeypatch.setattr(settings, "seed_instructor_password", "")
    before = _row_counts(db_session)

    with pytest.raises(SeedError, match="SEED_INSTRUCTOR_PASSWORD"):
        seed(db_session, seed_dir)

    assert _row_counts(db_session) == before


def test_goal_with_unknown_topic_is_refused(db_session, trial_accounts, seed_dir):
    (seed_dir / "goals.csv").write_text(GOALS_CSV + "seedtest-basics,Learn the basics,nope,0.5\n")

    with pytest.raises(SeedError, match="dòng 4: topic nope"):
        seed(db_session, seed_dir)


def _course_topics(session, course_id: int, role: TopicRole) -> set[str]:
    rows = session.scalars(
        select(Topic.slug)
        .join(CourseTopic, CourseTopic.topic_id == Topic.id)
        .where(CourseTopic.course_id == course_id, CourseTopic.role == role)
    )
    return set(rows)


def _chapters(session, course_id: int) -> list[Chapter]:
    query = select(Chapter).where(Chapter.course_id == course_id).order_by(Chapter.position)
    return list(session.scalars(query))


def test_first_run_generates_published_courses_from_template(db_session, trial_accounts, seed_dir):
    report = seed(db_session, seed_dir)

    assert report.created_courses == ["seedtest-python", "seedtest-next"]
    instructor_id = db_session.scalars(
        select(User.id).where(User.email == "instructor@seed.test")
    ).one()
    course = db_session.scalars(select(Course).where(Course.slug == "seedtest-python")).one()
    assert (course.title, course.summary, course.level) == (
        "Seed test Python",
        "Loops, functions",
        "beginner",
    )
    assert course.instructor_id == instructor_id
    assert course.status == CourseStatus.PUBLISHED
    assert course.published_at is not None
    assert _course_topics(db_session, course.id, TopicRole.TEACHES) == {
        "seedtest.loops",
        "seedtest.functions",
    }
    assert _course_topics(db_session, course.id, TopicRole.REQUIRES) == set()
    following = db_session.scalars(select(Course.id).where(Course.slug == "seedtest-next")).one()
    assert _course_topics(db_session, following, TopicRole.REQUIRES) == {"seedtest.loops"}

    chapters = _chapters(db_session, course.id)
    assert [(chapter.position, chapter.title) for chapter in chapters] == [
        (1, "Loops"),
        (2, "Functions"),
    ]
    for chapter in chapters:
        lessons = db_session.scalars(
            select(Lesson).where(Lesson.chapter_id == chapter.id).order_by(Lesson.position)
        ).all()
        assert [lesson.position for lesson in lessons] == [1, 2]
        assert chapter.title in lessons[0].title
        for lesson in lessons:
            material = db_session.scalars(
                select(Material).where(Material.lesson_id == lesson.id)
            ).one()
            assert material.kind == MaterialKind.TEXT
            assert chapter.title in material.body

        quiz = db_session.scalars(
            select(Assessment).where(Assessment.chapter_id == chapter.id)
        ).one()
        assert (quiz.course_id, quiz.kind, quiz.is_published) == (course.id, "quiz", True)
        questions = db_session.scalars(
            select(Question).where(Question.assessment_id == quiz.id).order_by(Question.position)
        ).all()
        assert len(questions) == 3
        topic_slug = db_session.scalars(
            select(Topic.slug).where(Topic.name == chapter.title, Topic.slug.like("seedtest.%"))
        ).one()
        for question in questions:
            tags = db_session.scalars(
                select(Topic.slug)
                .join(QuestionTopic, QuestionTopic.topic_id == Topic.id)
                .where(QuestionTopic.question_id == question.id)
            ).all()
            assert tags == [topic_slug]
            correct = db_session.scalars(
                select(QuestionOption.text).where(
                    QuestionOption.question_id == question.id, QuestionOption.is_correct
                )
            ).all()
            expected = 1 if question.kind == QuestionKind.SINGLE_CHOICE else 2
            assert len(correct) == expected


def _weights(session, course_id: int) -> dict[tuple[str, TopicRole], float]:
    rows = session.execute(
        select(Topic.slug, CourseTopic.role, CourseTopic.weight)
        .join(CourseTopic, CourseTopic.topic_id == Topic.id)
        .where(CourseTopic.course_id == course_id)
    )
    return {(slug, role): weight for slug, role, weight in rows}


def test_taught_topics_take_the_course_weight_and_requires_stay_at_one(
    db_session, trial_accounts, seed_dir
):
    seed(db_session, seed_dir)

    survey, following = (
        db_session.scalars(select(Course.id).where(Course.slug == slug)).one()
        for slug in ("seedtest-python", "seedtest-next")
    )
    assert _weights(db_session, survey) == {
        ("seedtest.loops", TopicRole.TEACHES): 0.4,
        ("seedtest.functions", TopicRole.TEACHES): 0.4,
    }
    assert _weights(db_session, following) == {
        ("seedtest.functions", TopicRole.TEACHES): 1.0,
        ("seedtest.loops", TopicRole.REQUIRES): 1.0,
    }


def test_existing_course_is_left_as_it_is(db_session, trial_accounts, seed_dir):
    seed(db_session, seed_dir)
    course = db_session.scalars(select(Course).where(Course.slug == "seedtest-python")).one()
    course.title = "Renamed by an instructor"
    db_session.delete(_chapters(db_session, course.id)[-1])
    db_session.flush()

    seed(db_session, seed_dir)

    db_session.expire_all()
    assert course.title == "Renamed by an instructor"
    assert [chapter.title for chapter in _chapters(db_session, course.id)] == ["Loops"]


@pytest.mark.parametrize(
    ("row", "message"),
    [
        ("seedtest-bad,Bad,beginner,,nope,,1.0", "dòng 4: topic nope"),
        ("seedtest-bad,Bad,expert,,seedtest.loops,,1.0", "dòng 4: level expert"),
        ("seedtest-bad,Bad,beginner,,,seedtest.loops,1.0", "dòng 4: khoá seedtest-bad chưa dạy"),
        (
            "seedtest-next,Again,beginner,,seedtest.loops,,1.0",
            "dòng 4: khoá seedtest-next xuất hiện",
        ),
        ("seedtest-bad,Bad,beginner,,seedtest.loops,seedtest.loops,1.0", "dòng 4: một topic"),
        ("seedtest-bad,Bad,beginner,,seedtest.loops,,", "dòng 4: trọng số"),
        ("seedtest-bad,Bad,beginner,,seedtest.loops,,heavy", "dòng 4: trọng số heavy"),
        ("seedtest-bad,Bad,beginner,,seedtest.loops,,0", "dòng 4: trọng số 0"),
        ("seedtest-bad,Bad,beginner,,seedtest.loops,,1.5", "dòng 4: trọng số 1.5"),
    ],
)
def test_invalid_course_row_stops_before_writing(
    db_session, trial_accounts, seed_dir, row, message
):
    (seed_dir / "courses.csv").write_text(COURSES_CSV + row + "\n")
    before = _row_counts(db_session)

    with pytest.raises(SeedError, match=message):
        seed(db_session, seed_dir)

    assert _row_counts(db_session) == before


def test_repository_csv_files_load_completely(db_session, trial_accounts):
    """CSV thật trong backend/seed nạp được, và nạp đủ từng dòng."""
    seed(db_session)
    seed(db_session)

    names = dict(db_session.execute(select(Topic.slug, Topic.name)).all())
    for row in _read_csv(SEED_DIR / "topics.csv"):
        assert names[row["slug"]] == row["name"]
    for row in _read_csv(SEED_DIR / "goals.csv"):
        title = db_session.scalars(select(Goal.title).where(Goal.slug == row["goal_slug"])).one()
        assert title == row["goal_name"]
        targets = _goal_topics(db_session, row["goal_slug"])
        assert targets[row["topic_slug"]] == float(row["target_mastery"])
    course_ids = []
    for row in _read_csv(SEED_DIR / "courses.csv"):
        course = db_session.scalars(select(Course).where(Course.slug == row["slug"])).one()
        course_ids.append(course.id)
        assert course.title == row["title"]
        teaches = row["teaches"].split(";")
        assert [chapter.title for chapter in _chapters(db_session, course.id)] == [
            names[slug] for slug in teaches
        ]
        # Trọng số trong database phải khớp cột weight, vì mô phỏng M1 (#67) đọc thẳng từ CSV.
        requires = row["requires"].split(";") if row["requires"] else []
        assert _weights(db_session, course.id) == {
            **{(slug, TopicRole.TEACHES): float(row["weight"]) for slug in teaches},
            **{(slug, TopicRole.REQUIRES): 1.0 for slug in requires},
        }
    # Baseline track_order sắp khoá theo id (chốt ở #61 ngày 28/11), nên id phải tăng theo thứ tự
    # dòng của courses.csv.
    assert course_ids == sorted(course_ids)
