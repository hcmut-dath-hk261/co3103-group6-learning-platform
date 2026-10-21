from pydantic import BaseModel, ConfigDict


class GoalOut(BaseModel):
    """Một mục tiêu học viên chọn được ở màn hình đăng ký."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str
    description: str
