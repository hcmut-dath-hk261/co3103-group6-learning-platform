"""
Formula
-------
For one graded attempt, group the answers by topic. For a topic ``t`` with
``n`` answered questions of which ``c`` are correct:

    score_t = c / n

Let ``m_old`` be the stored mastery of ``t`` (in [0, 1]), ``e_old`` the
number of questions already answered on ``t`` and ``c_old`` the number of
those answered correctly.

* No stored mastery (first evidence for ``t``):  ``m_new = score_t``
* Otherwise:

      alpha = n / (n + K)
      m_new = (1 - alpha) * m_old + alpha * score_t

* ``e_new = e_old + n`` and ``c_new = c_old + c``; ``m_new`` is clamped to
  [0, 1].

``alpha`` is the weight of the new evidence. It grows with the number of
questions in the attempt, so a 1-question quiz moves mastery little and a
10-question quiz moves it a lot. ``K`` (``SMOOTHING_K``) is the number of
"virtual questions" of prior belief; with K = 4, a 4-question attempt
counts as much as the history. Topics absent from the attempt are untouched.

``SMOOTHING_K`` is a tunable parameter: the recommender target values are
fixed with the lead in week 45, so keep it in one place.

``evidence`` and ``correct_count`` map to the ``answered_count`` and
``correct_count`` columns of the ``topic_mastery`` table. Keeping both lets
the formula be changed later and mastery recomputed from scratch.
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
class MasteryState:
    """Stored state for one (learner, topic) pair.

    Named ``MasteryState`` to avoid clashing with the ORM model
    ``app.models.recommender.TopicMastery`` (table ``topic_mastery``).
    """

    topic_slug: str
    mastery: float
    evidence: int  # questions answered so far
    correct_count: int  # of those, how many were correct


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def update_topic_mastery(
    current: Mapping[str, MasteryState],
    answers: Iterable[Answer],
    k: float = SMOOTHING_K,
) -> dict[str, MasteryState]:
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
        c = corrects[slug]
        score = c / n
        previous = current.get(slug)
        if previous is None:
            updated[slug] = MasteryState(slug, _clamp(score), n, c)
            continue
        alpha = n / (n + k)
        new_mastery = (1 - alpha) * previous.mastery + alpha * score
        updated[slug] = MasteryState(
            slug,
            _clamp(new_mastery),
            previous.evidence + n,
            previous.correct_count + c,
        )
    return updated
