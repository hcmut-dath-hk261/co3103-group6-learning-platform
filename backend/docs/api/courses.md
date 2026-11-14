# Endpoints: courses, enrolment and progress

Owner: backend, courses and enrolment. Written to the rules in [`../api-conventions.md`](../api-conventions.md) and matched to the tables in [`../../app/models/courses.py`](../../app/models/courses.py) and [`../../app/models/recommender.py`](../../app/models/recommender.py).

## Catalogue and course detail

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `GET` | `/api/topics` | `public` | Nothing | 200 list of `TopicOut`, ordered by `id` | None |
| `GET` | `/api/courses` | `public` | Query: `page`, `page_size`, `q` (title or summary contains), `topic` (topic `slug` with role `teaches`), `level`, `sort` (`-published_at`, `title`, `-created_at`) | 200 `Page[CourseOut]`, default order `-published_at, id`, only `published` courses | 422 `validation_error` |
| `GET` | `/api/courses/{course_id}` | `public` | Nothing (optional `Authorization` header) | 200 `CourseDetailOut` | 401 `invalid_token` (only when a token is sent); 403 `account_suspended` (only when a token is sent); 404 `not_found`; 422 `validation_error` |

`GET /api/topics` is not paginated (see section 8 of the conventions): topics are seeded by the team and used by the catalogue filter, the course authoring form, and the quiz question editor.

`GET /api/courses` serves both the learner catalogue screen (area 2) and the candidate pool for the recommender (area 6), because every `CourseOut` carries its `teaches` and `requires` topic tags with weights.

`GET /api/courses/{course_id}` returns a `published` course to anyone. If the course is `draft` or `unpublished`, only its owning instructor (`course.instructor_id == user.id`) or an `admin` receives 200; everyone else receives `404 not_found` so that drafts remain invisible to learners (section 7 of the conventions). A request without a token is a guest. A token that is sent must be valid: a bad one is `401 invalid_token` and a suspended account is `403 account_suspended`, the same as on every other route, instead of being silently treated as a guest. A missing course and a hidden course give the identical `404`, so nobody can probe which drafts exist.

## Authoring and administration

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `GET` | `/api/me/courses` | `instructor, admin` | Query: `page`, `page_size`, `q`, `status`, `level`, `sort` (`-updated_at`, `-created_at`, `title`) | 200 `Page[CourseOut]`, courses where `instructor_id == user.id`, default order `-updated_at, id` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`; 422 `validation_error` |
| `GET` | `/api/admin/courses` | `admin` | Query: `page`, `page_size`, `q`, `status`, `level`, `instructor_id` | 200 `Page[CourseAdminOut]`, ordered by `id`, includes enrolment, completion and score statistics | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`; 422 `validation_error` |
| `POST` | `/api/courses` | `instructor, admin` | Body `CourseCreate` | 201 `CourseDetailOut` (`status` starts as `draft`, `instructor_id` set from token) | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`; 409 `slug_taken`; 422 `validation_error`, `unknown_topic` |
| `PATCH` | `/api/courses/{course_id}` | `instructor (owner), admin` | Body `CourseUpdate` | 200 `CourseDetailOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `slug_taken`; 422 `validation_error`, `unknown_topic`, `not_an_instructor` |
| `DELETE` | `/api/courses/{course_id}` | `instructor (owner), admin` | Nothing | 204 | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `course_has_enrolments` |
| `POST` | `/api/courses/{course_id}/publish` | `instructor (owner), admin` | Nothing | 200 `CourseDetailOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `already_published`, `empty_course` |
| `POST` | `/api/courses/{course_id}/unpublish` | `instructor (owner), admin` | Nothing | 200 `CourseDetailOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `not_published` |
| `POST` | `/api/courses/{course_id}/chapters` | `instructor (owner), admin` | Body `ChapterCreate` | 201 `ChapterOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `position_taken`; 422 `validation_error` |
| `PATCH` | `/api/chapters/{chapter_id}` | `instructor (owner), admin` | Body `ChapterUpdate` | 200 `ChapterOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `position_taken`; 422 `validation_error` |
| `DELETE` | `/api/chapters/{chapter_id}` | `instructor (owner), admin` | Nothing | 204 | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `course_has_enrolments` |
| `POST` | `/api/chapters/{chapter_id}/lessons` | `instructor (owner), admin` | Body `LessonCreate` | 201 `LessonDetailOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `position_taken`; 422 `validation_error` |
| `PATCH` | `/api/lessons/{lesson_id}` | `instructor (owner), admin` | Body `LessonUpdate` | 200 `LessonDetailOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `position_taken`; 422 `validation_error` |
| `DELETE` | `/api/lessons/{lesson_id}` | `instructor (owner), admin` | Nothing | 204 | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `course_has_enrolments` |
| `POST` | `/api/lessons/{lesson_id}/materials` | `instructor (owner), admin` | Body `MaterialCreate` | 201 `MaterialOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `position_taken`; 422 `validation_error`, `invalid_material_content` |
| `PATCH` | `/api/materials/{material_id}` | `instructor (owner), admin` | Body `MaterialUpdate` | 200 `MaterialOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `position_taken`; 422 `validation_error`, `invalid_material_content` |
| `DELETE` | `/api/materials/{material_id}` | `instructor (owner), admin` | Nothing | 204 | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `course_has_enrolments` |
| `POST` | `/api/lessons/{lesson_id}/materials/file` | `instructor (owner), admin` | `multipart/form-data`: `file`, `position`, `title` | 201 `MaterialOut` with `kind` `file` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `position_taken`; 413 `file_too_large`; 422 `validation_error`, `unsupported_file_type`, `empty_file` |
| `PUT` | `/api/materials/{material_id}/file` | `instructor (owner), admin` | `multipart/form-data`: `file` | 200 `MaterialOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`, `forbidden_role`, `not_course_owner`; 404 `not_found`; 409 `not_a_file_material`; 413 `file_too_large`; 422 `validation_error`, `unsupported_file_type`, `empty_file` |

### File materials

A material of kind `file` holds an uploaded file instead of a `body` or a `url`. It is created only by `POST /api/lessons/{lesson_id}/materials/file`; the JSON route answers `422 invalid_material_content` for `kind` `file`, and `PATCH` cannot turn a file material into another kind or the other way round. `PATCH` still changes its `title` and `position`. `PUT /api/materials/{material_id}/file` swaps the file and keeps the row, which is how an instructor fixes a file after learners have enrolled, since deleting is then refused. The old bytes are removed once the new file is saved.

Upload rules come from the storage module, [`app/storage.py`](../../app/storage.py), and apply to every upload route in the project. A file is at most 20 MB (`413 file_too_large`) and not empty (`422 empty_file`). Its extension, in any case, must be one of `.pdf`, `.txt`, `.md`, `.csv`, `.json`, `.docx`, `.pptx`, `.xlsx`, `.png`, `.jpg`, `.jpeg`, `.gif`, `.zip`, `.py`, `.ipynb`, `.java`, `.c`, `.cpp`, `.h`, `.js`, `.ts`, `.sql`, `.css`; anything else, a name without an extension included, is `422 unsupported_file_type`. HTML and SVG are refused because a browser runs their scripts; a web exercise goes in a `.zip`. The server keeps the original name, without folders or control characters and cut to 200 bytes, and returns it as `file_name`. Deleting a material, lesson or chapter also deletes its files.

Publishing requires at least one chapter containing at least one lesson with at least one material (`409 empty_course` otherwise). First publication sets `published_at` to the current UTC timestamp; republishing an `unpublished` course keeps the original `published_at` or sets it if null.

Deleting a course, or any chapter, lesson or material inside it, is only allowed when no learner has ever enrolled in the course (`409 course_has_enrolments`). The rows that record learner progress cascade from lessons, so a delete after enrolment would erase `lesson_progress`, reset `last_lesson_id` to `null` and leave `enrolments.status = "completed"` untouched with nothing to back it. Once a course has enrolments, the instructor or administrator hides it with `POST /api/courses/{course_id}/unpublish`, and fixes content with `PATCH` instead of deleting it.

Adding a chapter, lesson or material to a course that has enrolments is allowed. An enrolment that is already `completed` stays `completed`, because `completed_at` records a fact that happened; `total_lessons` and `completed_lesson_ids` in `EnrolmentOut` let the frontend show that new lessons exist. A learner who was `active` finishes the new lessons before the course completes.

`position` is unique inside its parent (`UNIQUE (course_id, position)` and the like in the data model). Swapping two chapters therefore takes three `PATCH` calls: move the first to a free position, move the second into the first's old position, then move the first into the second's old position. The same goes for lessons and materials. Moving a lesson to another chapter is not supported; delete and re-create it before the course has enrolments.

Changing `instructor_id` is for administrators only. The new owner must be an existing account with role `instructor` and status `active`; anything else is `422 not_an_instructor`, which also covers a suspended instructor.

`GET /api/admin/courses` returns every course in `id` order for the administrator reporting screen (#64, #66), with optional filters `q` (title or summary contains), `status`, `level` and `instructor_id`. Each row reports `enrolled_count` (`active` or `completed` enrolments; `left` is excluded), `completed_count` (`completed` enrolments), `completion_rate` (`completed_count / enrolled_count` rounded to 4 decimals, or `0.0` when `enrolled_count == 0`), and `average_score` (percentage from `0.0` to `100.0`, rounded to 2 decimals: for each learner with an `active` or `completed` enrolment and each assessment of the course, takes the learner's highest percentage `score * 100 / max_score` across `graded` attempts with `max_score > 0`, then averages those percentages across the course; graded assignment attempts without `max_score` are excluded, and `average_score` is `null` when no qualifying graded attempt exists).

Administrative actions on courses write one row to `audit_logs` (`target_type = "course"`, `target_id = course.id`):

| Change | `audit_logs.action` | `audit_logs.details` |
|---|---|---|
| Administrator unpublishes a course | `course.unpublish` | `{}` |
| Administrator changes `instructor_id` via `PATCH /api/courses/{course_id}` | `course.reassign` | `{"from": <old_instructor_id>, "to": <new_instructor_id>}` |
| Administrator deletes a course | `course.delete` | `{"slug": "<slug>", "title": "<title>"}`, kept here because the course row is gone |

## Enrolment, lesson player and progress

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `GET` | `/api/me/enrolments` | `signed in` | Query: `page`, `page_size`, `status` (`active`, `completed`, `left`) | 200 `Page[EnrolmentOut]`, ordered by `-enrolled_at, id` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 422 `validation_error` |
| `GET` | `/api/courses/{course_id}/enrolment` | `signed in` | Nothing | 200 `EnrolmentOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 404 `not_found` (course does not exist); 409 `not_enrolled` |
| `POST` | `/api/courses/{course_id}/enrol` | `signed in` | Nothing | 200 `EnrolmentOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 404 `not_found` (course missing or not `published`); 409 `already_enrolled` |
| `POST` | `/api/courses/{course_id}/leave` | `signed in` | Nothing | 200 `EnrolmentOut` (`status` becomes `left`) | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 404 `not_found`; 409 `not_enrolled`, `course_already_completed` |
| `PATCH` | `/api/courses/{course_id}/enrolment` | `signed in` | Body `EnrolmentUpdate` | 200 `EnrolmentOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 404 `not_found`; 409 `not_enrolled`; 422 `validation_error`, `lesson_not_in_course` |
| `GET` | `/api/lessons/{lesson_id}` | `signed in` | Nothing | 200 `LessonDetailOut`, read only | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 404 `not_found`; 409 `not_enrolled` |
| `GET` | `/api/materials/{material_id}/file` | `signed in` | Nothing | 200, the file bytes with `Content-Disposition: attachment` and the original name | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 404 `not_found` (no such material, a hidden course, or a material that is not a file); 409 `not_enrolled` |
| `POST` | `/api/lessons/{lesson_id}/complete` | `signed in` | Nothing | 200 `EnrolmentOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended`; 404 `not_found`; 409 `not_enrolled` |

### Enrolment and lesson order rules

1. **Single enrolment row per learner and course:** `enrolments` has a unique constraint on `(user_id, course_id)`. Calling `POST /api/courses/{course_id}/enrol` for the first time inserts a row with `status = "active"`, `enrolled_at = now()`, and `last_lesson_id` pointing at the first lesson of the course (ordered by `chapter.position, lesson.position`, or `null` if none). Calling `POST /api/courses/{course_id}/leave` sets `status = "left"` while keeping all `lesson_progress` rows. Calling `enrol` again after leaving sets `status` back to `"active"` (or `"completed"` if every lesson in the course is already completed) and keeps the saved progress and `last_lesson_id`. Calling `enrol` when `status` is already `"active"` or `"completed"` returns `409 already_enrolled`.
2. **Ordered content, not locked content:** the brief asks for "content in order" (section 4.3). The API reads that as content that is arranged in order, not content that is locked until the previous lesson is done, because the proposal has no such rule. Lessons are ordered by `(chapter.position, lesson.position)`; `LessonDetailOut` carries `prev_lesson_id` and `next_lesson_id` for the previous and next buttons, and the syllabus in `CourseDetailOut` is listed in the same order. A learner whose enrolment is `active` or `completed` may open any lesson of the course and mark any lesson complete, in any order. Anyone not enrolled gets `409 not_enrolled` on the lesson routes and on file downloads, including a learner whose enrolment is `left`. The owning instructor and any administrator may read any lesson without enrolling, to preview it.
3. **Resume position (`last_lesson_id`):** exactly two things write this column. `enrol` sets it to the first lesson, and `PATCH /api/courses/{course_id}/enrolment` sets it to the lesson in the body, which must belong to the course (`422 lesson_not_in_course` otherwise). The frontend calls the `PATCH` when the learner opens a lesson. `GET /api/lessons/{lesson_id}` never writes, so a preview by an instructor or a browser prefetch cannot move a learner's place. `POST /api/lessons/{lesson_id}/complete` does not move it either.
4. **Completing a lesson:** `POST /api/lessons/{lesson_id}/complete` records `(enrolment_id, lesson_id)` in `lesson_progress`, and does nothing if the row exists, so calling it twice is safe.
5. **Course completion:** when that call leaves every lesson of the course present in `lesson_progress`, the API sets `enrolments.status = "completed"` and `enrolments.completed_at = now()` in the same transaction. The frontend uses `status == "completed"` on the returned `EnrolmentOut` to open the course completion screen and request post-course recommendations.

## Schemas

`TopicOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `slug` | string | no | Unique, dotted identifier such as `python.loops` |
| `name` | string | no | Human-readable label |
| `description` | string | no | Empty string when none |

`CourseTopicIn`

| Field | Type | Null | Notes |
|---|---|---|---|
| `topic_id` | integer | no | Must reference an existing row in `topics` |
| `role` | `teaches` or `requires` | no | `requires` marks a prerequisite topic; `teaches` marks a topic covered by the course |
| `weight` | float | no | Default `1.0`, between `0.0` (exclusive) and `1.0` (inclusive) |

`CourseTopicOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `topic_id` | integer | no | |
| `slug` | string | no | From `topics.slug` |
| `name` | string | no | From `topics.name` |
| `role` | `teaches` or `requires` | no | |
| `weight` | float | no | |

`CourseOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `slug` | string | no | Unique URL-friendly identifier, max 120 characters |
| `title` | string | no | Max 200 characters |
| `summary` | string | no | Empty string when none |
| `level` | `beginner`, `intermediate` or `advanced` | no | |
| `status` | `draft`, `published` or `unpublished` | no | Always `published` in the public catalogue |
| `instructor_id` | integer | no | |
| `instructor_name` | string | no | `users.full_name` of the instructor, for course cards |
| `published_at` | time | yes | UTC; `null` while `draft` |
| `created_at` | time | no | UTC |
| `updated_at` | time | no | UTC |
| `topics` | list of `CourseTopicOut` | no | Ordered by `role`, then `topic_id`; `[]` when none |

`CourseSummaryOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `slug` | string | no | |
| `title` | string | no | |
| `level` | `beginner`, `intermediate` or `advanced` | no | |
| `topic_slugs` | list of strings | no | The `requires` topics of the course being viewed that this course teaches, so the page can say which prerequisite each listed course covers |

`CourseDetailOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `slug` | string | no | |
| `title` | string | no | |
| `summary` | string | no | |
| `level` | `beginner`, `intermediate` or `advanced` | no | |
| `status` | `draft`, `published` or `unpublished` | no | |
| `instructor_id` | integer | no | |
| `instructor_name` | string | no | |
| `published_at` | time | yes | UTC |
| `created_at` | time | no | UTC |
| `updated_at` | time | no | UTC |
| `topics` | list of `CourseTopicOut` | no | Both `teaches` and `requires` tags |
| `prerequisite_courses` | list of `CourseSummaryOut` | no | Published courses that teach at least one of this course's `requires` topics |
| `chapters` | list of `ChapterOut` | no | Ordered by `position` |

`CourseAdminOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `slug` | string | no | |
| `title` | string | no | |
| `level` | `beginner`, `intermediate` or `advanced` | no | |
| `status` | `draft`, `published` or `unpublished` | no | |
| `instructor_id` | integer | no | |
| `instructor_name` | string | no | |
| `enrolled_count` | integer | no | Learners with `status` in `active` or `completed` |
| `completed_count` | integer | no | Learners with `status == "completed"` |
| `completion_rate` | float | no | `completed_count / enrolled_count`, rounded to 4 decimals (`0.0` to `1.0`); `0.0` when `enrolled_count == 0` |
| `average_score` | float | yes | Percentage (`0.0` to `100.0`), rounded to 2 decimals: mean of each enrolled learner's best `score * 100 / max_score` per assessment across `graded` attempts with `max_score > 0` (attempts without `max_score` or from `left` enrolments are excluded); `null` when the course has no qualifying graded attempts |
| `published_at` | time | yes | UTC |
| `created_at` | time | no | UTC |
| `updated_at` | time | no | UTC |

`CourseCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `slug` | string | no | 1 to 120 characters, lowercase letters, digits and hyphens (`^[a-z0-9]+(?:-[a-z0-9]+)*$`) |
| `title` | string | no | 1 to 200 characters after trimming spaces |
| `summary` | string | no | Default `""` |
| `level` | `beginner`, `intermediate` or `advanced` | no | |
| `topics` | list of `CourseTopicIn` | no | Default `[]` |

`CourseUpdate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `slug` | string | yes | Optional; 1 to 120 characters when sent |
| `title` | string | yes | Optional; 1 to 200 characters when sent |
| `summary` | string | yes | Optional |
| `level` | `beginner`, `intermediate` or `advanced` | yes | Optional |
| `topics` | list of `CourseTopicIn` | yes | Optional; when sent, replaces the course's `course_topics` rows |
| `instructor_id` | integer | yes | Optional; only an `admin` may change it (`403 forbidden_role` for instructors) |

`ChapterCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `position` | integer | no | `>= 1`, unique within the course |
| `title` | string | no | 1 to 200 characters after trimming spaces |

`ChapterUpdate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `position` | integer | yes | Optional, `>= 1` |
| `title` | string | yes | Optional, 1 to 200 characters |

`ChapterOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `course_id` | integer | no | |
| `position` | integer | no | |
| `title` | string | no | |
| `lessons` | list of `LessonOut` | no | Ordered by `position`; `[]` when none |

`LessonCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `position` | integer | no | `>= 1`, unique within the chapter |
| `title` | string | no | 1 to 200 characters after trimming spaces |
| `summary` | string | no | Default `""` |

`LessonUpdate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `position` | integer | yes | Optional, `>= 1` |
| `title` | string | yes | Optional, 1 to 200 characters |
| `summary` | string | yes | Optional |

`LessonOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `chapter_id` | integer | no | |
| `position` | integer | no | |
| `title` | string | no | |
| `summary` | string | no | |
| `material_kinds` | list of `text`, `video` or `file` | no | Distinct material kinds in the lesson so the syllabus can show icons without loading full bodies |

`LessonDetailOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `chapter_id` | integer | no | |
| `course_id` | integer | no | Parent course id for breadcrumb navigation |
| `position` | integer | no | |
| `title` | string | no | |
| `summary` | string | no | |
| `materials` | list of `MaterialOut` | no | Ordered by `position` |
| `prev_lesson_id` | integer | yes | Previous lesson in `(chapter.position, lesson.position)` order, `null` on the first lesson |
| `next_lesson_id` | integer | yes | Next lesson in `(chapter.position, lesson.position)` order, `null` on the last lesson |

`MaterialCreate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `position` | integer | no | `>= 1`, unique within the lesson |
| `kind` | `text` or `video` | no | `file` is refused here, see [File materials](#file-materials) |
| `title` | string | no | 1 to 200 characters after trimming spaces |
| `body` | string | yes | Markdown content; required and non-empty when `kind == "text"`, must be `null` when `kind == "video"` |
| `url` | string | yes | Video URL (max 500 characters); required when `kind == "video"`, must be `null` when `kind == "text"` |

`MaterialUpdate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `position` | integer | yes | Optional, `>= 1` |
| `kind` | `text` or `video` | yes | Optional. A `file` material keeps `file` |
| `title` | string | yes | Optional, 1 to 200 characters |
| `body` | string | yes | Optional; validated against the resulting `kind` |
| `url` | string | yes | Optional; validated against the resulting `kind` |

`MaterialOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `lesson_id` | integer | no | |
| `position` | integer | no | |
| `kind` | `text`, `video` or `file` | no | |
| `title` | string | no | |
| `body` | string | yes | Present when `kind == "text"`, otherwise `null` |
| `url` | string | yes | Present when `kind == "video"`, otherwise `null` |
| `file_name` | string | yes | Original file name when `kind == "file"`, otherwise `null`. The bytes come from `GET /api/materials/{id}/file` |

`EnrolmentOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `user_id` | integer | no | |
| `course_id` | integer | no | |
| `course` | `CourseOut` | no | Embedded course summary for learner dashboard lists |
| `status` | `active`, `completed` or `left` | no | |
| `enrolled_at` | time | no | UTC |
| `completed_at` | time | yes | UTC; set when all lessons in the course are completed |
| `last_lesson_id` | integer | yes | Resume position (`lessons.id`); `null` only when the course has no lessons |
| `completed_lesson_ids` | list of integers | no | Completed `lessons.id` values from `lesson_progress`, sorted ascending |
| `total_lessons` | integer | no | Total number of lessons currently in the course |

`EnrolmentUpdate`

| Field | Type | Null | Notes |
|---|---|---|---|
| `last_lesson_id` | integer | no | Must belong to the course, otherwise `422 lesson_not_in_course` |
