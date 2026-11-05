from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.interaction import NotificationKind
from app.pagination import PageParams


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    kind: NotificationKind
    title: str
    body: str
    link: str | None
    read_at: datetime | None
    created_at: datetime


class NotificationListParams(PageParams):
    # unread=true để đếm số chưa đọc cho huy hiệu: đọc total với page_size=1.
    unread: bool | None = None
