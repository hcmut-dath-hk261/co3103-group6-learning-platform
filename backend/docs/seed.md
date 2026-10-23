# Seed data

Status: **first batch, issue #15**. It loads the topic taxonomy and the learning goals from [`backend/seed/`](../seed/), creates one trial account for each role, and generates ten published sample courses from a template, each with chapters, lessons, text material and a topic tagged quiz at the end of every chapter. The content of those courses is placeholder text, enough for the frontend and the recommender to work against; a later batch replaces it with real lessons.

The code is [`app/seed.py`](../app/seed.py). If this page and the code disagree, the code wins.

## Run it

The database must be migrated first, which the backend container does when it starts. Set the three passwords in the table below, then run one command.

With Docker Compose, on your machine or on staging, after putting the passwords in the `.env` at the repository root:

```bash
docker compose exec backend python -m app.seed
```

With the API running directly through uv, from the `backend` directory, after exporting the passwords in your shell or writing them in `backend/.env`:

```bash
uv run python -m app.seed
```

The output says what it loaded and which accounts it created:

```
Đã nạp 37 topic, 6 mục tiêu, 43 cặp
Tài khoản thử: tạo mới 3, giữ nguyên 0
Khoá học mẫu: tạo mới 10, giữ nguyên 0
```

## Environment variables

| Variable | Account it sets | Role |
|---|---|---|
| `SEED_LEARNER_PASSWORD` | `learner@example.com` | `learner` |
| `SEED_INSTRUCTOR_PASSWORD` | `instructor@example.com` | `instructor` |
| `SEED_ADMIN_PASSWORD` | `admin@example.com` | `admin` |

Each password needs at least 8 characters, the same rule as registration. If one is missing or shorter, the seed stops before writing anything and exits with status 1. Passwords are hashed with `app.security.hash_password`; the repository never holds them. Staging is reachable from the Internet, so use long random passwords there, for example from `openssl rand -base64 18`, and share them with the team outside the repository.

## Running it again

Running the seed again never creates a duplicate. Everything happens in one transaction, so a run that fails leaves the database as it was.

| Table | Matched on | When the row already exists |
|---|---|---|
| `topics` | `slug` | `name` is updated from `topics.csv` |
| `goals` | `slug` | `title` is updated from `goal_name`; `description` is kept |
| `goal_topics` | goal and topic | `target_mastery` is updated |
| `users` | `email` | Left as it is, password included |
| `courses` | `slug` | Left as it is, with everything inside it: topics, chapters, lessons, material and quizzes |

Sample courses are created once and then belong to whoever edits them, so an instructor or a learner working on staging never loses a lesson or a quiz attempt to a rerun. To regenerate one course after changing the template or `courses.csv`, delete that course by hand (its chapters, lessons, quizzes and enrolments go with it) and run the seed again.

The seed never deletes a row. A topic or a goal removed from a CSV file stays in the database until someone removes it by hand. Changing a password variable after the account exists does not change that account.

## What the CSV columns map to

| File | Column | Stored in |
|---|---|---|
| `topics.csv` | `slug`, `name` | `topics.slug`, `topics.name` |
| `topics.csv` | `area`, `level`, `prerequisites` | Not stored: the data model has no column for them yet |
| `goals.csv` | `goal_slug`, `goal_name` | `goals.slug`, `goals.title` |
| `goals.csv` | `topic_slug`, `target_mastery` | One `goal_topics` row per CSV row |
| `courses.csv` | `slug`, `title`, `level`, `summary` | `courses` row of the same names, owned by `instructor@example.com`, `status` `published` |
| `courses.csv` | `teaches` | One chapter per topic in the order listed, and one `course_topics` row with role `teaches` and weight 1.0 |
| `courses.csv` | `requires` | One `course_topics` row with role `requires` and weight 1.0 |

`teaches` and `requires` hold topic slugs separated by semicolons, like `prerequisites` in `topics.csv`. `level` is `beginner`, `intermediate` or `advanced`.

`topics.description` and `goals.description` start empty, because neither file has a description column. A goal row that names a topic missing from `topics.csv`, or a goal slug that appears with two different names, stops the seed and reports the line number.

A course row with an unknown topic or level, an empty `teaches`, a slug used twice, or a topic listed twice in the same course stops the seed before anything is written, and reports the line number.

## The course template

The template lives in `app/seed.py` (`LESSON_TEMPLATES`, `QUIZ_TITLE`, `QUESTION_TEMPLATES`). For each topic in `teaches`, it generates:

| Item | Generated |
|---|---|
| Chapter | Titled with the topic name |
| Lessons | Two: "key ideas" and "worked examples", each with one text material in Markdown |
| Quiz | One published quiz at the end of the chapter, unlimited attempts, no due date |
| Questions | Three, one point each, all tagged with the chapter topic: two single choice and one multiple choice, four options each |

The correct options are the same in every quiz, so whoever tests the quiz flow knows the result in advance:

| Question | Kind | Correct options |
|---|---|---|
| 1 | Single choice | B |
| 2 | Single choice | D |
| 3 | Multiple choice | A and C |

The ten courses in `courses.csv` cover all 37 topics once each, in three tracks: Python (four courses), SQL (three) and web (three). Each topic is taught by exactly one course, so the first recommender numbers are easy to check by hand; overlapping courses can be added as new rows.

## Tests

[`tests/test_seed.py`](../tests/test_seed.py) runs on real PostgreSQL, like the other database tests, and rolls back everything it writes. Most tests use their own small CSV files, `@seed.test` emails and `seedtest` course slugs, so they pass on a database where the real seed has already run. One test loads the real CSV files twice and checks that every row arrived, including one chapter per `teaches` topic of every course.
