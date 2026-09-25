# Data model

Status: **draft for team review, week 39**. The proposal commits to freezing the data model at the end of week 40. Until then anything here can change; after that, changes go through a new Alembic migration and a pull request that the affected owners approve.

The source of truth is the code: SQLAlchemy models in [`app/models/`](../app/models/) and the migration in [`alembic/versions/`](../alembic/versions/). This page explains the shape and the decisions behind it. If the two disagree, the code wins and this page is out of date.

## Tables by owner

Each models file matches one area of the work split in the proposal, so each owner reviews one file.

| File | Tables | Owner |
|---|---|---|
| `users.py` | `users` | Lead, platform and data |
| `courses.py` | `courses`, `chapters`, `lessons`, `materials`, `enrolments`, `lesson_progress` | Backend, courses and enrolment |
| `assessment.py` | `assessments`, `questions`, `question_options`, `attempts`, `attempt_answers`, `answer_selections` | Backend, assessment and interaction |
| `interaction.py` | `threads`, `posts`, `notifications`, `content_reports` | Backend, assessment and interaction |
| `admin.py` | `audit_logs` | Lead, platform and data |
| `recommender.py` | `topics`, `course_topics`, `question_topics`, `goals`, `goal_topics`, `topic_mastery`, `recommendations` | Recommender |

## Core scope

```mermaid
erDiagram
    users ||--o{ courses : "teaches (instructor_id)"
    courses ||--|{ chapters : has
    chapters ||--|{ lessons : has
    lessons ||--o{ materials : has
    users ||--o{ enrolments : makes
    courses ||--o{ enrolments : receives
    enrolments ||--o{ lesson_progress : records
    lessons ||--o{ lesson_progress : "completed in"
    courses ||--o{ assessments : has
    chapters |o--o{ assessments : "ends with"
    assessments ||--|{ questions : has
    questions ||--|{ question_options : has
    assessments ||--o{ attempts : receives
    users ||--o{ attempts : makes
    attempts ||--o{ attempt_answers : contains
    attempt_answers ||--o{ answer_selections : picks
    question_options ||--o{ answer_selections : "picked in"
    lessons ||--o{ threads : has
    threads ||--o{ posts : has
    users ||--o{ notifications : receives
    users ||--o{ content_reports : files
    users |o--o{ audit_logs : "acts in"
```

## Advanced component

These are the four additions the proposal names: a topic entity, links from courses and questions to topics, a per learner record of how each topic is going, and a log of every recommendation with its reason and whether the learner acted on it. Goals are added so that a new learner can get a recommendation before taking any quiz.

```mermaid
erDiagram
    topics ||--o{ course_topics : ""
    courses ||--o{ course_topics : "teaches or requires"
    topics ||--o{ question_topics : ""
    questions ||--o{ question_topics : "tests"
    goals ||--|{ goal_topics : needs
    topics ||--o{ goal_topics : ""
    users }o--o| goals : "states at registration"
    users ||--o{ topic_mastery : has
    topics ||--o{ topic_mastery : ""
    users ||--o{ recommendations : receives
    courses ||--o{ recommendations : "recommended in"
    topics ||--o{ recommendations : "is the reason for"
```

How the recommender reads these tables:

| Step | Tables |
|---|---|
| What the learner wants | `users.goal_id`, then `goal_topics.target_mastery` per topic |
| Where the learner is | `topic_mastery.mastery` per topic, updated from `attempt_answers.is_correct` joined through `question_topics` |
| Gap | target minus current mastery, per topic |
| Candidates | published courses whose `course_topics` rows with role `requires` are all covered, and that `teach` at least one gap topic |
| Output | three rows in `recommendations` sharing one `batch_id`, each with `reason` and `reason_topic_id` |
| Did the learner act | `shown_at`, `clicked_at`, `enrolled_at` on the same row |

## Decisions worth reviewing

| Decision | Why | Alternative rejected |
|---|---|---|
| Enums are stored as `VARCHAR` with a `CHECK` constraint, not as PostgreSQL `ENUM` types | Adding a value later is a one line change to a constraint; altering a native enum inside a migration is awkward | Native `ENUM` |
| One `users` table with a `role` column | The brief needs three roles and no role has columns of its own yet | One table per role |
| Suspension is a `status` column checked by the API | The acceptance criteria require the API, not only the interface, to refuse a suspended account | Deleting or hiding the account |
| One `enrolments` row per learner and course, unique | Leaving and re-enrolling reuses the row, so progress is not lost and double enrolment is impossible at the database level | A new row per enrolment |
| `lesson_progress` stores completed lessons only; `enrolments.last_lesson_id` stores the resume position | Completion and "where was I" are different questions | A percentage column that drifts out of sync |
| Quizzes and file assignments share `assessments` and `attempts` | Attempt history, deadlines and grading are the same concept; `file_key`, `feedback` and `graded_by_id` are simply null for a quiz | Separate submission tables |
| Every attempt is kept | The brief asks for attempt history, and the recommender needs every graded answer | Keeping only the best score |
| Answers are graded per question in `attempt_answers.is_correct` | Mastery is updated per topic, and topics are attached to questions, not to whole quizzes | Storing only the total score |
| Only single and multiple choice questions | Quizzes must have fixed answers; running learner code is Direction 4 of the brief, not ours | Code execution, free text |
| Threads and posts are hidden, not deleted | Content reports and the audit log must still point at the original | Hard delete |
| `content_reports` points at its target by `target_type` and `target_id` without a foreign key | A report can target a thread, a post, a course or a lesson | Four nullable foreign keys |
| `audit_logs` is append only, with `details` as `JSONB` | Each action carries different details; the log must survive deletion of the actor, hence `ON DELETE SET NULL` | A column per action type |
| `topic_mastery` keeps raw counts next to the score | The mastery formula belongs to the recommender owner and will change; raw counts let us recompute it | Storing the score only |
| `recommendations` has an `algorithm` column and a `simulation` context | The same table logs the personalized recommender, both baselines and the simulated learners, so the evaluation is a query | Separate tables per experiment |
| Integer primary keys everywhere except `recommendations.batch_id` | Readable in seed data and in the evaluation | UUIDs everywhere |

## Open questions for the team

| Question | Who decides |
|---|---|
| Do courses need prerequisite **courses** as well as prerequisite **topics**? The proposal only says topics. | Backend courses, recommender |
| Should an instructor be able to co-own a course with another instructor? The model allows one `instructor_id`. | Frontend instructor, backend courses |
| Where are uploaded files stored: local disk in the container, or an object store? `attempts.file_key` works with either. | Lead |
| Is `topic_mastery` updated synchronously after grading, or by the nightly job the proposal mentions? | Recommender, backend assessment |
| Is a topic hierarchy needed, for example `python.loops` under `python`? The model has flat topics. | Recommender |

## Changing the model

Edit the model in `app/models/`, then generate a migration against a database that is already at `head` with `uv run alembic revision --autogenerate -m "<what changed>"`. The new file is formatted automatically. Read it before committing, because autogenerate misses renamed columns and never writes data migrations. Check that it runs both ways with `uv run alembic upgrade head`, `uv run alembic downgrade -1` and `upgrade head` again. CI runs `alembic check` and fails if a model changed without a matching migration.
