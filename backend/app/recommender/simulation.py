"""Bộ mô phỏng cho chỉ số M1 (Hit@3) của #63, theo đặc tả ở comment giá trị mục tiêu của #67.

Chạy trong thư mục backend:  uv run python -m app.recommender.simulation

Đọc thẳng danh mục từ CSV của seed, không cần database. Id của topic và khoá đánh theo thứ tự
dòng trong file, giống id mà seed tạo ra trên database trống, để thứ tự bằng điểm (id nhỏ trước)
trùng với hệ thống thật.

Hai nhóm học viên:

S1, người mới: mỗi mục tiêu một người, chưa có mức nắm vững nào. Chỉ để kiểm tra nghiệm thu: đủ ba
khoá và lý do của khoá nào cũng là một topic của mục tiêu. Không tính vào M1.

S2, thiếu một topic: mỗi cặp mục tiêu và topic trong goals.csv sinh `per_pair` người. Topic của
mục tiêu và mọi topic tiên quyết của chúng (cả tiên quyết của tiên quyết) có mức nắm vững ngẫu
nhiên từ max(target, 0.6) đến 1.0; riêng topic bị cài thiếu lấy từ 0 đến 0.4. Khoá chỉ dạy topic
đã nắm vững từ 0.6 coi như đã ghi danh.

Khoá đúng của một người S2 là khoá chưa ghi danh dạy topic bị cài thiếu với trọng số 1.0. Hit@3 là
tỉ lệ người có ít nhất một khoá đúng trong ba khoá được gợi ý. Ba thuật toán chạy trên cùng trạng
thái; số ghi danh của baseline "đông người nhất" lấy từ chính nhóm S2; thứ tự lộ trình cố định là
thứ tự dòng của courses.csv. Kèm xác suất trúng nếu chọn bừa ba khoá trong số khoá chưa ghi danh.
"""

import argparse
import csv
import random
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from math import comb
from pathlib import Path

from app.recommender.baselines import recommend_most_enrolled, recommend_track_order
from app.recommender.personalized import TOP_N, CandidateCourse, rank_courses

SEED_DIR = Path(__file__).resolve().parents[2] / "seed"

MASTERED = 0.6
GAP_MAX = 0.4
PER_PAIR = 5
DEFAULT_SEED = 63
ALGORITHMS = ("personalized", "most_enrolled", "track_order")

# Mục tiêu đặt ở comment giá trị mục tiêu của #67
TARGET_HIT_RATE = 0.90
TARGET_MARGIN = 0.30


@dataclass(frozen=True)
class SimCourse:
    id: int
    slug: str
    teaches: tuple[tuple[int, float], ...]
    requires: tuple[int, ...]


@dataclass(frozen=True)
class Catalog:
    topic_ids: dict[str, int]
    prerequisites: dict[int, tuple[int, ...]]
    goals: dict[str, dict[int, float]]
    courses: tuple[SimCourse, ...]


@dataclass(frozen=True)
class SimLearner:
    id: int
    goal: str
    gap_topic: int
    mastery: dict[int, float]
    enrolled: frozenset[int]


@dataclass(frozen=True)
class M1Result:
    learners: int
    hit_rate: dict[str, float]
    random_hit_rate: float
    by_goal: dict[str, dict[str, float]]


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def _slugs(value: str) -> list[str]:
    return [slug for slug in value.split(";") if slug]


def load_catalog(seed_dir: Path = SEED_DIR) -> Catalog:
    topic_rows = _read(seed_dir / "topics.csv")
    topic_ids = {row["slug"]: position for position, row in enumerate(topic_rows, start=1)}
    prerequisites = {
        topic_ids[row["slug"]]: tuple(topic_ids[p] for p in _slugs(row["prerequisites"]))
        for row in topic_rows
    }
    goals: dict[str, dict[int, float]] = defaultdict(dict)
    for row in _read(seed_dir / "goals.csv"):
        goals[row["goal_slug"]][topic_ids[row["topic_slug"]]] = float(row["target_mastery"])
    courses = []
    for position, row in enumerate(_read(seed_dir / "courses.csv"), start=1):
        # Chưa có cột weight thì như database: trọng số mặc định 1.0
        weight = float(row.get("weight") or 1.0)
        courses.append(
            SimCourse(
                position,
                row["slug"],
                tuple((topic_ids[t], weight) for t in _slugs(row["teaches"])),
                tuple(topic_ids[t] for t in _slugs(row["requires"])),
            )
        )
    return Catalog(topic_ids, prerequisites, dict(goals), tuple(courses))


def _ancestors(catalog: Catalog, topic_id: int) -> set[int]:
    found: set[int] = set()
    stack = list(catalog.prerequisites[topic_id])
    while stack:
        current = stack.pop()
        if current not in found:
            found.add(current)
            stack.extend(catalog.prerequisites[current])
    return found


def one_gap_learners(
    catalog: Catalog, rng: random.Random, per_pair: int = PER_PAIR
) -> list[SimLearner]:
    """Nhóm S2: per_pair người cho mỗi cặp mục tiêu và topic, theo thứ tự trong goals.csv."""
    learners: list[SimLearner] = []
    for goal, targets in catalog.goals.items():
        known = set(targets)
        for topic_id in targets:
            known |= _ancestors(catalog, topic_id)
        for gap in targets:
            for _ in range(per_pair):
                mastery = {
                    t: rng.uniform(max(targets.get(t, 0.0), MASTERED), 1.0) for t in sorted(known)
                }
                mastery[gap] = rng.uniform(0.0, GAP_MAX)
                enrolled = frozenset(
                    course.id
                    for course in catalog.courses
                    if all(mastery.get(t, 0.0) >= MASTERED for t, _ in course.teaches)
                )
                learners.append(SimLearner(len(learners) + 1, goal, gap, mastery, enrolled))
    return learners


def correct_courses(catalog: Catalog, learner: SimLearner) -> set[int]:
    return {
        course.id
        for course in catalog.courses
        if course.id not in learner.enrolled
        and any(t == learner.gap_topic and w == 1.0 for t, w in course.teaches)
    }


def random_hit_probability(candidates: int, correct: int, n: int = TOP_N) -> float:
    """Xác suất có ít nhất một khoá đúng khi chọn bừa n khoá trong số khoá ứng viên."""
    picked = min(n, candidates)
    if picked == 0:
        return 0.0
    return 1 - comb(candidates - correct, picked) / comb(candidates, picked)


def _personalized(catalog: Catalog, learner: SimLearner) -> list[int]:
    candidates = [
        CandidateCourse(course.id, course.requires, course.teaches)
        for course in catalog.courses
        if course.id not in learner.enrolled
    ]
    ranked = rank_courses(candidates, catalog.goals[learner.goal], learner.mastery)
    return [scored.course_id for scored in ranked]


def _recommendations(
    catalog: Catalog, learners: Sequence[SimLearner]
) -> dict[str, list[list[int]]]:
    enrollments = [
        (learner.id, course_id) for learner in learners for course_id in learner.enrolled
    ]
    course_ids = [course.id for course in catalog.courses]
    result: dict[str, list[list[int]]] = {name: [] for name in ALGORITHMS}
    for learner in learners:
        result["personalized"].append(_personalized(catalog, learner))
        rows = recommend_most_enrolled(learner.id, enrollments, learner.enrolled, course_ids)
        result["most_enrolled"].append([row.course_id for row in rows])
        rows = recommend_track_order(learner.id, course_ids, learner.enrolled)
        result["track_order"].append([row.course_id for row in rows])
    return result


def evaluate_m1(catalog: Catalog, learners: Sequence[SimLearner]) -> M1Result:
    lists = _recommendations(catalog, learners)
    hits: dict[str, list[float]] = {name: [] for name in (*ALGORITHMS, "random")}
    per_goal: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for index, learner in enumerate(learners):
        correct = correct_courses(catalog, learner)
        candidates = len(catalog.courses) - len(learner.enrolled)
        outcome = {name: float(bool(correct & set(lists[name][index]))) for name in ALGORITHMS}
        outcome["random"] = random_hit_probability(candidates, len(correct))
        for name, value in outcome.items():
            hits[name].append(value)
            per_goal[learner.goal][name].append(value)

    def mean(values: list[float]) -> float:
        return sum(values) / len(values)

    return M1Result(
        learners=len(learners),
        hit_rate={name: mean(hits[name]) for name in ALGORITHMS},
        random_hit_rate=mean(hits["random"]),
        by_goal={
            goal: {name: mean(values) for name, values in by_name.items()}
            for goal, by_name in per_goal.items()
        },
    )


def beginner_check(catalog: Catalog) -> dict[str, list[tuple[str, str, bool]]]:
    """Nhóm S1: với mỗi mục tiêu, (slug khoá, slug topic lý do, lý do có thuộc mục tiêu không)."""
    slugs = {course.id: course.slug for course in catalog.courses}
    topic_slugs = {topic_id: slug for slug, topic_id in catalog.topic_ids.items()}
    candidates = [CandidateCourse(c.id, c.requires, c.teaches) for c in catalog.courses]
    return {
        goal: [
            (slugs[s.course_id], topic_slugs[s.reason_topic_id], s.reason_topic_id in targets)
            for s in rank_courses(candidates, targets, {})
        ]
        for goal, targets in catalog.goals.items()
    }


def _report(catalog: Catalog, result: M1Result, seed: int, per_pair: int) -> str:
    best_baseline = max(result.hit_rate["most_enrolled"], result.hit_rate["track_order"])
    margin = result.hit_rate["personalized"] - best_baseline
    met = result.hit_rate["personalized"] >= TARGET_HIT_RATE and margin >= TARGET_MARGIN
    lines = [
        f"M1 (Hit@3) trên nhóm S2: {result.learners} học viên, {per_pair} người mỗi cặp, "
        f"seed {seed}, {len(catalog.courses)} khoá",
        "",
        "| Mục tiêu | personalized | most_enrolled | track_order | chọn bừa |",
        "|---|---|---|---|---|",
    ]
    for goal, rates in result.by_goal.items():
        lines.append(
            f"| {goal} | {rates['personalized']:.2f} | {rates['most_enrolled']:.2f} "
            f"| {rates['track_order']:.2f} | {rates['random']:.2f} |"
        )
    lines.append(
        f"| Tất cả | {result.hit_rate['personalized']:.2f} | "
        f"{result.hit_rate['most_enrolled']:.2f} | {result.hit_rate['track_order']:.2f} | "
        f"{result.random_hit_rate:.2f} |"
    )
    lines += [
        "",
        f"Mục tiêu: personalized từ {TARGET_HIT_RATE:.2f} và hơn baseline tốt hơn ít nhất "
        f"{TARGET_MARGIN * 100:.0f} điểm phần trăm. Cách biệt đo được {margin * 100:.0f} điểm. "
        f"{'Đạt' if met else 'Không đạt'}.",
        "",
        "Nhóm S1 (người mới): ba khoá được gợi ý và topic lý do",
        "",
        "| Mục tiêu | Khoá 1 | Khoá 2 | Khoá 3 | Lý do thuộc mục tiêu |",
        "|---|---|---|---|---|",
    ]
    for goal, rows in beginner_check(catalog).items():
        cells = [f"{course} ({topic})" for course, topic, _ in rows]
        cells += [""] * (TOP_N - len(cells))
        ok = len(rows) == TOP_N and all(in_goal for *_, in_goal in rows)
        lines.append(f"| {goal} | {' | '.join(cells)} | {'Có' if ok else 'Không'} |")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Mô phỏng M1 (Hit@3) trên danh mục của seed")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--per-pair", type=int, default=PER_PAIR)
    parser.add_argument("--seed-dir", type=Path, default=SEED_DIR)
    args = parser.parse_args(argv)
    catalog = load_catalog(args.seed_dir)
    learners = one_gap_learners(catalog, random.Random(args.seed), args.per_pair)
    print(_report(catalog, evaluate_m1(catalog, learners), args.seed, args.per_pair))


if __name__ == "__main__":
    main()
