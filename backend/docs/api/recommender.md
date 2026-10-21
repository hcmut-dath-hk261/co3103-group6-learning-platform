# Endpoints: recommender

Owner: recommender. Written to the rules in [`../api-conventions.md`](../api-conventions.md). The goal list came first, with #14, because the registration form needs it before the learner has a token.

## Available now

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `GET` | `/api/goals` | `public` | Nothing | 200 list of `GoalOut`, ordered by `id` | None |

The list is not paginated, see section 8 of the conventions: the team seeds the goals and learners never add to them, so it stays at a handful of items. Until `python -m app.seed` runs, the `goals` table is empty and the answer is `[]`, on staging too; see [seed.md](../seed.md).

Example answer:

```json
[
  {"id": 1, "slug": "python-basics", "title": "Learn Python from scratch", "description": ""},
  {"id": 2, "slug": "python-intermediate", "title": "Write real Python programs", "description": ""}
]
```

The registration form shows `title`, and `description` under it when that is not empty, then sends the chosen `id` as `goal_id` in `POST /api/auth/register`, see [`users.md`](users.md). Ids come from the database, so the frontend reads them from this list instead of fixing them in code.

## Schemas

`GoalOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | The value to send as `goal_id` |
| `slug` | string | no | Unique, stable across databases, for example `python-basics` |
| `title` | string | no | Shown to the learner |
| `description` | string | no | Empty string when the goal has none; `backend/seed/goals.csv` has no description column yet |
