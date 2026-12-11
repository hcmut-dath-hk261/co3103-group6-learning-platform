"""Nạp topic, mục tiêu học, ba tài khoản thử và khoá học mẫu vào database (#15). Owner: lead,
platform và data.

Chạy trong thư mục backend:  uv run python -m app.seed

Chạy lại bao nhiêu lần cũng không sinh bản trùng. Topic và mục tiêu khớp theo slug, tên lấy lại
từ CSV. Tài khoản khớp theo email, khoá học khớp theo slug; đã có thì giữ nguyên, kể cả mật khẩu
và nội dung khoá. Ngoại lệ duy nhất: tài khoản học viên thử chưa có mục tiêu học thì được gán
TRIAL_LEARNER_GOAL. Seed chỉ thêm và sửa, không xoá dòng nào.
"""

import csv
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models.assessment import Assessment, AssessmentKind, Question, QuestionKind, QuestionOption
from app.models.courses import (
    Chapter,
    Course,
    CourseLevel,
    CourseStatus,
    Lesson,
    Material,
    MaterialKind,
)
from app.models.recommender import CourseTopic, Goal, GoalTopic, QuestionTopic, Topic, TopicRole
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

# Mục tiêu học của tài khoản học viên thử. Không có mục tiêu thì dashboard không gợi ý khoá nào
# và không ghi baseline, nên người dùng thử sẽ không thấy phần nâng cao.
TRIAL_LEARNER_GOAL = "python-basics"

# Cùng ngưỡng với form đăng ký. Staging mở ra Internet nên tài khoản quản trị cũng phải theo.
MIN_PASSWORD_LENGTH = 8

# Template sinh nội dung cho khoá học mẫu: mỗi topic trong cột teaches của courses.csv thành một
# chương, chương có các bài dưới đây và một quiz cuối chương. Nội dung là chữ giữ chỗ, đủ cho
# frontend và recommender thử, đợt seed sau thay bằng bài thật. {topic} là tên topic, {course}
# là tên khoá.
LESSON_TEMPLATES = (
    (
        "{topic}: key ideas",
        "The ideas behind {topic} and where they fit in {course}.",
        "# {topic}\n\n"
        "*Generated sample content for the course {course}. "
        "The real lesson replaces it in a later seed batch.*\n\n"
        "This lesson introduces {topic}. Read it, then continue to the worked examples.\n",
    ),
    (
        "{topic}: worked examples",
        "Step by step examples of {topic}, then the chapter quiz.",
        "# {topic}: worked examples\n\n"
        "*Generated sample content for the course {course}.*\n\n"
        "Work through the examples, then take the chapter quiz. Every question in it is tagged "
        "with the topic {topic}, so your answers update your mastery of it.\n",
    ),
)

QUIZ_TITLE = "Quiz: {topic}"
QUIZ_INSTRUCTIONS = "Answer every question, then submit. All questions are about {topic}."
OPTION_LABELS = ("A", "B", "C", "D")
# Đáp án đúng cố định để người thử luồng làm bài biết trước kết quả mình sẽ nhận.
QUESTION_TEMPLATES = (
    (QuestionKind.SINGLE_CHOICE, "Sample question 1 on {topic}: pick the correct option.", "B"),
    (QuestionKind.SINGLE_CHOICE, "Sample question 2 on {topic}: pick the correct option.", "D"),
    (
        QuestionKind.MULTIPLE_CHOICE,
        "Sample question 3 on {topic}: pick every correct option.",
        "AC",
    ),
)


class SeedError(Exception):
    """Dữ liệu hoặc cấu hình sai. Seed dừng trước khi commit, database giữ nguyên."""


@dataclass
class SeedReport:
    topics: int
    goals: int
    goal_topics: int
    created_accounts: list[str]
    courses: int
    created_courses: list[str]


@dataclass
class CourseSpec:
    """Một dòng courses.csv đã kiểm tra. teaches giữ thứ tự, vì đó là thứ tự các chương.

    weight là trọng số của mọi topic khoá dạy: 1.0 cho khoá lộ trình và khoá chuyên sâu, 0.4 cho
    khoá tổng quan (#61). Topic trong requires luôn có trọng số 1.0.
    """

    slug: str
    title: str
    level: CourseLevel
    summary: str
    teaches: list[str]
    requires: list[str]
    weight: float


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
    """Trả về email của những tài khoản vừa tạo. Tài khoản đã có không bị đụng tới ở bước này."""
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


def _set_trial_learner_goal(session: Session) -> None:
    """Gán TRIAL_LEARNER_GOAL cho học viên thử nếu tài khoản chưa có mục tiêu.

    Tài khoản tạo trước khi có mục tiêu học vẫn mang goal_id rỗng, và giao diện không có chỗ chọn
    lại, nên seed bù vào. Mục tiêu đã có thì giữ nguyên. Bộ CSV không có mục tiêu này thì bỏ qua.
    """
    goal_id = session.scalar(select(Goal.id).where(Goal.slug == TRIAL_LEARNER_GOAL))
    if goal_id is None:
        return
    learner_emails = [email for email, _, role, _ in TRIAL_ACCOUNTS if role == Role.LEARNER]
    session.execute(
        update(User)
        .where(User.email.in_(learner_emails), User.goal_id.is_(None))
        .values(goal_id=goal_id)
    )


def _topic_list(value: str) -> list[str]:
    return [slug for slug in value.split(";") if slug]


def _weight(value: str, line: int) -> float:
    try:
        weight = float(value)
    except ValueError:
        weight = 0.0
    if not 0 < weight <= 1:
        raise SeedError(f"courses.csv dòng {line}: trọng số {value} phải lớn hơn 0 và không quá 1")
    return weight


def _parse_courses(rows: list[dict[str, str]], topic_names: dict[str, str]) -> list[CourseSpec]:
    """Kiểm tra hết courses.csv trước khi ghi bất cứ gì, như với mật khẩu."""
    levels = {level.value for level in CourseLevel}
    specs: list[CourseSpec] = []
    seen: set[str] = set()
    for line, row in enumerate(rows, start=2):  # dòng 1 là tiêu đề cột
        slug = row["slug"]
        teaches, requires = _topic_list(row["teaches"]), _topic_list(row["requires"])
        if slug in seen:
            raise SeedError(f"courses.csv dòng {line}: khoá {slug} xuất hiện hai lần")
        if row["level"] not in levels:
            raise SeedError(f"courses.csv dòng {line}: level {row['level']} không hợp lệ")
        if not teaches:
            raise SeedError(f"courses.csv dòng {line}: khoá {slug} chưa dạy topic nào")
        for topic in teaches + requires:
            if topic not in topic_names:
                raise SeedError(f"courses.csv dòng {line}: topic {topic} không có trong topics.csv")
        if len(set(teaches)) < len(teaches) or set(teaches) & set(requires):
            raise SeedError(f"courses.csv dòng {line}: một topic chỉ được ghi một lần trong khoá")
        weight = _weight(row.get("weight", ""), line)
        seen.add(slug)
        specs.append(
            CourseSpec(
                slug,
                row["title"],
                CourseLevel(row["level"]),
                row["summary"],
                teaches,
                requires,
                weight,
            )
        )
    return specs


def _add_chapter(
    session: Session, course: Course, position: int, topic_id: int, topic_name: str
) -> None:
    """Một chương từ template: các bài, mỗi bài một học liệu chữ, rồi quiz cuối chương."""
    fields = {"topic": topic_name, "course": course.title}
    chapter = Chapter(course_id=course.id, position=position, title=topic_name)
    session.add(chapter)
    session.flush()

    for lesson_position, (title, summary, body) in enumerate(LESSON_TEMPLATES, start=1):
        lesson = Lesson(
            chapter_id=chapter.id,
            position=lesson_position,
            title=title.format(**fields),
            summary=summary.format(**fields),
        )
        session.add(lesson)
        session.flush()
        session.add(
            Material(
                lesson_id=lesson.id,
                position=1,
                kind=MaterialKind.TEXT,
                title="Reading",
                body=body.format(**fields),
            )
        )

    quiz = Assessment(
        course_id=course.id,
        chapter_id=chapter.id,
        kind=AssessmentKind.QUIZ,
        title=QUIZ_TITLE.format(**fields),
        instructions=QUIZ_INSTRUCTIONS.format(**fields),
        is_published=True,
    )
    session.add(quiz)
    session.flush()

    for question_position, (kind, prompt, correct) in enumerate(QUESTION_TEMPLATES, start=1):
        question = Question(
            assessment_id=quiz.id,
            position=question_position,
            kind=kind,
            prompt=prompt.format(**fields),
            points=1,
            explanation=f"Generated sample question. Correct: {', '.join(correct)}.",
        )
        session.add(question)
        session.flush()
        session.add_all(
            QuestionOption(
                question_id=question.id,
                position=option_position,
                text=f"Option {label}",
                is_correct=label in correct,
            )
            for option_position, label in enumerate(OPTION_LABELS, start=1)
        )
        session.add(QuestionTopic(question_id=question.id, topic_id=topic_id))


def _insert_courses(
    session: Session,
    specs: list[CourseSpec],
    topic_ids: dict[str, int],
    topic_names: dict[str, str],
) -> list[str]:
    """Trả về slug của những khoá vừa tạo. Khoá đã có không bị đụng tới, kể cả nội dung bên trong.

    Giảng viên chủ khoá là tài khoản giảng viên thử, và mọi khoá được xuất bản ngay.
    """
    instructor_email = next(
        email for email, _, role, _ in TRIAL_ACCOUNTS if role == Role.INSTRUCTOR
    )
    instructor_id = session.scalars(select(User.id).where(User.email == instructor_email)).one()
    existing = set(
        session.scalars(select(Course.slug).where(Course.slug.in_([spec.slug for spec in specs])))
    )
    now = datetime.now(UTC)
    created: list[str] = []
    for spec in specs:
        if spec.slug in existing:
            continue
        course = Course(
            instructor_id=instructor_id,
            slug=spec.slug,
            title=spec.title,
            summary=spec.summary,
            level=spec.level,
            status=CourseStatus.PUBLISHED,
            published_at=now,
        )
        session.add(course)
        session.flush()
        session.add_all(
            CourseTopic(course_id=course.id, topic_id=topic_ids[slug], role=role, weight=weight)
            for role, slugs, weight in (
                (TopicRole.TEACHES, spec.teaches, spec.weight),
                (TopicRole.REQUIRES, spec.requires, 1.0),
            )
            for slug in slugs
        )
        for position, slug in enumerate(spec.teaches, start=1):
            _add_chapter(session, course, position, topic_ids[slug], topic_names[slug])
        created.append(spec.slug)
    return created


def seed(session: Session, seed_dir: Path = SEED_DIR) -> SeedReport:
    """Ghi vào session nhưng không commit, để người gọi quyết định."""
    passwords = _trial_passwords()
    topic_rows = _read_csv(seed_dir / "topics.csv")
    topic_names = {row["slug"]: row["name"] for row in topic_rows}
    courses = _parse_courses(_read_csv(seed_dir / "courses.csv"), topic_names)
    topic_ids = _upsert_topics(session, topic_rows)
    goals, goal_topics = _upsert_goals(session, _read_csv(seed_dir / "goals.csv"), topic_ids)
    created_accounts = _insert_accounts(session, passwords)
    _set_trial_learner_goal(session)
    created_courses = _insert_courses(session, courses, topic_ids, topic_names)
    return SeedReport(
        len(topic_ids), goals, goal_topics, created_accounts, len(courses), created_courses
    )


def main() -> None:
    with SessionLocal() as session:
        try:
            report = seed(session)
        except SeedError as error:
            sys.exit(f"Seed dừng, database chưa đổi gì: {error}")
        session.commit()
    kept = len(TRIAL_ACCOUNTS) - len(report.created_accounts)
    kept_courses = report.courses - len(report.created_courses)
    print(f"Đã nạp {report.topics} topic, {report.goals} mục tiêu, {report.goal_topics} cặp")
    print(f"Tài khoản thử: tạo mới {len(report.created_accounts)}, giữ nguyên {kept}")
    print(f"Khoá học mẫu: tạo mới {len(report.created_courses)}, giữ nguyên {kept_courses}")


if __name__ == "__main__":
    main()
