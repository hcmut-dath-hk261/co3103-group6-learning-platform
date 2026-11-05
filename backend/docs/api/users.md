# Endpoints: users and accounts

Owner: lead, platform and data. Written to the rules in [`../api-conventions.md`](../api-conventions.md), and meant as the model for the lists in #8 and #9.

## Available now

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `POST` | `/api/auth/register` | `public` | Body `RegisterIn` | 201 `TokenOut`, the new account is always a learner | 409 `email_taken`; 422 `validation_error`, also for a `goal_id` that does not exist |
| `POST` | `/api/auth/login` | `public` | Body `LoginIn` | 200 `TokenOut` | 401 `wrong_credentials`, the same answer for an unknown email and a wrong password; 403 `account_suspended`; 422 `validation_error` |
| `GET` | `/api/me` | `signed in` | Nothing | 200 `UserOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended` |
| `GET` | `/api/admin/users` | `admin` | Query: `page`, `page_size`, `q` (email or name contains), `role`, `status` | 200 `Page[UserOut]`, ordered by `id` | 401; 403 `account_suspended`, `forbidden_role`; 422 `validation_error` |
| `PATCH` | `/api/admin/users/{user_id}` | `admin` | Body `UserAdminUpdate` | 200 `UserOut`, and one row in `audit_logs` for each field that changed | 401; 403 `forbidden_role`, `cannot_change_self`; 404 `not_found`; 422 `validation_error` |
| `GET` | `/api/admin/content-reports` | `admin` | Query: `page`, `page_size`, `status` (`open`, `dismissed`, `actioned`), `target_type` (`thread`, `post`, `course`, `lesson`) | 200 `Page[ContentReportAdminOut]`, ordered by `-created_at`, `-id` | 401; 403 `account_suspended`, `forbidden_role`; 422 `validation_error` |
| `PATCH` | `/api/admin/content-reports/{report_id}` | `admin` | Body `ContentReportResolve` | 200 `ContentReportAdminOut`, one row in `audit_logs`, and one `report_resolved` notification to the reporter | 401; 403 `account_suspended`, `forbidden_role`; 404 `not_found`; 409 `report_already_resolved`; 422 `validation_error`, also for `status` `open` |
| `GET` | `/api/admin/audit-logs` | `admin` | Query: `page`, `page_size`, `actor_id`, `action`, `target_type`, `since`, `until` (times in ISO 8601; `since` is included, `until` is not) | 200 `Page[AuditLogOut]`, ordered by `-created_at`, `-id` | 401; 403 `account_suspended`, `forbidden_role`; 422 `validation_error` |

Learners file reports through `POST /api/content-reports`, listed in [`assessment.md`](assessment.md) with the notification routes.

There is no logout endpoint, see section 6 of the conventions. The registration form also needs the list of learning goals: `GET /api/goals`, public, listed in [`recommender.md`](recommender.md).

## Schemas

`UserOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `email` | string | no | Always lower case |
| `full_name` | string | no | |
| `role` | `learner`, `instructor` or `admin` | no | |
| `status` | `active` or `suspended` | no | |
| `goal_id` | integer | yes | The goal chosen at registration |
| `created_at` | time | no | UTC |

`Page[UserOut]`: `items` (list of `UserOut`), `total`, `page`, `page_size`, see section 8 of the conventions.

`RegisterIn`

| Field | Type | Null | Notes |
|---|---|---|---|
| `email` | string | no | Unique, compared without case, stored in lower case |
| `password` | string | no | 8 to 128 characters, stored only as a scrypt hash |
| `full_name` | string | no | 1 to 120 characters after trimming spaces |
| `goal_id` | integer | yes | Lets the recommender suggest a course before the first quiz |

A `role` field in the body is ignored, so nobody can register as an instructor or an administrator.

`LoginIn`: `email` and `password`, both strings. The email is compared without case.

`TokenOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `access_token` | string | no | A JWT valid for 24 hours, sent back as `Authorization: Bearer <access_token>` |
| `token_type` | string | no | Always `bearer` |
| `user` | `UserOut` | no | Saves the frontend a call to `/api/me` right after signing in |

`UserAdminUpdate`: `role` and `status`, both optional. Suspending an account sets `suspended_at` and stops its tokens at the next request; reactivating it clears `suspended_at`. An administrator cannot change their own role or status, so the last administrator cannot lock everyone out.

| Change | `audit_logs.action` | `audit_logs.details` |
|---|---|---|
| Status to `suspended` | `user.suspend` | `{}` |
| Status to `active` | `user.reactivate` | `{}` |
| Role | `user.change_role` | `{"from": "<old role>", "to": "<new role>"}` |

A field sent with the value it already has changes nothing and writes no audit row.

`ContentReportResolve`: `status`, either `actioned` or `dismissed`. Only an `open` report can be resolved, once.

| `status` | Effect on the target | `target_hidden` afterwards |
|---|---|---|
| `actioned` on a thread or a post | `is_hidden` becomes `true`; the row stays so the report and the log can still point at it | `true` |
| `actioned` on a published course | The course becomes `unpublished`, as `POST /api/courses/{course_id}/unpublish` would do | `true` |
| `actioned` on a lesson | Nothing, because lessons have no hidden state; the administrator edits or deletes the lesson through the authoring routes | `false` |
| `dismissed` | Nothing | Unchanged |

Every resolution writes one row:

| `audit_logs.action` | `target_type` | `target_id` | `audit_logs.details` |
|---|---|---|---|
| `report.resolve` | `content_report` | The report id | `{"status": "actioned", "target_type": "post", "target_id": 12, "hidden": true}` |

`ContentReportAdminOut`: every field of `ContentReportOut` in [`assessment.md`](assessment.md), plus:

| Field | Type | Null | Notes |
|---|---|---|---|
| `reporter_name` | string | no | `full_name` of the reporter |
| `target_excerpt` | string | no | Title of the thread, course or lesson, or the first 200 characters of the post; `""` when the target was deleted |
| `target_hidden` | boolean | no | A hidden thread or post, or a course that is not published. Always `false` for a lesson |

`AuditLogOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `actor_id` | integer | yes | Null when the actor's account was deleted |
| `actor_name` | string | yes | `full_name` of the actor, null with `actor_id` |
| `action` | string | no | `<object>.<verb>`, for example `user.suspend`, `course.unpublish`, `report.resolve` |
| `target_type` | string | no | For example `user`, `course`, `content_report` |
| `target_id` | integer | yes | |
| `details` | object | no | Depends on `action`, see the tables above; `{}` when there is nothing to add |
| `created_at` | time | no | UTC |

The audit log is append only: no route edits or deletes a row.
