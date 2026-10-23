"""Route của vùng gợi ý lộ trình: danh sách mục tiêu và gợi ý khoá học cho dashboard."""

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_role
from app.db import get_session
from app.models.recommender import Goal
from app.models.users import Role, User
from app.recommender.service import recommend_for_dashboard
from app.schemas.recommender import (
    GoalOut,
    RecommendationBatchOut,
    RecommendationOut,
    TopicRef,
)

router = APIRouter(tags=["recommender"])


# Public vì form đăng ký cần nó trước khi có token. Không phân trang: bộ mục tiêu do nhóm seed
# sẵn, chỉ vài mục, không tăng theo lượt dùng.
@router.get("/goals", response_model=list[GoalOut])
def list_goals(session: Annotated[Session, Depends(get_session)]) -> Sequence[Goal]:
    return session.scalars(select(Goal).order_by(Goal.id)).all()


# POST vì mỗi lần gọi ghi các dòng vào recommendations. Học viên là người duy nhất có dashboard.
@router.post(
    "/me/recommendations",
    response_model=RecommendationBatchOut,
    status_code=status.HTTP_201_CREATED,
)
def create_my_recommendations(
    user: Annotated[User, Depends(require_role(Role.LEARNER))],
    session: Annotated[Session, Depends(get_session)],
) -> RecommendationBatchOut:
    batch_id, items = recommend_for_dashboard(session, user)
    return RecommendationBatchOut(
        batch_id=batch_id,
        items=[
            RecommendationOut(
                rank=item.rank,
                course_id=item.course.id,
                title=item.course.title,
                score=item.score,
                reason=item.reason,
                reason_topic=TopicRef.model_validate(item.reason_topic),
            )
            for item in items
        ],
    )
