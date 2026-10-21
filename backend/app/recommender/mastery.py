"""
Formula
-------
For one graded attempt, group the answers by topic. For a topic ``t`` with
``n`` answered questions of which ``c`` are correct:

    score_t = c / n

Let ``m_old`` be the stored mastery of ``t`` (in [0, 1]) and ``e_old`` the
number of questions already answered on ``t``.

* No stored mastery (first evidence for ``t``):  ``m_new = score_t``
* Otherwise:

      alpha = n / (n + K)
      m_new = (1 - alpha) * m_old + alpha * score_t

* ``e_new = e_old + n``; ``m_new`` is clamped to [0, 1].

``alpha`` is the weight of the new evidence. It grows with the number of
questions in the attempt, so a 1-question quiz moves mastery little and a
10-question quiz moves it a lot. ``K`` (``SMOOTHING_K``) is the number of
"virtual questions" of prior belief; with K = 4, a 4-question attempt
counts as much as the history. Topics absent from the attempt are untouched.

``SMOOTHING_K`` is a tunable parameter: the recommender target values are
fixed with the lead in week 45, so keep it in one place.
"""


from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

SMOOTHING_K = 4.0


@dataclass(frozen=True)
class Answer:
    """One graded answer, tagged with the topic of its question."""

    topic_slug: str
    correct: bool


@dataclass(frozen=True)
class TopicMastery:
    """Stored state for one (learner, topic) pair."""

    topic_slug: str
    mastery: float
    evidence: int


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def update_topic_mastery(
    current: Mapping[str, TopicMastery],
    answers: Iterable[Answer],
    k: float = SMOOTHING_K,
) -> dict[str, TopicMastery]:
    """Return the new mastery map after one graded attempt.

    ``current`` is not modified. The result contains every topic from
    ``current`` plus any topic seen for the first time in ``answers``.
    """
    if k < 0:
        raise ValueError("k must be non-negative")

    totals: dict[str, int] = defaultdict(int)
    corrects: dict[str, int] = defaultdict(int)
    for answer in answers:
        totals[answer.topic_slug] += 1
        if answer.correct:
            corrects[answer.topic_slug] += 1

    updated = dict(current)
    for slug, n in totals.items():
        score = corrects[slug] / n
        previous = current.get(slug)
        if previous is None:
            updated[slug] = TopicMastery(slug, _clamp(score), n)
            continue
        alpha = n / (n + k)
        new_mastery = (1 - alpha) * previous.mastery + alpha * score
        updated[slug] = TopicMastery(slug, _clamp(new_mastery), previous.evidence + n)
    return updated
