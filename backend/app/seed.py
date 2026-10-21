"""Nạp topic, mục tiêu học và ba tài khoản thử vào database (#15). Owner: lead, platform và data.

Chạy trong thư mục backend:  uv run python -m app.seed

Chạy lại bao nhiêu lần cũng không sinh bản trùng. Topic và mục tiêu khớp theo slug, tên lấy lại
từ CSV. Tài khoản khớp theo email, đã có thì giữ nguyên, kể cả mật khẩu. Seed chỉ thêm và sửa,
không xoá dòng nào.
"""

import csv
import sys
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models.recommender import Goal, GoalTopic, Topic
from app.models.users import AccountStatus, Role, User
from app.security import hash_password

SEED_DIR = Path(__file__).resolve().parent.parent / "seed"

# Email cố định để cả nhóm biết đăng nhập bằng gì. Mật khẩu lấy từ trường settings ở cột cuối,
# tức biến môi trường SEED_LEARNER_PASSWORD, SEED_INSTRUCTOR_PASSWORD, SEED_ADMIN_PASSWORD.
TRIAL_ACCOUNTS = (
    ("learner@example.com", "Trial Learner", Role.LEARNER, "seed_learner_password"),
    ("instructor@example.com", "Trial Instructor", Role.INSTRUCTOR, "seed_instructor_password"),
    ("admin@example.com", "Trial Admin", Role.ADMIN, "seed_admin_password"),
)

# Cùng ngưỡng với form đăng ký. Staging mở ra Internet nên tài khoản quản trị cũng phải theo.
MIN_PASSWORD_LENGTH = 8


class SeedError(Exception):
    """Dữ liệu hoặc cấu hình sai. Seed dừng trước khi commit, database giữ nguyên."""


@dataclass
class SeedReport:
    topics: int
    goals: int
    goal_topics: int
    created_accounts: list[str]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def _trial_passwords() -> dict[str, str]:
    """Mật khẩu theo email, kiểm tra trước khi ghi gì vào database."""
    passwords = {email: getattr(settings, field) for email, _, _, field in TRIAL_ACCOUNTS}
    too_short = [
        field.upper()
        for email, _, _, field in TRIAL_ACCOUNTS
        if len(passwords[email]) < MIN_PASSWORD_LENGTH
    ]
    if too_short:
        raise SeedError(f"cần đặt {', '.join(too_short)}, ít nhất {MIN_PASSWORD_LENGTH} ký tự")
    return passwords


def _upsert_topics(session: Session, rows: list[dict[str, str]]) -> dict[str, int]:
    # Cột area, level, prerequisites của topics.csv chưa có chỗ trong data model nên chưa nạp.
    stmt = insert(Topic).values(
        [{"slug": row["slug"], "name": row["name"], "description": ""} for row in rows]
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[Topic.slug], set_={"name": stmt.excluded.name}
    ).returning(Topic.slug, Topic.id)
    return dict(session.execute(stmt).all())


def _upsert_goals(
    session: Session, rows: list[dict[str, str]], topic_ids: dict[str, int]
) -> tuple[int, int]:
    """Mỗi dòng goals.csv là một cặp mục tiêu và topic. Trả về số mục tiêu và số cặp."""
    titles: dict[str, str] = {}
    pairs: list[tuple[str, int, float]] = []
    for line, row in enumerate(rows, start=2):  # dòng 1 là tiêu đề cột
        slug, topic = row["goal_slug"], row["topic_slug"]
        if titles.setdefault(slug, row["goal_name"]) != row["goal_name"]:
            raise SeedError(f"goals.csv dòng {line}: mục tiêu {slug} mang hai tên khác nhau")
        if topic not in topic_ids:
            raise SeedError(f"goals.csv dòng {line}: topic {topic} không có trong topics.csv")
        pairs.append((slug, topic_ids[topic], float(row["target_mastery"])))

    goals = insert(Goal).values(
        [{"slug": slug, "title": title, "description": ""} for slug, title in titles.items()]
    )
    goals = goals.on_conflict_do_update(
        index_elements=[Goal.slug], set_={"title": goals.excluded.title}
    ).returning(Goal.slug, Goal.id)
    goal_ids = dict(session.execute(goals).all())

    links = insert(GoalTopic).values(
        [
            {"goal_id": goal_ids[slug], "topic_id": topic_id, "target_mastery": target}
            for slug, topic_id, target in pairs
        ]
    )
    links = links.on_conflict_do_update(
        index_elements=[GoalTopic.goal_id, GoalTopic.topic_id],
        set_={"target_mastery": links.excluded.target_mastery},
    )
    session.execute(links)
    return len(goal_ids), len(pairs)


def _insert_accounts(session: Session, passwords: dict[str, str]) -> list[str]:
    """Trả về email của những tài khoản vừa tạo. Tài khoản đã có không bị đụng tới."""
    stmt = insert(User).values(
        [
            {
                "email": email,
                "password_hash": hash_password(passwords[email]),
                "full_name": full_name,
                "role": role,
                "status": AccountStatus.ACTIVE,
            }
            for email, full_name, role, _ in TRIAL_ACCOUNTS
        ]
    )
    stmt = stmt.on_conflict_do_nothing(index_elements=[User.email]).returning(User.email)
    return list(session.execute(stmt).scalars())


def seed(session: Session, seed_dir: Path = SEED_DIR) -> SeedReport:
    """Ghi vào session nhưng không commit, để người gọi quyết định."""
    passwords = _trial_passwords()
    topic_ids = _upsert_topics(session, _read_csv(seed_dir / "topics.csv"))
    goals, goal_topics = _upsert_goals(session, _read_csv(seed_dir / "goals.csv"), topic_ids)
    created = _insert_accounts(session, passwords)
    return SeedReport(len(topic_ids), goals, goal_topics, created)


def main() -> None:
    with SessionLocal() as session:
        try:
            report = seed(session)
        except SeedError as error:
            sys.exit(f"Seed dừng, database chưa đổi gì: {error}")
        session.commit()
    kept = len(TRIAL_ACCOUNTS) - len(report.created_accounts)
    print(f"Đã nạp {report.topics} topic, {report.goals} mục tiêu, {report.goal_topics} cặp")
    print(f"Tài khoản thử: tạo mới {len(report.created_accounts)}, giữ nguyên {kept}")


if __name__ == "__main__":
    main()
