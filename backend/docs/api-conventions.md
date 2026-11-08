# API conventions

Status: **draft for review, Thursday 08/10/2026**, issue #7. It becomes the rule when this pull request merges after one backend and one frontend approval. The endpoint lists in #8 and #9 follow it. After that, a change goes through a pull request that one backend and one frontend owner approve.

The code is the source of truth: [`app/errors.py`](../app/errors.py), [`app/auth.py`](../app/auth.py), [`app/pagination.py`](../app/pagination.py), and the sample routes in [`app/api/users.py`](../app/api/users.py). The examples below that name courses, quizzes or threads are illustrations only; each area owner decides its own endpoints in #8 and #9.

## At a glance

| Topic | Rule |
|---|---|
| Base path | `/api`, no version number |
| Paths | Plural nouns named after the table, hyphens between words, `{course_id}` style parameters |
| JSON | `snake_case` field names, equal to the column names |
| Time | ISO 8601 in UTC, for example `2026-10-08T03:00:00Z` |
| Sign in | `Authorization: Bearer <token>` on every request that needs a user |
| Errors | `{"error": {"code": "...", "message": "..."}}`, plus `fields` on 422 |
| Lists | `?page=1&page_size=20`, answered with `{"items", "total", "page", "page_size"}` |
| Roles | `CurrentUser` or `require_role(...)` in code, a Roles column in the endpoint lists |

## 1. Base path

Every route lives under `/api`. The Vite dev server and nginx both forward `/api` to the backend, so the frontend calls relative paths such as `/api/courses` and never needs a host name. There is no `/v1`: the API has one client, which lives in the same repository, so a breaking change is fixed in the same pull request instead of being versioned.

While the backend runs, FastAPI serves interactive docs at `http://localhost:8000/docs`. Its **Authorize** button takes a token, see section 6.

## 2. Paths

| Rule | Example |
|---|---|
| A collection is a plural noun, named after its table | `/api/courses`, `/api/enrolments`, `/api/assessments` |
| Two words are joined by a hyphen in the path; JSON keeps the underscore | `/api/content-reports` for table `content_reports` |
| A path parameter is named after the id it carries | `/api/courses/{course_id}` |
| Nest one level, and only to list or create the children of a parent | `GET /api/courses/{course_id}/chapters` |
| After that, a child is addressed by its own id | `PATCH /api/chapters/{chapter_id}`, not `/api/courses/1/chapters/2` |
| The caller's own data lives under `/api/me` | `/api/me`, `/api/me/notifications` |
| Routes only administrators call live under `/api/admin` | `/api/admin/users`, `/api/admin/audit-logs` |
| A change that is not create, update or delete is `POST` on a verb | `POST /api/courses/{course_id}/publish` |

`/api/me` exists so that the server takes the user from the token. A learner cannot read another learner's data by changing an id in the address bar, because there is no id to change. `/api/admin` exists so that a reviewer can check at a glance that every route there has `require_role(Role.ADMIN)`.

## 3. Methods and status codes

| Method | Used for | Success | Body returned |
|---|---|---|---|
| `GET` | Read one resource or a page of them | 200 | The resource, or a page (section 8) |
| `POST` | Create | 201 | The created resource |
| `POST` on a verb | An action such as publish or submit | 200 | The resource after the action |
| `PATCH` | Partial update: omitted fields stay as they are, `null` clears a nullable field | 200 | The updated resource |
| `DELETE` | Remove, or hide where the data model keeps rows | 204 | Nothing |

There is no `PUT`. Partial `PATCH` covers every edit form, so there is one less method to agree on. In FastAPI, set `status_code=201` or `status_code=204` on the decorator, and read a `PATCH` body with `body.model_dump(exclude_unset=True)` so that omitted fields are not mistaken for `null`.

## 4. Request and response bodies

Bodies are JSON both ways, except file uploads (section 9).

| Topic | Rule |
|---|---|
| Field names | `snake_case`, the same as the column, for example `full_name`, `last_lesson_id`. The frontend uses these names as they are, with no mapping layer. |
| Enums | The lowercase value stored in the database, for example `"learner"`, `"suspended"` |
| Ids | Integers. The one exception is `recommendations.batch_id`, a UUID string. |
| Time | ISO 8601 in UTC with a trailing `Z`. Every database connection runs in UTC (see `app/db.py`), so this holds on every machine. The frontend converts to local time for display. |
| Missing values | Every field of a response schema is always present. No value is `null`; an empty list is `[]`, never `null`. |
| Related objects | An id by default, such as `instructor_id`. Embed a small object only when a screen needs it in the same request, such as the instructor's name on a course card. |
| Secrets | Never returned. Every route declares a `response_model`, so a column such as `password_hash` cannot leak by accident. |

Each resource has up to three Pydantic schemas, one per direction: `CourseCreate` for the `POST` body, `CourseUpdate` for the `PATCH` body with every field optional, and `CourseOut` for responses, with `model_config = ConfigDict(from_attributes=True)` so that a route can return the ORM object. See `UserOut` in [`app/schemas/users.py`](../app/schemas/users.py).

## 5. Errors

Every error, whether raised by our code or by FastAPI itself, has the same shape:

```json
{"error": {"code": "already_enrolled", "message": "Already enrolled in this course"}}
```

A validation error adds one entry per bad field. The field is the location FastAPI reports, joined with dots:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed",
    "fields": [{"field": "query.page_size", "message": "Input should be less than or equal to 100"}]
  }
}
```

`code` is lowercase `snake_case` and never changes once published, because the frontend branches on it. `message` is English, meant for developers and logs; the frontend shows its own text chosen by `code`, so the wording of a message can change freely.

| Status | When | `code` |
|---|---|---|
| 401 | No token, a malformed or expired token, or a token for an account that does not exist | `not_authenticated`, `invalid_token` |
| 401 | Wrong email or password at login | `wrong_credentials` |
| 403 | The account is suspended | `account_suspended` |
| 403 | The caller's role may not call this endpoint | `forbidden_role` |
| 403 | The role may, but this caller does not own the resource | Named by the area, for example `not_course_owner` |
| 404 | The resource does not exist, or the caller must not learn that it exists | `not_found`, or a specific one such as `course_not_found` |
| 409 | The request conflicts with the current state: a duplicate, a deadline that has passed, a course that is already published | Named by the area, for example `already_enrolled`, `deadline_passed` |
| 422 | The body or query fails validation, including rules Pydantic cannot express | `validation_error`, or a code naming the rule, for example `no_correct_option` |
| 500 | A bug | `internal_error`. The details go to the server log only, never to the caller. |

There is no 400; a malformed request is a 422. To answer with an error, raise `ApiError` from [`app/errors.py`](../app/errors.py):

```python
from fastapi import status
from app.errors import ApiError

raise ApiError(status.HTTP_409_CONFLICT, "already_enrolled", "Already enrolled in this course")
```

Each endpoint list writes the codes its endpoints can return in its Errors column. On the frontend, one type covers every failure:

```ts
type ApiError = {
  error: { code: string; message: string; fields?: { field: string; message: string }[] }
}
```

## 6. Signing in

A request that needs a user sends the token in a header:

```
Authorization: Bearer <token>
```

The token comes from `POST /api/auth/login` or `POST /api/auth/register`, see [`api/users.md`](api/users.md). It is valid for 24 hours (`ACCESS_TOKEN_MINUTES`). On a 401 the frontend drops the token and opens the login page. On a 403 with `account_suspended` it drops the token and shows that the account is suspended.

There is no logout endpoint. The server keeps no session, so logging out means the frontend forgets the token. A suspended account is still refused at once, because every request reads the account again.

The backend signs tokens with `JWT_SECRET`. Staging must set it in `.env`, generated with `openssl rand -hex 32`. When it is empty the backend picks a random key at start, so every restart signs everyone out.

**Dev tokens stay until the seed data (#15) exists.** A token of the form `dev-<user_id>`, for example `dev-1`, is accepted only when the environment variable `DEV_AUTH` is `true`. `.env.example` sets it for your own machine; staging never sets it, so staging refuses every dev token. A learner account does not need one: register through `POST /api/auth/register` and use the token it returns. To call a route as an instructor or an administrator, insert a user by hand, then send `Authorization: Bearer dev-<its id>`, or paste `dev-<its id>` into the Authorize button of the interactive docs:

```bash
docker compose exec db psql -U app app -c "INSERT INTO users (email, password_hash, full_name, role, status) VALUES ('admin@example.com', 'x', 'Admin', 'admin', 'active') RETURNING id"
```

Frontend work does not wait for any of this: until the backend route exists, code against mock data shaped exactly like the endpoint list says.

## 7. Roles

| Who may call | In code | In the Roles column |
|---|---|---|
| Anyone, without a token | No dependency | `public` |
| Any signed in user | A parameter `user: CurrentUser` | `signed in` |
| Only some roles | `user: Annotated[User, Depends(require_role(Role.INSTRUCTOR, Role.ADMIN))]`, or `dependencies=[Depends(require_role(Role.ADMIN))]` when the route does not need the user | `instructor, admin` |
| Only the owner | One of the above, plus a check in the route such as `course.instructor_id == user.id` | `instructor (owner), admin` |

Three rules go with this table. First, a suspended account is refused inside `get_current_user`, so every route that needs a user refuses it without extra code. Second, an administrator is not allowed everywhere by default: list `Role.ADMIN` explicitly wherever an administrator should pass. Third, choose between 404 and 403 by asking whether the caller may know the resource exists. A learner asking for a draft course gets 404, because drafts are invisible to learners. An instructor editing a published course they do not own gets 403, because the course is public.

## 8. Lists

A collection that grows with use (the catalogue, threads, posts, notifications, attempts, users, audit logs, content reports) is paginated. A small collection bounded by its parent, such as the chapters of a course or the options of a question, is returned as a plain array or inside the parent.

| Query parameter | Meaning |
|---|---|
| `page` | Page number from 1, default 1 |
| `page_size` | 1 to 100, default 20 |
| `q` | Free text search, where the endpoint offers it |
| A field name | An exact filter, for example `role=admin`, `status=published`, `topic=python.loops` |
| `sort` | A field name, with a leading `-` for descending, for example `sort=-created_at`. Only fields the endpoint list names. |

The answer is always the same envelope:

```json
{"items": [], "total": 0, "page": 1, "page_size": 20}
```

Every list has a fixed default order that ends with `id`, so the same item never appears on two pages. Pages are counted by offset, because the screens show page numbers and the pilot data is small.

In code, declare one query model per list endpoint that extends `PageParams` and holds the filters too, then hand the statement to `paginate`. FastAPI splits a model into separate query parameters only when it is the route's only query parameter, which is why the filters live inside the model and not next to it. `list_users` in [`app/api/users.py`](../app/api/users.py) is the worked example:

```python
@router.get(
    "/admin/users", response_model=Page[UserOut], dependencies=[Depends(require_role(Role.ADMIN))]
)
def list_users(
    session: Annotated[Session, Depends(get_session)], params: Annotated[UserListParams, Query()]
) -> dict:
    stmt = select(User).order_by(User.id)
    ...
    return paginate(session, stmt, params)
```

## 9. Files

An upload is `multipart/form-data`, with the file in a part named `file` and any other values as form fields. The route passes the bytes to the storage module decided in [`data-model.md`](data-model.md), stores the returned `file_key` on the row, and answers with the row as JSON. A response never contains a path on the server's disk. A download is a `GET` that ends in `/file`, runs the same permission check as reading the row, and answers with the bytes and a `Content-Disposition` header. `python-multipart` came with the first upload route, the file materials of #64.

The storage module is [`app/storage.py`](../app/storage.py). A route calls `storage.save_upload(file)` with the `UploadFile` and gets the `file_key` back, after its own permission checks, so that a refused request never writes to disk. `storage.download(file_key)` answers a download, and `storage.delete(file_key)` removes the bytes once the database commit has succeeded. `save_upload` enforces the same rules for every route: at most `MAX_UPLOAD_BYTES` (20 MB, `413 file_too_large`), not empty (`422 empty_file`), an extension from its list (`422 unsupported_file_type`). The bytes live under `STORAGE_DIR`, the `files` volume in Docker. A `file_key` is not a path and never appears in a response; the original name does, as `file_name`. Tests point `settings.storage_dir` at a temporary folder, as in [`tests/test_storage.py`](../tests/test_storage.py).

## 10. Where the code goes

| What | Where | Sample |
|---|---|---|
| Routes | `app/api/<area>.py`, one `APIRouter`, registered in `app/main.py` with `prefix="/api"` | [`app/api/users.py`](../app/api/users.py) |
| Schemas | `app/schemas/<area>.py`, named `<Thing>Create`, `<Thing>Update`, `<Thing>Out`, `<Thing>ListParams` | [`app/schemas/users.py`](../app/schemas/users.py) |
| Models | `app/models/<area>.py`, frozen since #4, changed only through a migration | [`app/models/users.py`](../app/models/users.py) |
| Tests | `tests/test_<area>.py` | [`tests/test_users.py`](../tests/test_users.py) |
| Endpoint list | `docs/api/<area>.md` | [`docs/api/users.md`](api/users.md) |

The area names are the models file names: `users`, `courses`, `assessment`, `interaction`, `admin`, `recommender`. Each owner edits their own files plus one `include_router` line in `app/main.py`, which keeps merge conflicts rare.

Three fixtures in [`tests/conftest.py`](../tests/conftest.py) help with tests. `dev_auth` turns dev tokens on for one test. `db_session` gives a session on the real database and rolls back everything the test wrote. `needs_db` skips a test when no PostgreSQL is reachable; CI always has one, so nothing is skipped there.

## 11. Writing an endpoint list

#8 writes `docs/api/courses.md` and #9 writes `docs/api/assessment.md`, in the shape of [`docs/api/users.md`](api/users.md): one table of endpoints, then one table per schema.

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `GET` | `/api/admin/users` | `admin` | Query: `page`, `page_size`, `q`, `role`, `status` | 200 `Page[UserOut]` | 401, 403 `forbidden_role`, 422 |

The Request column names the query parameters or the body schema; the Response column gives the status and the response schema; the Errors column gives every status the endpoint can return besides success, with the specific codes. Below the table, each schema gets a table of its fields with the type and whether it can be `null`.
