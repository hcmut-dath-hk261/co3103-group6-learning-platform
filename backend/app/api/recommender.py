"""Route của vùng gợi ý lộ trình. Hiện chỉ có danh sách mục tiêu cho màn hình đăng ký."""

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models.recommender import Goal
from app.schemas.recommender import GoalOut

router = APIRouter(tags=["recommender"])


# Public vì form đăng ký cần nó trước khi có token. Không phân trang: bộ mục tiêu do nhóm seed
# sẵn, chỉ vài mục, không tăng theo lượt dùng.
@router.get("/goals", response_model=list[GoalOut])
def list_goals(session: Annotated[Session, Depends(get_session)]) -> Sequence[Goal]:
    return session.scalars(select(Goal).order_by(Goal.id)).all()
