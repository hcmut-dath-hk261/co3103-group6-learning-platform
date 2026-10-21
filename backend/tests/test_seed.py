"""Seed đợt đầu (#15), chạy trên PostgreSQL thật.

Database máy mình có thể đã chạy seed thật, nên phần lớn test dùng CSV và email riêng của test để
lần chạy đầu tiên đúng là lần đầu.
"""

from pathlib import Path

import pytest
from sqlalchemy import func, select

from app import seed as seed_module
from app.config import settings
from app.models.recommender import Goal, GoalTopic, Topic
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
    return tmp_path


def _row_counts(session) -> dict[str, int]:
    tables = {"topics": Topic, "goals": Goal, "goal_topics": GoalTopic, "users": User}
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
