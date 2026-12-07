"""Luồng nghiệm thu của học viên, bước 1 đến 5 ở #36, chạy qua API trên dữ liệu seed thật (#42).

Mỗi bước gọi đúng route mà frontend gọi. Sau mỗi lần ghi, test rollback session dùng chung để
giả lập học viên thoát ra rồi vào lại: route nào chỉ flush mà quên commit thì dữ liệu biến mất
ở bước kiểm tra kế tiếp.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import settings
from app.main import app
from app.models.recommender import (
    Algorithm,
    Recommendation,
    RecommendationContext,
    Topic,
    TopicMastery,
)
from app.seed import OPTION_LABELS, QUESTION_TEMPLATES, seed
from tests.conftest import needs_db

pytestmark = needs_db

GOAL_SLUG = "python-basics"
COURSE_SLUG = "python-foundations"
FIRST_TOPIC_SLUG = "python.variables"
PASSWORD = "learner flow password"


@pytest.fixture
def client(db_session, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    for field in ("seed_learner_password", "seed_instructor_password", "seed_admin_password"):
        monkeypatch.setattr(settings, field, "seed password for the flow test")
    seed(db_session)
    db_session.commit()
    return TestClient(app)


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _correct_option_ids(question: dict) -> list[int]:
    """Đáp án đúng của câu hỏi seed, suy từ template theo vị trí câu và vị trí lựa chọn."""
    correct_labels = QUESTION_TEMPLATES[question["position"] - 1][2]
    positions = {OPTION_LABELS.index(label) + 1 for label in correct_labels}
    return [o["id"] for o in question["options"] if o["position"] in positions]


def test_learner_flow_steps_1_to_5(client, db_session):
    # Bước 1: đăng ký có chọn mục tiêu học, rồi đăng nhập.
    goals = client.get("/api/goals").json()
    goal = next(g for g in goals if g["slug"] == GOAL_SLUG)
    email = f"flow-{uuid.uuid4().hex[:8]}@flow.test"
    registered = client.post(
        "/api/auth/register",
        json={
            "full_name": "Flow Learner",
            "email": email,
            "password": PASSWORD,
            "goal_id": goal["id"],
        },
    )
    assert registered.status_code == 201, registered.text
    db_session.rollback()

    login = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    user_id = login.json()["user"]["id"]
    assert login.json()["user"]["goal_id"] == goal["id"]
    auth = _bearer(token)

    # Bước 2: xem danh mục, mở chi tiết khoá học, ghi danh.
    catalog = client.get("/api/courses", params={"page_size": 100}, headers=auth)
    assert catalog.status_code == 200, catalog.text
    course_id = next(c["id"] for c in catalog.json()["items"] if c["slug"] == COURSE_SLUG)

    detail = client.get(f"/api/courses/{course_id}", headers=auth)
    assert detail.status_code == 200, detail.text
    chapters = detail.json()["chapters"]
    first_lesson_id = chapters[0]["lessons"][0]["id"]

    enrolled = client.post(f"/api/courses/{course_id}/enrol", headers=auth)
    assert enrolled.status_code == 200, enrolled.text
    assert enrolled.json()["status"] == "active"
    db_session.rollback()

    again = client.get(f"/api/courses/{course_id}/enrolment", headers=auth)
    assert again.status_code == 200, again.text
    assert again.json()["last_lesson_id"] == first_lesson_id

    # Bước 3: học một bài và đánh dấu hoàn thành, mở bài kế tiếp, thoát ra vào lại thì học tiếp
    # đúng bài đó.
    lesson = client.get(f"/api/lessons/{first_lesson_id}", headers=auth)
    assert lesson.status_code == 200, lesson.text
    assert lesson.json()["materials"], "bài seed phải có học liệu"
    next_lesson_id = lesson.json()["next_lesson_id"]
    assert next_lesson_id is not None

    completed = client.post(f"/api/lessons/{first_lesson_id}/complete", headers=auth)
    assert completed.status_code == 200, completed.text
    assert client.get(f"/api/lessons/{next_lesson_id}", headers=auth).status_code == 200
    moved = client.patch(
        f"/api/courses/{course_id}/enrolment",
        json={"last_lesson_id": next_lesson_id},
        headers=auth,
    )
    assert moved.status_code == 200, moved.text
    db_session.rollback()

    resumed = client.get(f"/api/courses/{course_id}/enrolment", headers=auth).json()
    assert resumed["last_lesson_id"] == next_lesson_id
    assert resumed["completed_lesson_ids"] == [first_lesson_id]
    assert resumed["status"] == "active"

    # Bước 4: làm quiz có câu hỏi gắn topic, được chấm tự động, xem kết quả từng câu, và mức nắm
    # vững theo topic được cập nhật.
    assessments = client.get(f"/api/courses/{course_id}/assessments", headers=auth)
    assert assessments.status_code == 200, assessments.text
    quiz_id = next(
        a["id"]
        for a in assessments.json()
        if a["kind"] == "quiz" and a["chapter_id"] == chapters[0]["id"]
    )
    questions = client.get(f"/api/assessments/{quiz_id}", headers=auth).json()["questions"]

    started = client.post(f"/api/assessments/{quiz_id}/attempts", headers=auth)
    assert started.status_code == 201, started.text
    attempt_id = started.json()["id"]
    answer_ids = [option_id for q in questions for option_id in _correct_option_ids(q)]
    saved = client.patch(
        f"/api/attempts/{attempt_id}", json={"answer_ids": answer_ids}, headers=auth
    )
    assert saved.status_code == 200, saved.text
    submitted = client.post(f"/api/attempts/{attempt_id}/submit", headers=auth)
    assert submitted.status_code == 200, submitted.text
    db_session.rollback()

    result = client.get(f"/api/attempts/{attempt_id}", headers=auth).json()
    assert result["status"] == "graded"
    assert result["score"] == result["max_score"] == len(questions)
    assert len(result["answers"]) == len(questions)
    assert all(answer["is_correct"] for answer in result["answers"])

    mastery = db_session.scalar(
        select(TopicMastery.mastery)
        .join(Topic, Topic.id == TopicMastery.topic_id)
        .where(TopicMastery.user_id == user_id, Topic.slug == FIRST_TOPIC_SLUG)
    )
    assert mastery is not None and mastery > 0

    # Bước 5: dashboard hiện ba khoá được gợi ý, mỗi khoá kèm một câu lý do nêu topic, và lần
    # gợi ý được ghi vào bảng recommendations.
    recommended = client.post("/api/me/recommendations", headers=auth)
    assert recommended.status_code == 201, recommended.text
    batch = recommended.json()
    db_session.rollback()

    items = batch["items"]
    assert len(items) == 3, [item["title"] for item in items]
    assert course_id not in {item["course_id"] for item in items}
    for item in items:
        assert item["reason_topic"]["name"] in item["reason"]

    rows = db_session.scalars(
        select(Recommendation).where(
            Recommendation.batch_id == uuid.UUID(batch["batch_id"]),
            Recommendation.algorithm == Algorithm.PERSONALIZED,
        )
    ).all()
    assert sorted(row.rank for row in rows) == [1, 2, 3]
    assert {row.algorithm for row in rows} == {Algorithm.PERSONALIZED}
    assert {row.context for row in rows} == {RecommendationContext.DASHBOARD}
    assert {row.user_id for row in rows} == {user_id}
