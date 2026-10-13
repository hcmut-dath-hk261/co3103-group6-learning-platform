from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.db import get_session
from app.models.assessment import (
    Question, QuestionOption, Attempt, AttemptAnswer, AnswerSelection, AttemptStatus
)
from app.schemas.assessment import QuestionCreate, QuestionOut, AttemptOut
from app.tests.recommender.test_mastery import Answer, update_topic_mastery

router = APIRouter(tags=["Assessment"])

def _grade_single_answer(session: Session, answer: AttemptAnswer, question: Question) -> tuple[bool, Decimal]:
    selected_option_ids = set(session.execute(
        select(AnswerSelection.option_id).where(AnswerSelection.answer_id == answer.id)
    ).scalars().all())
    
    correct_option_ids = set(session.execute(
        select(QuestionOption.id)
        .where(QuestionOption.question_id == question.id)
        .where(QuestionOption.is_correct == True)
    ).scalars().all())

    is_correct = (selected_option_ids == correct_option_ids)
    points_awarded = question.points if is_correct else Decimal("0.0")
    
    answer.is_correct = is_correct
    answer.points_awarded = points_awarded
    
    return is_correct, points_awarded


def _sync_topic_mastery(session: Session, user_id: int, answers_for_mastery: list[Answer]):
    if not answers_for_mastery:
        return
    current_mastery_map = {} 
    
    updated_mastery_map = update_topic_mastery(
        current=current_mastery_map, 
        answers=answers_for_mastery
    )
    
    for slug, new_mastery in updated_mastery_map.items():
        pass


# ==========================================
# API ENDPOINTS (ROUTERS)
# ==========================================

@router.post("/assessments/{assessment_id}/questions", response_model=QuestionOut, status_code=201)
def create_question(
    assessment_id: int,
    data: QuestionCreate,
    session: Session = Depends(get_session)
):
    new_question = Question(
        assessment_id=assessment_id,
        position=data.position,
        kind=data.kind,
        prompt=data.prompt,
        points=data.points,
        explanation=""
    )
    session.add(new_question)
    session.flush()

    for opt in data.options:
        session.add(QuestionOption(
            question_id=new_question.id,
            position=opt.position,
            text=opt.text,
            is_correct=opt.is_correct
        ))

    session.commit()
    session.refresh(new_question)
    new_question.topic_ids = data.topic_ids     
    return new_question


@router.post("/attempts/{attempt_id}/submit", response_model=AttemptOut)
def submit_attempt(
    attempt_id: int,
    session: Session = Depends(get_session)
):
    # 1. Validation
    attempt = session.get(Attempt, attempt_id)
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found")
    if attempt.status != AttemptStatus.IN_PROGRESS:
        raise HTTPException(status_code=409, detail="Attempt submitted")

    total_score = Decimal("0.0")
    answers_for_mastery = []

    # 2. Retrieving answers
    answers = session.execute(
        select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt_id)
    ).scalars().all()

    # 3. marking
    for ans in answers:
        question = session.get(Question, ans.question_id)
        is_correct, points = _grade_single_answer(session, ans, question)
        total_score += points
        
        topic_slug = "python.variables"
        answers_for_mastery.append(Answer(topic_slug=topic_slug, correct=is_correct))

    _sync_topic_mastery(session, attempt.user_id, answers_for_mastery)

    attempt.status = AttemptStatus.GRADED
    attempt.score = total_score
    attempt.submitted_at = datetime.now(timezone.utc)
    
    session.commit()
    session.refresh(attempt)
    return attempt