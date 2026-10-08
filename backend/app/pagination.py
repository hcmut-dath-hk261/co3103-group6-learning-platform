"""Phân trang chung cho mọi danh sách có thể dài ra theo số người dùng."""

from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session


class PageParams(BaseModel):
    """Tham số trang. Endpoint có bộ lọc thì kế thừa class này và khai bộ lọc trong đó.

    FastAPI chỉ tách model thành từng tham số query khi đó là tham số query duy nhất của route.
    """

    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


def paginate(session: Session, stmt: Select, params: PageParams) -> dict[str, Any]:
    """Chạy stmt cho một trang. stmt phải có order_by, nếu không thứ tự giữa các trang sẽ lệch."""
    total = session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    items = session.scalars(
        stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)
    ).all()
    return {"items": items, "total": total, "page": params.page, "page_size": params.page_size}
