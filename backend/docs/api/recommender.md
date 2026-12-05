# Endpoints: recommender

Owner: recommender. Written to the rules in [`../api-conventions.md`](../api-conventions.md). The goal list came first, with #14, because the registration form needs it before the learner has a token.

## Available now

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `GET` | `/api/goals` | `public` | Nothing | 200 list of `GoalOut`, ordered by `id` | None |
| `POST` | `/api/me/recommendations` | `learner` | Nothing | 201 `RecommendationBatchOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role` |
| `GET` | `/api/me/mastery` | `learner` | Nothing | 200 list of `TopicMasteryOut`, weakest first | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role` |

The list is not paginated, see section 8 of the conventions: the team seeds the goals and learners never add to them, so it stays at a handful of items. Until `python -m app.seed` runs, the `goals` table is empty and the answer is `[]`, on staging too; see [seed.md](../seed.md).

Example answer:

```json
[
  {"id": 1, "slug": "python-basics", "title": "Learn Python from scratch", "description": ""},
  {"id": 2, "slug": "python-intermediate", "title": "Write real Python programs", "description": ""}
]
```

The registration form shows `title`, and `description` under it when that is not empty, then sends the chosen `id` as `goal_id` in `POST /api/auth/register`, see [`users.md`](users.md). Ids come from the database, so the frontend reads them from this list instead of fixing them in code.

## Personalized recommendations (v0)

`POST /api/me/recommendations` asks for a fresh set of three courses for the signed-in learner. It is a `POST` because every call writes rows to `recommendations` (one per course, all with the same `batch_id`, `algorithm = personalized`, `context = dashboard`); the dashboard panel calls it when it opens. There is no request body: who is asking comes from the token, and the goal from the learner's `goal_id`.

A learner with a goal always gets exactly three courses, as long as at least three `published` courses exist that the learner has not enrolled in. A new learner with no quiz result is no exception.

How the three courses are chosen (formula v0, the target values and the penalty are fixed in week 45):

1. Candidates are `published` courses with no `enrolments` row for the learner. A row with status `left` still counts as enrolled, so a course the learner left is not offered again.
2. Every candidate falls in one of four tiers, and a lower tier always comes before a higher one:
   - **Tier 1, goal courses.** The course teaches a topic of the learner's goal (`goal_topics`) with a gap. The gap is `max(0, target_mastery - mastery)`, and the score is the sum of `weight * gap`. A `requires` topic with `topic_mastery.mastery` below 0.5 no longer drops the course: its score is multiplied by 0.5 for each such topic. A topic with no mastery row counts as 0.
   - **Tier 2, foundation courses.** The course is not in tier 1 and teaches a `requires` topic (mastery below 0.5) of a tier 1 course. Its score is the score of the best tier 1 course it prepares for.
   - **Tier 3, next steps.** The course is not in tier 1 or 2 and has a `requires` topic that is in the goal. Its score is the sum of the gaps of those topics.
   - **Tier 4, everything else.** Score 0.
3. Inside a tier the higher score wins, ties broken by lower course `id`. The first three courses in that order win, and `rank` is 1 to 3.
4. `reason_topic` depends on the tier. Tier 1: the topic with the largest `weight * gap`. Tier 2: the `requires` topic the course teaches, and the reason names the tier 1 course it prepares for ("Learn X first to be ready for course Y"). Tier 3: the `requires` topic that is in the goal, with the largest gap. Tier 4: the topic of the course with the lowest topic `id`.
5. `reason` is one sentence that names `reason_topic`. Every course gets a `recommendations` row with its `rank`, `score`, `reason` and `reason_topic_id`.

Fewer than three courses come back only when fewer than three candidates exist (or a tier 4 course teaches no topic at all). A learner with no goal gets `items: []` and nothing is written; recommending for a learner who skipped goal selection belongs to weeks 45 to 47. An empty batch still carries a fresh `batch_id` that matches no rows.

Example answer (201):

```json
{
  "batch_id": "5b0c7d3e-1f4a-4c52-9a8e-2d7f0e6b9c11",
  "items": [
    {
      "rank": 1,
      "course_id": 7,
      "title": "SQL joins in depth",
      "score": 0.62,
      "reason": "Recommended because you are still building SQL joins (mastery 0.20, your goal needs 0.80).",
      "reason_topic": {"id": 12, "slug": "sql-joins", "name": "SQL joins"}
    }
  ]
}
```

## Baseline logging

Every call of `POST /api/me/recommendations` that finds a goal also writes the top 3 of the two baselines into `recommendations`, with the same `batch_id`, `context = dashboard` and the same learner state as the personalized rows. The baselines are computed for comparison only: they are never in the response and never shown to the learner.

| `algorithm` | Courses | `score` | `reason_topic_id` |
|---|---|---|---|
| `personalized` | Formula above | Tier score | The topic named in `reason` |
| `most_enrolled` | Published courses the learner has no `enrolments` row for, most enrolments first, ties by lower `id` | Number of enrolments | `null` |
| `track_order` | Same candidates in a fixed track: course level (`beginner`, `intermediate`, `advanced`), then lower `id` | `null` | `null` |

The baselines do not look at topics, so `score` (for `track_order`) and `reason_topic_id` are nullable columns (migration `0002`). Reasons the learner sees always come from the personalized rows.

When a learner enrols in a course, `enrolled_at` is filled on every row of that course in the latest batch, baseline rows included, so follow-through can be measured per `algorithm` on the same batch. Rows of older batches stay empty.

## Learner mastery

A topic the learner has never answered a question on has no row and is not listed; the recommender treats it as mastery 0.

`GET /api/me/mastery` returns the signed-in learner's current mastery of every topic with at least one graded quiz answer, from `topic_mastery`. The list is sorted by `mastery` ascending (ties by topic `id`), so the weakest topics come first and the UI can take the first N. A learner with no quiz result gets `[]`. It is not paginated: it holds at most one item per seeded topic.

Example answer:

```json
[
  {"topic": {"id": 12, "slug": "sql-joins", "name": "SQL joins"}, "mastery": 0.2, "answered_count": 5, "correct_count": 1},
  {"topic": {"id": 3, "slug": "python-loops", "name": "Loops"}, "mastery": 0.75, "answered_count": 8, "correct_count": 6}
]
```

## Schemas

`RecommendationBatchOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `batch_id` | string (UUID) | no | Shared by every row written by this call |
| `items` | list of `RecommendationOut` | no | Three when a goal is set and three candidates exist, otherwise fewer; ordered by `rank` |

`RecommendationOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `rank` | integer | no | 1 is the best |
| `course_id` | integer | no | |
| `title` | string | no | Course title |
| `score` | number | no | Score inside the course's tier, rounded to 5 decimals. Tier 1: sum of weight times gap, halved for each unmet prerequisite; tier 4: 0 |
| `reason` | string | no | One sentence that names `reason_topic` |
| `reason_topic` | `TopicRef` | no | The topic the reason is about |

`TopicRef`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `slug` | string | no | |
| `name` | string | no | |

`GoalOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | The value to send as `goal_id` |
| `slug` | string | no | Unique, stable across databases, for example `python-basics` |
| `title` | string | no | Shown to the learner |
| `description` | string | no | Empty string when the goal has none; `backend/seed/goals.csv` has no description column yet |

`TopicMasteryOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `topic` | `TopicRef` | no | |
| `mastery` | number | no | From 0 to 1, see `app/recommender/mastery.py` |
| `answered_count` | integer | no | Graded answers on this topic so far |
| `correct_count` | integer | no | How many of them were correct |
