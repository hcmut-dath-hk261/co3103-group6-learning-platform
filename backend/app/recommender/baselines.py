from collections import Counter
from collections.abc import Iterable, Sequence

from app.recommender.types import (
    ALGORITHM_MOST_ENROLLED,
    ALGORITHM_TRACK_ORDER,
    DEFAULT_TOP_N,
    RecommendationRow,
)


def recommend_most_enrolled(
    user_id: int,
    enrollments: Iterable[tuple[int, int]],
    learner_course_ids: Iterable[int],
    catalog_course_ids: Iterable[int],
    n: int = DEFAULT_TOP_N,
) -> list[RecommendationRow]:
    """Baseline 1: the most enrolled courses the learner has not taken."""
    counts: Counter[int] = Counter(course_id for _, course_id in enrollments)
    taken = set(learner_course_ids)
    candidates = sorted(set(catalog_course_ids) - taken)
    ranked = sorted(candidates, key=lambda c: (-counts[c], c))[:n]
    return [
        RecommendationRow(
            user_id=user_id,
            course_id=course_id,
            algorithm=ALGORITHM_MOST_ENROLLED,
            rank=rank,
            reason=f"Popular choice: {counts[course_id]} learners are enrolled.",
            score=float(counts[course_id]),
        )
        for rank, course_id in enumerate(ranked, start=1)
    ]


def recommend_track_order(
    user_id: int,
    track_order: Sequence[int],
    learner_course_ids: Iterable[int],
    n: int = DEFAULT_TOP_N,
) -> list[RecommendationRow]:
    """Baseline 2: the next courses in a fixed track order."""
    taken = set(learner_course_ids)
    seen: set[int] = set()
    remaining: list[int] = []
    for course_id in track_order:
        if course_id in taken or course_id in seen:
            continue
        seen.add(course_id)
        remaining.append(course_id)
    return [
        RecommendationRow(
            user_id=user_id,
            course_id=course_id,
            algorithm=ALGORITHM_TRACK_ORDER,
            rank=rank,
            reason=f"Next course in the standard track order (step {position}).",
            score=None,
        )
        for rank, course_id in enumerate(remaining[:n], start=1)
        for position in [list(track_order).index(course_id) + 1]
    ]
