# Seed data

Status: **first batch, issue #15; catalog of 30 courses, issue #63**. It loads the topic taxonomy and the learning goals from [`backend/seed/`](../seed/), creates one trial account for each role, and generates thirty published sample courses from a template, each with chapters, lessons, text material and a topic tagged quiz at the end of every chapter. The content of those courses is placeholder text, enough for the frontend and the recommender to work against; a later batch replaces it with real lessons.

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
Khoá học mẫu: tạo mới 30, giữ nguyên 0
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
| `courses.csv` | `teaches` | One chapter per topic in the order listed, and one `course_topics` row with role `teaches` and the weight of the `weight` column |
| `courses.csv` | `requires` | One `course_topics` row with role `requires` and weight 1.0 |
| `courses.csv` | `weight` | The weight of every topic the course teaches, greater than 0 and at most 1 |

`teaches` and `requires` hold topic slugs separated by semicolons, like `prerequisites` in `topics.csv`. `level` is `beginner`, `intermediate` or `advanced`.

`topics.description` and `goals.description` start empty, because neither file has a description column. A goal row that names a topic missing from `topics.csv`, or a goal slug that appears with two different names, stops the seed and reports the line number.

A course row with an unknown topic or level, an empty `teaches`, a slug used twice, a topic listed twice in the same course, or a `weight` that is missing, not a number, 0 or below, or above 1 stops the seed before anything is written, and reports the line number.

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

## The catalog

`courses.csv` holds the 30 courses agreed in #61, in three kinds. Every one of the 37 topics is taught by at least two courses, so a learner with one missing topic has more than one course to choose from and the recommender has to rank.

| Rows | Kind | Courses | Weight | What they teach |
|---|---|---|---|---|
| 1 to 10 | Track | The first batch, slugs unchanged: Python (four), SQL (three), web (three) | 1.0 | Every topic exactly once, in track order |
| 11 to 18 | Survey | Introductory tours, three for Python, two for SQL, three for web | 0.4 | Three to six topics each, every topic exactly once across the eight |
| 19 to 30 | Focused | One or two topics in depth | 1.0 | 18 topics, each also taught by a track course |

The first ten rows are the track, in the order a learner takes them, so the track order baseline can read it from the file. The weight is what the recommender multiplies a topic gap by. A survey course that touches many goal topics still reaches a beginner who lacks all of them, while a learner who lacks one topic gets the track or focused course for it first. The value 0.4 stays fixed once the first simulation for #67 has run on this catalog.

`requires` of the twenty new courses lists the direct prerequisites (from `topics.csv`) of the topics a course teaches, minus the topics the course teaches itself and minus any topic that is already a prerequisite of another one in the list. The ten track courses keep the `requires` of the first batch.

On a database that already holds the first ten courses, running the seed again adds the twenty new ones and leaves the first ten as they are; their topics keep weight 1.0, the same value the file gives them.

The seed never updates a course that already exists, and that includes its topic weights. Changing a `weight` in the file after a database has been seeded therefore leaves the old value in `course_topics`, while the M1 simulation reads the new one from the file. To change a weight on a seeded database, delete that course and run the seed again.

The seed inserts courses in file order, so their ids follow the row order of `courses.csv`. The track order baseline sorts the catalog by `id` (agreed in #61 on 28 Nov 2026), which makes it the same order as the file.

## Tests

[`tests/test_seed.py`](../tests/test_seed.py) runs on real PostgreSQL, like the other database tests, and rolls back everything it writes. Most tests use their own small CSV files, `@seed.test` emails and `seedtest` course slugs, so they pass on a database where the real seed has already run. One test loads the real CSV files twice and checks that every row arrived, including one chapter per `teaches` topic of every course, the weight of every `course_topics` row against the `weight` column, and ids that follow the row order.

[`tests/test_seed_catalog.py`](../tests/test_seed_catalog.py) needs no database: it checks the shape of the catalog above (30 courses, the track first, the weights, at least two courses per topic). [`tests/test_recommendations_seed.py`](../tests/test_recommendations_seed.py) runs the recommender on the real seed, including three cases that show what the weights do: a beginner sees a survey course second, a learner who lacks only `python.strings` gets the two weight 1.0 courses for it before the survey, and the `sql-design` goal ranks two focused courses above the survey.
