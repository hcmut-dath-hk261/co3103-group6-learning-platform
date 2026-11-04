from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.interaction import ReportStatus, ReportTarget
from app.pagination import PageParams


class ContentReportCreate(BaseModel):
    target_type: ReportTarget
    target_id: int
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class ContentReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reporter_id: int
    target_type: ReportTarget
    target_id: int
    reason: str
    status: ReportStatus
    resolved_by_id: int | None
    resolved_at: datetime | None
    created_at: datetime


class ContentReportAdminOut(ContentReportOut):
    """Thêm đủ thông tin để màn hình xử lý không phải gọi thêm route nào."""

    reporter_name: str
    # Tiêu đề thread, khoá hay bài học, hoặc 200 ký tự đầu của post. Rỗng nếu nội dung đã bị xoá.
    target_excerpt: str
    # Thread, post đã ẩn, hoặc khoá không còn xuất bản. Bài học không có cách ẩn nên luôn false.
    target_hidden: bool


class ContentReportListParams(PageParams):
    status: ReportStatus | None = None
    target_type: ReportTarget | None = None


class ContentReportResolve(BaseModel):
    status: Literal[ReportStatus.ACTIONED, ReportStatus.DISMISSED]


class AuditLogOut(BaseModel):
    id: int
    actor_id: int | None
    # Null khi tài khoản người làm đã bị xoá.
    actor_name: str | None
    action: str
    target_type: str
    target_id: int | None
    details: dict[str, Any]
    created_at: datetime


class AuditLogListParams(PageParams):
    actor_id: int | None = None
    action: str | None = None
    target_type: str | None = None
    since: datetime | None = None
    until: datetime | None = None
