# Seed data

Status: **first batch, issue #15**. It loads the topic taxonomy and the learning goals from [`backend/seed/`](../seed/) and creates one trial account for each role. Courses with chapters, lessons and topic tagged quizzes, the other half of #15, come in a later pull request.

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

The seed never deletes a row. A topic or a goal removed from a CSV file stays in the database until someone removes it by hand. Changing a password variable after the account exists does not change that account.

## What the CSV columns map to

| File | Column | Stored in |
|---|---|---|
| `topics.csv` | `slug`, `name` | `topics.slug`, `topics.name` |
| `topics.csv` | `area`, `level`, `prerequisites` | Not stored: the data model has no column for them yet |
| `goals.csv` | `goal_slug`, `goal_name` | `goals.slug`, `goals.title` |
| `goals.csv` | `topic_slug`, `target_mastery` | One `goal_topics` row per CSV row |

`topics.description` and `goals.description` start empty, because neither file has a description column. A goal row that names a topic missing from `topics.csv`, or a goal slug that appears with two different names, stops the seed and reports the line number.

## Tests

[`tests/test_seed.py`](../tests/test_seed.py) runs on real PostgreSQL, like the other database tests, and rolls back everything it writes. Most tests use their own small CSV files and `@seed.test` emails, so they pass on a database where the real seed has already run. One test loads the real CSV files twice and checks that every row arrived.
