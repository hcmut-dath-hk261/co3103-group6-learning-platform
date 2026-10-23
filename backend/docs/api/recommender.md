# Endpoints: recommender

Owner: recommender. Written to the rules in [`../api-conventions.md`](../api-conventions.md). The goal list came first, with #14, because the registration form needs it before the learner has a token.

## Available now

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `GET` | `/api/goals` | `public` | Nothing | 200 list of `GoalOut`, ordered by `id` | None |
| `POST` | `/api/me/recommendations` | `learner` | Nothing | 201 `RecommendationBatchOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role` |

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

`POST /api/me/recommendations` asks for a fresh set of at most three courses for the signed-in learner. It is a `POST` because every call writes rows to `recommendations` (one per course, all with the same `batch_id`, `algorithm = personalized`, `context = dashboard`); the dashboard panel calls it when it opens. There is no request body: who is asking comes from the token, and the goal from the learner's `goal_id`.

How the three courses are chosen (formula v0, the target values are fixed in week 45):

1. Candidates are `published` courses with no `enrolments` row for the learner. A row with status `left` still counts as enrolled, so a course the learner left is not offered again.
2. A candidate is dropped when one of its `requires` topics has `topic_mastery.mastery` below 0.5. A topic with no mastery row counts as 0.
3. For each `teaches` topic of the candidate that is also in the learner's goal (`goal_topics`), the gap is `max(0, target_mastery - mastery)`. The score is the sum of `weight * gap`. A candidate with a score of 0 is dropped.
4. The three highest scores win, ties broken by lower course `id`. `rank` is 1 to 3.
5. `reason_topic` is the topic with the largest `weight * gap` of that course, and `reason` is one sentence naming it.

Fewer than three courses may qualify, so `items` holds between 0 and 3 entries. A learner with no goal gets `items: []` and nothing is written; recommending from the goal alone for a new learner belongs to weeks 45 to 47. An empty batch still carries a fresh `batch_id` that matches no rows.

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

## Schemas

`RecommendationBatchOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `batch_id` | string (UUID) | no | Shared by every row written by this call |
| `items` | list of `RecommendationOut` | no | Between 0 and 3, ordered by `rank` |

`RecommendationOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `rank` | integer | no | 1 is the best |
| `course_id` | integer | no | |
| `title` | string | no | Course title |
| `score` | number | no | Sum of weight times gap, rounded to 5 decimals |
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
