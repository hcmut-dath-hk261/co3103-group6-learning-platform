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
| `kind` | `QuestionKind` | no | Enum: `single_choice` or `multiple_choice` |
| `prompt` | string | no | |
| `points` | decimal | no | |
| `options` | list of `OptionCreate` | no | |
| `topic_ids` | list of integers | no | |

`OptionCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `position` | integer | no | |
| `text` | string | no | |
| `is_correct` | boolean | no | |

`OptionOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `position` | integer | no | |
| `text` | string | no | |
| `is_correct` | N/A | N/A | Removed for security. Learners cannot see the correct answer. |

`QuestionOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `assessment_id` | integer | no | |
| `position` | integer | no | |
| `kind` | `QuestionKind` | no | Enum: `single_choice` or `multiple_choice` |
| `prompt` | string | no | |
| `points` | decimal | no | |
| `explanation` | string | no | |
| `options` | list of `OptionOut` | no | Safe list without `is_correct` |
| `topic_ids` | list of integers | no | |

`AssessmentCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `course_id` | integer | no | |
| `chapter_id` | integer | yes | Null nghĩa là bài của cả khoá |
| `kind` | `AssessmentKind` | no | Enum: `quiz` or `assignment` |
| `title` | string | no | |
| `instructions` | string | no | |
| `due_at` | time | yes | UTC |
| `max_attempts` | integer | yes | |
| `is_published` | boolean | no | |

`AssessmentOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `course_id` | integer | no | |
| `chapter_id` | integer | yes | |
| `kind` | `AssessmentKind` | no | Enum: `quiz` or `assignment` |
| `title` | string | no | |
| `instructions` | string | no | |
| `due_at` | time | yes | UTC |
| `max_attempts` | integer | yes | |
| `is_published` | boolean | no | |
| `created_at` | time | no | UTC |
| `updated_at` | time | no | UTC |

`AttemptGradeIn`

| Field | Type | Null | Notes |
|---|---|---|---|
| `score` | decimal | no | |
| `feedback` | string | yes | |

`AttemptOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `assessment_id` | integer | no | |
| `user_id` | integer | no | |
| `status` | `AttemptStatus` | no | Enum: `in_progress`, `submitted`, `graded` |
| `started_at` | time | no | UTC |
| `submitted_at` | time | yes | UTC |
| `score` | decimal | yes | |
| `max_score` | decimal | yes | |
| `file_key` | string | yes | Dùng cho assignment |
| `feedback` | string | yes | |
| `graded_by_id` | integer | yes | |
| `graded_at` | time | yes | UTC |

`AttemptUpdate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `file_key` | string | yes | Khoá lưu trữ file nếu là assignment |
| `answer_ids` | list of integers | yes | Danh sách id của các `QuestionOption` học viên chọn (lưu nháp) |

`ThreadCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `lesson_id` | integer | no | |
| `title` | string | no | |
| `body` | string | no | |

`ThreadOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `lesson_id` | integer | no | |
| `author_id` | integer | no | |
| `title` | string | no | |
| `body` | string | no | |
| `is_hidden` | boolean | no | |
| `created_at` | time | no | UTC |
| `updated_at` | time | no | UTC |

`NotificationOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `user_id` | integer | no | |
| `kind` | `NotificationKind` | no | Enum: `new_content`, `deadline`, `result`, `reply`, `report_resolved` |
| `title` | string | no | |
| `body` | string | no | |
| `link` | string | yes | |
| `read_at` | time | yes | UTC |
| `created_at` | time | no | UTC |

`ContentReportCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `target_type` | `ReportTarget` | no | Enum: `thread`, `post`, `course`, `lesson` |
| `target_id` | integer | no | |
| `reason` | string | no | |

`ContentReportOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `reporter_id` | integer | no | |
| `target_type` | `ReportTarget` | no | Enum: `thread`, `post`, `course`, `lesson` |
| `target_id` | integer | no | |
| `reason` | string | no | |
| `status` | `ReportStatus` | no | Enum: `open`, `dismissed`, `actioned` |
| `resolved_by_id` | integer | yes | |
| `resolved_at` | time | yes | UTC |
| `created_at` | time | no | UTC |