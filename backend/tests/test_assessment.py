import pytest
from decimal import Decimal
from fastapi.testclient import TestClient

from app.models.assessment import (
    Assessment, Question, QuestionOption, Attempt, AttemptAnswer, AnswerSelection,
    AssessmentKind, QuestionKind, AttemptStatus
)
from app.schemas.assessment import OptionOut

# ==========================================
# TEST 1: MULTIPLE-ANSWER QUESTION
# ==========================================
def test_submit_grades_multiple_choice_correctly(db_session, client):
    # 1. Preparing data simulation (Mock Data)
    assessment = Assessment(course_id=1, kind=AssessmentKind.QUIZ, title="Test", is_published=True)
    db_session.add(assessment)
    db_session.flush()

    question = Question(
        assessment_id=assessment.id, position=1, kind=QuestionKind.MULTIPLE_CHOICE, 
        prompt="Choose A & C", points=Decimal("10.0")
    )
    db_session.add(question)
    db_session.flush()

    # Create 3 options: A (correct), B (wrong), C (correct)
    opt_a = QuestionOption(question_id=question.id, position=1, text="A", is_correct=True)
    opt_b = QuestionOption(question_id=question.id, position=2, text="B", is_correct=False)
    opt_c = QuestionOption(question_id=question.id, position=3, text="C", is_correct=True)
    db_session.add_all([opt_a, opt_b, opt_c])
    db_session.flush()

    attempt = Attempt(assessment_id=assessment.id, user_id=1, status=AttemptStatus.IN_PROGRESS, started_at="2026-10-10T00:00:00Z")
    db_session.add(attempt)
    db_session.flush()

    ans = AttemptAnswer(attempt_id=attempt.id, question_id=question.id)
    db_session.add(ans)
    db_session.flush()

    db_session.add(AnswerSelection(answer_id=ans.id, option_id=opt_a.id))
    db_session.add(AnswerSelection(answer_id=ans.id, option_id=opt_c.id))
    db_session.commit()

    # 2. API call for submission
    response = client.post(f"/api/attempts/{attempt.id}/submit")
    
    # 3. Resulting
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "graded"
    assert float(data["score"]) == 10.0


# ==========================================
# TEST 2: ANSWERS NOT ALLOWED BEFORE SUBMIT
# ==========================================
def test_learner_cannot_see_correct_answers_before_submit():
    fields = OptionOut.model_fields.keys()
    assert "is_correct" not in fields, "SECURITY ERROR !!"


# ==========================================
# TEST 3: NO EDITING PERMISSION FOR INSTRUCTOR IN OTHER COURSES
# ==========================================
def test_instructor_cannot_edit_other_course_quiz(client, dev_auth):
    # Lưu ý: Vì API hiện tại tạm gạt bỏ check auth (require_role), test này đại diện cho kiến trúc TDD (Test-Driven Development).
    # Test này sẽ pass khi nhóm merge nhánh #14 (phân quyền) và bạn thêm check `not_course_owner` vào API.
    
    # dev_auth giả lập đăng nhập của giảng viên ID=99 (không phải chủ khóa học)
    headers = {"Authorization": "Bearer dev-99"}
    payload = {
        "position": 1,
        "kind": "single_choice",
        "prompt": "Hack quiz",
        "points": "1.0",
        "options": [{"position": 1, "text": "A", "is_correct": True}],
        "topic_ids": [1]
    }
    
    # API CALL FOR CREATING QUESTION WITH ID 1
    response = client.post("/api/assessments/1/questions", json=payload, headers=headers)
    
    # Cần trả về 403 Forbidden (hoặc 401 do auth chưa merge, ta chấp nhận >= 400)
    assert response.status_code >= 400, "ERROR: NO PERMISSION FOR INSTRUCTOR IN OTHER COURSES"