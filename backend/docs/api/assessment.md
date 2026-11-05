# Endpoints: assessment and interaction

Owner: backend assessment and interaction. Written to the rules in [`../api-conventions.md`](../api-conventions.md).

## Assessments & Attempts

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `GET` | `/api/courses/{course_id}/assessments` | `signed in` | Nothing | 200 list of `AssessmentOut`, ordered by `id` (learners see published assessments only; course owner instructor and admin see all) | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 404 `course_not_found` |
| `POST` | `/api/courses/{course_id}/assessments` | `instructor (owner), admin` | Body `AssessmentCreate` | 201 `AssessmentOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `course_not_found`, `chapter_not_found`; 422 `validation_error` |
| `GET` | `/api/assessments/{assessment_id}` | `signed in` | Nothing | 200 `AssessmentDetailOut` (questions use `QuestionOut` for learners and `QuestionInstructorOut` for the course owner instructor or admin) | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 404 `not_found` (also returned to learners when `is_published` is `false`) |
| `PATCH` | `/api/assessments/{assessment_id}` | `instructor (owner), admin` | Body `AssessmentUpdate` | 200 `AssessmentOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`, `chapter_not_found`; 422 `validation_error` |
| `POST` | `/api/assessments/{assessment_id}/questions` | `instructor (owner), admin` | Body `QuestionCreate` | 201 `QuestionInstructorOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`, `topic_not_found`; 409 `position_taken`; 422 `validation_error`, `no_correct_option` |
| `PATCH` | `/api/questions/{question_id}` | `instructor (owner), admin` | Body `QuestionUpdate` | 200 `QuestionInstructorOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`, `topic_not_found`; 409 `position_taken`, `assessment_has_attempts`; 422 `validation_error`, `no_correct_option` |
| `DELETE` | `/api/questions/{question_id}` | `instructor (owner), admin` | Nothing | 204 Nothing | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `assessment_has_attempts` |
| `GET` | `/api/assessments/{assessment_id}/attempts` | `learner (enrolled), instructor (owner), admin` | Query: `page`, `page_size` | 200 `Page[AttemptOut]`, ordered by `id` (learners see only their own attempts; the course owner instructor and admin see all attempts) | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_enrolled`, `not_course_owner`; 404 `not_found`; 422 `validation_error` |
| `GET` | `/api/me/attempts` | `signed in` | Query: `page`, `page_size`, `course_id`, `status` (`in_progress`, `submitted`, `graded`) | 200 `Page[MyAttemptOut]`, ordered by `-started_at`, `-id` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 422 `validation_error` |
| `POST` | `/api/assessments/{assessment_id}/attempts` | `learner (enrolled)` | Nothing | 201 `AttemptOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_enrolled`; 404 `not_found` (also returned if unpublished); 409 `already_in_progress`, `deadline_passed`, `max_attempts_reached` |
| `GET` | `/api/attempts/{attempt_id}` | `learner (attempt owner), instructor (owner), admin` | Nothing | 200 `AttemptDetailOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_attempt_owner`, `not_course_owner`; 404 `not_found` |
| `PATCH` | `/api/attempts/{attempt_id}` | `learner (attempt owner)` | Body `AttemptUpdate` | 200 `AttemptDetailOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_attempt_owner`; 404 `not_found`; 409 `attempt_not_in_progress`, `deadline_passed`; 422 `validation_error`, `invalid_option_for_assessment` |
| `POST` | `/api/attempts/{attempt_id}/submit` | `learner (attempt owner)` | Nothing | 200 `AttemptDetailOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_attempt_owner`; 404 `not_found`; 409 `attempt_not_in_progress`, `deadline_passed` |
| `POST` | `/api/attempts/{attempt_id}/grade` | `instructor (owner), admin` | Body `AttemptGradeIn` | 200 `AttemptDetailOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `attempt_not_submitted`; 422 `validation_error` |


### Quiz rules

1. **Grading:** submitting a quiz grades it at once, so the attempt goes from `in_progress` straight to `graded`. A question is correct when the set of selected options equals the set of correct options, and then earns its full `points`; any other selection, including a partial one on a `multiple_choice` question, earns 0. A question with nothing selected counts as wrong. `max_score` is the sum of `points` of every question, and `attempt_answers` gets one row per question.
2. **Mastery:** in the same transaction as the grading, every graded question adds one answer per topic in `question_topics` to `topic_mastery`, using `update_topic_mastery` in `app/recommender/mastery.py`. Every graded attempt counts, not only the first.
3. **Attempts:** a learner may start an attempt only with an `active` or `completed` enrolment. One attempt may be `in_progress` at a time, every attempt is kept, and `max_attempts` counts all of them. `PATCH /api/attempts/{attempt_id}` replaces all saved selections of the attempt. `answers` in `AttemptDetailOut` lists every question of the assessment, with `selected_option_ids` empty when nothing is chosen.
4. **Editing questions:** once any learner has started an attempt, the questions of that assessment can no longer be edited or deleted (`409 assessment_has_attempts`), because replacing options would erase the selections stored in earlier attempts. The assessment itself (title, deadline, `is_published`) can still be edited.
5. **Not built yet:** `POST /api/attempts/{attempt_id}/grade` for assignments and the thread routes below. Submitting an `assignment` only sets `status` to `submitted`.

## Interaction

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `GET` | `/api/lessons/{lesson_id}/threads` | `learner (enrolled), instructor (owner), admin` | Query: `page`, `page_size` | 200 `Page[ThreadOut]`, ordered by `id` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `not_enrolled`, `not_course_owner`; 404 `not_found`; 422 `validation_error` |
| `POST` | `/api/lessons/{lesson_id}/threads` | `learner (enrolled), instructor (owner), admin` | Body `ThreadCreate` | 201 `ThreadOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `not_enrolled`, `not_course_owner`; 404 `not_found`; 422 `validation_error` |
| `GET` | `/api/me/notifications` | `signed in` | Query: `page`, `page_size`, `unread` (`true` or `false`) | 200 `Page[NotificationOut]`, ordered by `-created_at`, `-id`. Creates the missing `deadline` notifications first, see the notification rules | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 422 `validation_error` |
| `POST` | `/api/notifications/{notification_id}/read` | `signed in` (owner) | Nothing | 200 `NotificationOut`. A notification that is already read keeps its first `read_at` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 404 `not_found`, also for another user's notification |
| `POST` | `/api/content-reports` | `signed in` | Body `ContentReportCreate` | 201 `ContentReportOut` with `status` `open` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 404 `not_found` when the target does not exist; 409 `already_reported` when the caller already has an open report on the same target; 422 `validation_error` |

Administrators list and resolve reports through `/api/admin/content-reports`, listed in [`users.md`](users.md) with the other administrator routes.

### Notification rules

1. **Who writes them:** any route calls `notify` or `notify_many` from [`app/notifications.py`](../../app/notifications.py) before its own `session.commit()`. The helper only adds rows, so the notification and the action that caused it are saved or rolled back together. `title` is cut to 200 characters, `body` defaults to `""`, and `link` is an in-app path or `null`.

   ```python
   from app.models.interaction import NotificationKind
   from app.notifications import notify

   notify(
       session,
       user_id=thread.author_id,
       kind=NotificationKind.REPLY,
       title="New reply to your question",
       body=thread.title,
       link=f"/courses/{course_id}/lessons/{thread.lesson_id}",
   )
   session.commit()
   ```

2. **Kinds and who sends them:**

   | `kind` | Sent when | Sent by | `link` |
   |---|---|---|---|
   | `new_content` | An instructor adds a lesson to a published course | `POST /api/chapters/{chapter_id}/lessons`, to every learner whose enrolment is `active` or `completed` | `/courses/{course_id}/lessons/{lesson_id}` |
   | `deadline` | A published quiz or assignment of a published course is due within 48 hours and the learner has no `submitted` or `graded` attempt on it | `GET /api/me/notifications`, at most once per learner and assessment | `/courses/{course_id}/quiz/{assessment_id}` or `/courses/{course_id}/assignments/{assessment_id}` |
   | `reply` | Someone answers a thread | The posts route of #55 | Proposed: the lesson page of the thread |
   | `result` | An instructor grades an assignment | The grading route of #55 | Proposed: the assignment page |
   | `report_resolved` | An administrator resolves a report | `PATCH /api/admin/content-reports/{report_id}`, to the reporter | `null` |

3. **No background job:** deadline notifications are created when the learner opens the list, because the stack has no scheduler and the brief does not need one. A learner who never opens the list in the 48 hours before a deadline gets no notification for it. The assignment path is a proposal for the screens of #65; the quiz path is the one the learner screens use today.
4. **Unread badge:** `GET /api/me/notifications?unread=true&page_size=1` and read `total`.

## Schemas

`AssessmentCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `chapter_id` | integer | yes | Null means a course-wide assessment |
| `kind` | `AssessmentKind` | no | Enum: `quiz` or `assignment` |
| `title` | string | no | 1 to 200 characters |
| `instructions` | string | no | Defaults to `""` |
| `due_at` | time | yes | UTC |
| `max_attempts` | integer | yes | Null means unlimited attempts |
| `is_published` | boolean | no | Defaults to `false` |

`AssessmentUpdate`: all fields of `AssessmentCreate` except `kind` (`chapter_id`, `title`, `instructions`, `due_at`, `max_attempts`, `is_published`), each optional.

`AssessmentOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `course_id` | integer | no | |
| `chapter_id` | integer | yes | Null means a course-wide assessment |
| `kind` | `AssessmentKind` | no | Enum: `quiz` or `assignment` |
| `title` | string | no | |
| `instructions` | string | no | |
| `due_at` | time | yes | UTC |
| `max_attempts` | integer | yes | |
| `is_published` | boolean | no | |
| `created_at` | time | no | UTC |
| `updated_at` | time | no | UTC |

`AssessmentDetailOut`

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
| `questions` | list of `QuestionOut` or `QuestionInstructorOut` | no | Ordered by `position`; returns `QuestionOut` to learners and `QuestionInstructorOut` to the course owner instructor or admin |
| `created_at` | time | no | UTC |
| `updated_at` | time | no | UTC |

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

Learners never receive `is_correct`. When the course owner instructor or an administrator reads or edits questions, the API returns `OptionInstructorOut`, which includes `is_correct`.

`OptionInstructorOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `position` | integer | no | |
| `text` | string | no | |
| `is_correct` | boolean | no | Only visible to the course owner instructor and admin |

`QuestionCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `position` | integer | no | Unique within the assessment |
| `kind` | `QuestionKind` | no | Enum: `single_choice` or `multiple_choice` |
| `prompt` | string | no | |
| `points` | decimal | no | Positive score value, defaults to `1.00` |
| `explanation` | string | no | Defaults to `""` |
| `options` | list of `OptionCreate` | no | At least two options with distinct `position` values. `single_choice` requires exactly one correct option; `multiple_choice` requires at least one correct option |
| `topic_ids` | list of integers | no | Topics linked in `question_topics` |

`QuestionUpdate`: `position`, `kind`, `prompt`, `points`, `explanation`, `options`, and `topic_ids`, each optional. When `options` or `topic_ids` is provided, it replaces the existing list for that question.

`QuestionOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `assessment_id` | integer | no | |
| `position` | integer | no | |
| `kind` | `QuestionKind` | no | Enum: `single_choice` or `multiple_choice` |
| `prompt` | string | no | |
| `points` | decimal | no | |
| `options` | list of `OptionOut` | no | Ordered by `position` |
| `topic_ids` | list of integers | no | |

Learners receive `QuestionOut` when viewing an assessment before submitting; it omits `explanation` so the solution is not leaked prior to submission.

`QuestionInstructorOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `assessment_id` | integer | no | |
| `position` | integer | no | |
| `kind` | `QuestionKind` | no | Enum: `single_choice` or `multiple_choice` |
| `prompt` | string | no | |
| `points` | decimal | no | |
| `explanation` | string | no | |
| `options` | list of `OptionInstructorOut` | no | Ordered by `position` |
| `topic_ids` | list of integers | no | |

`AttemptUpdate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `answer_ids` | list of integers | no | IDs of `QuestionOption` selected by the learner to save draft answers; returns 422 `invalid_option_for_assessment` if any option does not belong to this assessment |

`AttemptGradeIn`

| Field | Type | Null | Notes |
|---|---|---|---|
| `score` | decimal | no | Instructor grade for an assignment submission |
| `feedback` | string | yes | Optional instructor feedback |

`AttemptOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `assessment_id` | integer | no | |
| `user_id` | integer | no | |
| `status` | `AttemptStatus` | no | Enum: `in_progress`, `submitted`, or `graded` |
| `started_at` | time | no | UTC |
| `submitted_at` | time | yes | UTC |
| `score` | decimal | yes | |
| `max_score` | decimal | yes | |
| `file_key` | string | yes | Used for file submission assignments |
| `feedback` | string | yes | |
| `graded_by_id` | integer | yes | |
| `graded_at` | time | yes | UTC |

`MyAttemptOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `assessment_id` | integer | no | |
| `user_id` | integer | no | |
| `status` | `AttemptStatus` | no | Enum: `in_progress`, `submitted`, or `graded` |
| `started_at` | time | no | UTC |
| `submitted_at` | time | yes | UTC |
| `score` | decimal | yes | |
| `max_score` | decimal | yes | |
| `file_key` | string | yes | Used for file submission assignments |
| `feedback` | string | yes | |
| `graded_by_id` | integer | yes | |
| `graded_at` | time | yes | UTC |
| `assessment_title` | string | no | Title of the assessment |
| `assessment_kind` | `AssessmentKind` | no | Enum: `quiz` or `assignment` |
| `course_id` | integer | no | Course that owns the assessment |
| `course_title` | string | no | Title of the course |

`AttemptAnswerOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `question_id` | integer | no | |
| `selected_option_ids` | list of integers | no | Options chosen by the learner for this question |
| `is_correct` | boolean | yes | Null while `in_progress`, boolean once `graded` |
| `points_awarded` | decimal | yes | Null while `in_progress`, decimal once `graded` |
| `explanation` | string | yes | Null while `in_progress`, returned once submitted or graded |

`AttemptDetailOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `assessment_id` | integer | no | |
| `user_id` | integer | no | |
| `status` | `AttemptStatus` | no | Enum: `in_progress`, `submitted`, or `graded` |
| `started_at` | time | no | UTC |
| `submitted_at` | time | yes | UTC |
| `score` | decimal | yes | |
| `max_score` | decimal | yes | |
| `file_key` | string | yes | |
| `feedback` | string | yes | |
| `graded_by_id` | integer | yes | |
| `graded_at` | time | yes | UTC |
| `answers` | list of `AttemptAnswerOut` | no | Per-question breakdown ordered by question `position` |

`ThreadCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `title` | string | no | 1 to 200 characters |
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
| `link` | string | yes | In-app path, for example `/courses/12/lessons/40` |
| `read_at` | time | yes | UTC |
| `created_at` | time | no | UTC |

`ContentReportCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `target_type` | `ReportTarget` | no | Enum: `thread`, `post`, `course`, `lesson` |
| `target_id` | integer | no | Id in the table named by `target_type` |
| `reason` | string | no | 1 to 1000 characters after trimming spaces |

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