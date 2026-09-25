import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db import engine
from tests.conftest import needs_db

pytestmark = needs_db

INSERT_USER = (
    "INSERT INTO users (email, password_hash, full_name, role, status) "
    "VALUES (:email, 'x', 'Test', :role, 'active')"
)


def test_role_outside_enum_is_rejected():
    with engine.connect() as conn, pytest.raises(IntegrityError, match="ck_users_role"):
        conn.execute(text(INSERT_USER), {"email": "a@example.com", "role": "superuser"})
    # engine.connect() không commit, nên không để lại dữ liệu.


def test_learner_cannot_enrol_twice_in_same_course():
    with engine.connect() as conn:
        user_id = conn.execute(
            text(INSERT_USER + " RETURNING id"), {"email": "b@example.com", "role": "learner"}
        ).scalar_one()
        course_id = conn.execute(
            text(
                "INSERT INTO courses (instructor_id, slug, title, summary, level, status) "
                "VALUES (:u, 'py-101', 'Python 101', '', 'beginner', 'draft') RETURNING id"
            ),
            {"u": user_id},
        ).scalar_one()
        enrol = text(
            "INSERT INTO enrolments (user_id, course_id, status, enrolled_at) "
            "VALUES (:u, :c, 'active', now())"
        )
        conn.execute(enrol, {"u": user_id, "c": course_id})
        with pytest.raises(IntegrityError, match="uq_enrolments_user_id"):
            conn.execute(enrol, {"u": user_id, "c": course_id})
