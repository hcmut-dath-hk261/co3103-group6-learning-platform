from dataclasses import dataclass

# Hai giá trị này trùng với Algorithm.MOST_ENROLLED / TRACK_ORDER để ghi thẳng vào recommendations.
ALGORITHM_MOST_ENROLLED = "most_enrolled"
ALGORITHM_TRACK_ORDER = "track_order"

DEFAULT_TOP_N = 3


@dataclass(frozen=True)
class RecommendationRow:
    user_id: int
    course_id: int
    algorithm: str
    rank: int
    reason: str
    score: float | None = None
    acted_on: bool = False
