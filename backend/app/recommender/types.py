from dataclasses import dataclass

ALGORITHM_MOST_ENROLLED = "baseline_most_enrolled"
ALGORITHM_TRACK_ORDER = "baseline_track_order"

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
