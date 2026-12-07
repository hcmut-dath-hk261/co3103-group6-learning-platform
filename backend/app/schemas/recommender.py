from uuid import UUID

from pydantic import BaseModel, ConfigDict


class GoalOut(BaseModel):
    """Một mục tiêu học viên chọn được ở màn hình đăng ký."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str
    description: str


class TopicRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str


class RecommendationOut(BaseModel):
    """Một khoá học được gợi ý kèm lý do nêu một chủ đề."""

    rank: int
    course_id: int
    title: str
    score: float
    reason: str
    reason_topic: TopicRef


class RecommendationBatchOut(BaseModel):
    """Kết quả một lần gợi ý. items có từ 0 đến 3 phần tử, ghi cùng một batch_id."""

    batch_id: UUID
    items: list[RecommendationOut]


class TopicMasteryOut(BaseModel):
    """Mức nắm vững hiện tại của người gọi ở một chủ đề."""

    topic: TopicRef
    mastery: float
    answered_count: int
    correct_count: int
