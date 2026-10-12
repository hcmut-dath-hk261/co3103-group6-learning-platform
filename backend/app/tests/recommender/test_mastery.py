import pytest

from app.recommender import Answer, TopicMastery, update_topic_mastery


def answers(topic: str, results: list[bool]) -> list[Answer]:
    return [Answer(topic, ok) for ok in results]


def test_first_evidence_is_the_score():
    result = update_topic_mastery(
        {}, answers("python.loops", [True, True, False, True])
    )
    assert result["python.loops"] == TopicMastery("python.loops", 0.75, 4)


def test_update_blends_old_mastery_with_new_score():
    current = {"python.loops": TopicMastery("python.loops", 0.5, 4)}
    # n=4, k=4 -> alpha=0.5; score=1.0 -> 0.5*0.5 + 0.5*1.0 = 0.75
    result = update_topic_mastery(current, answers("python.loops", [True] * 4), k=4)
    assert result["python.loops"].mastery == pytest.approx(0.75)
    assert result["python.loops"].evidence == 8


def test_more_questions_move_mastery_more():
    current = {"sql.joins": TopicMastery("sql.joins", 0.2, 5)}
    one = update_topic_mastery(current, answers("sql.joins", [True]))
    ten = update_topic_mastery(current, answers("sql.joins", [True] * 10))
    assert one["sql.joins"].mastery < ten["sql.joins"].mastery


def test_wrong_answers_lower_mastery():
    current = {"sql.joins": TopicMastery("sql.joins", 0.8, 6)}
    result = update_topic_mastery(current, answers("sql.joins", [False] * 4))
    assert result["sql.joins"].mastery < 0.8


def test_topics_not_in_attempt_are_untouched():
    other = TopicMastery("web.http", 0.9, 3)
    result = update_topic_mastery({"web.http": other}, answers("sql.select", [True]))
    assert result["web.http"] is other
    assert "sql.select" in result


def test_multiple_topics_in_one_attempt():
    batch = answers("python.types", [True, False]) + answers("python.loops", [True])
    result = update_topic_mastery({}, batch)
    assert result["python.types"].mastery == 0.5
    assert result["python.loops"].mastery == 1.0


def test_input_mapping_is_not_modified():
    current = {"python.loops": TopicMastery("python.loops", 0.5, 4)}
    update_topic_mastery(current, answers("python.loops", [True]))
    assert current["python.loops"] == TopicMastery("python.loops", 0.5, 4)


def test_empty_attempt_changes_nothing():
    current = {"python.loops": TopicMastery("python.loops", 0.5, 4)}
    assert update_topic_mastery(current, []) == current


def test_mastery_stays_within_bounds():
    current = {"t": TopicMastery("t", 1.0, 10)}
    result = update_topic_mastery(current, answers("t", [True] * 5))
    assert 0.0 <= result["t"].mastery <= 1.0


def test_negative_k_is_rejected():
    with pytest.raises(ValueError):
        update_topic_mastery({}, answers("t", [True]), k=-1)
