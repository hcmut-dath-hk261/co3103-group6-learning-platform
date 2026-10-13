from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, model_validator

from app.models.assessment import AssessmentKind, QuestionKind, AttemptStatus

# --- SCHEMAS FOR QUESTIONS - ANSWERS ---
class OptionCreate(BaseModel):
    position: int
    text: str
    is_correct: bool

class OptionOut(BaseModel):
    id: int
    position: int
    text: str
    model_config = ConfigDict(from_attributes=True)

class QuestionCreate(BaseModel):
    position: int
    kind: QuestionKind
    prompt: str
    points: Decimal
    options: List[OptionCreate]
    topic_ids: List[int]

    # Semantic Constraint: SINGLE_CHOICE only accepts 1 correct answer.
    @model_validator(mode='after')
    def validate_single_choice(self):
        if self.kind == QuestionKind.SINGLE_CHOICE:
            correct_count = sum(1 for opt in self.options if opt.is_correct)
            if correct_count != 1:
                raise ValueError("Single-choice question must accept only one correct answer!")
        return self

class QuestionOut(BaseModel):
    id: int
    assessment_id: int
    position: int
    kind: QuestionKind
    prompt: str
    points: Decimal
    explanation: str
    options: List[OptionOut]
    topic_ids: List[int]
    model_config = ConfigDict(from_attributes=True)

# --- SCHEMAS FOR ASSESSMENT ---
class AssessmentCreate(BaseModel):
    course_id: int
    chapter_id: Optional[int] = None
    kind: AssessmentKind
    title: str
    instructions: str
    due_at: Optional[datetime] = None
    max_attempts: Optional[int] = None
    is_published: bool

class AssessmentOut(BaseModel):
    id: int
    course_id: int
    chapter_id: Optional[int]
    kind: AssessmentKind
    title: str
    instructions: str
    due_at: Optional[datetime]
    max_attempts: Optional[int]
    is_published: bool
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- SCHEMAS FOR ATTEMPTS ---
class AttemptUpdate(BaseModel):
    file_key: Optional[str] = None
    answer_ids: Optional[List[int]] = None

class AttemptGradeIn(BaseModel):
    score: Decimal
    feedback: Optional[str] = None

class AttemptOut(BaseModel):
    id: int
    assessment_id: int
    user_id: int
    status: AttemptStatus
    started_at: datetime
    submitted_at: Optional[datetime]
    score: Optional[Decimal]
    max_score: Optional[Decimal]
    file_key: Optional[str]
    feedback: Optional[str]
    graded_by_id: Optional[int]
    graded_at: Optional[datetime]
    model_config = ConfigDict(from_attributes=True)