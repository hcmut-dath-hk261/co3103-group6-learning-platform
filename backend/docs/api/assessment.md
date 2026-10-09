# Endpoints: assessment and interaction

Owner: backend assessment and interaction. Written to the rules in `../api-conventions.md`.

## Assessments & Attempts

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `POST` | `/api/courses/{course_id}/assessments` | `instructor, admin` | Body `AssessmentCreate` | 201 `AssessmentOut` | 401; 403 `forbidden_role`, `not_course_owner`; 404 `not_found`; 422 `validation_error` |
| `POST` | `/api/assessments/{assessment_id}/questions` | `instructor, admin` | Body `QuestionCreate` | 201 `QuestionOut` | 401; 403 `not_course_owner`; 404; 422 |
| `GET` | `/api/assessments/{assessment_id}/attempts` | `signed in` | Query: `page`, `page_size` | 200 `Page[AttemptOut]` | 401; 403; 404 |
| `POST` | `/api/assessments/{assessment_id}/attempts` | `signed in` | Nothing | 201 `AttemptOut` | 401; 403; 404; 409 `already_in_progress`, `deadline_passed` |
| `PATCH` | `/api/attempts/{attempt_id}` | `signed in` | Body `AttemptUpdate` (Lưu nháp câu trả lời/file) | 200 `AttemptOut` | 401; 403 `not_attempt_owner`; 404; 409 `already_submitted`; 422 |
| `POST` | `/api/attempts/{attempt_id}/submit` | `signed in` | Nothing | 200 `AttemptOut` | 401; 403 `not_attempt_owner`; 404; 409 `already_submitted` |
| `POST` | `/api/attempts/{attempt_id}/grade` | `instructor, admin` | Body `AttemptGradeIn` (Dành cho assignment) | 200 `AttemptOut` | 401; 403 `not_course_owner`; 404; 422 |

## Interaction

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `GET` | `/api/lessons/{lesson_id}/threads` | `signed in` | Query: `page`, `page_size` | 200 `Page[ThreadOut]` | 401; 403; 404 |
| `POST` | `/api/lessons/{lesson_id}/threads` | `signed in` | Body `ThreadCreate` | 201 `ThreadOut` | 401; 403; 404; 422 |
| `GET` | `/api/me/notifications` | `signed in` | Query: `page`, `page_size` | 200 `Page[NotificationOut]` | 401; 403 `account_suspended` |
| `POST` | `/api/content-reports` | `signed in` | Body `ContentReportCreate` | 201 `ContentReportOut` | 401; 403; 404; 422 |

## Schemas

`QuestionCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `position` | integer | no | |
| `kind` | `single_choice`, `multiple_choice` | no | |
| `prompt` | string | no | |
| `points` | decimal | no | |
| `options` | list of `OptionCreate` | no | |
| `topic_ids` | list of integers | no | |

`AttemptGradeIn`
| Field | Type | Null | Notes |
|---|---|---|---|
| `score` | decimal | no | |
| `feedback` | string | yes | |