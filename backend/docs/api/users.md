# Endpoints: users and accounts

Owner: lead, platform and data. Written to the rules in [`../api-conventions.md`](../api-conventions.md), and meant as the model for the lists in #8 and #9.

## Available now

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `GET` | `/api/me` | `signed in` | Nothing | 200 `UserOut` | 401 `not_authenticated`, `invalid_token`; 403 `account_suspended` |
| `GET` | `/api/admin/users` | `admin` | Query: `page`, `page_size`, `q` (email or name contains), `role`, `status` | 200 `Page[UserOut]`, ordered by `id` | 401; 403 `account_suspended`, `forbidden_role`; 422 `validation_error` |

## Planned in #14

These are the shapes the frontend can build against now with mock data. #14 may still adjust them, and will update this page in the same pull request if it does.

| Method | Path | Roles | Request | Response | Errors |
|---|---|---|---|---|---|
| `POST` | `/api/auth/register` | `public` | Body `RegisterIn` | 201 `TokenOut`, the new account is always a learner | 409 `email_taken`; 422 `validation_error` |
| `POST` | `/api/auth/login` | `public` | Body `LoginIn` | 200 `TokenOut` | 401 `wrong_credentials`; 403 `account_suspended`; 422 `validation_error` |
| `PATCH` | `/api/admin/users/{user_id}` | `admin` | Body `UserAdminUpdate` | 200 `UserOut`, and one row in `audit_logs` | 401; 403 `forbidden_role`, `cannot_change_self`; 404 `not_found`; 422 `validation_error` |

The registration form also needs the list of learning goals. That endpoint belongs to the recommender area and goes in its own list.

## Schemas

`UserOut`

| Field | Type | Null | Notes |
|---|---|---|---|
| `id` | integer | no | |
| `email` | string | no | |
| `full_name` | string | no | |
| `role` | `learner`, `instructor` or `admin` | no | |
| `status` | `active` or `suspended` | no | |
| `goal_id` | integer | yes | The goal chosen at registration |
| `created_at` | time | no | UTC |

`Page[UserOut]`: `items` (list of `UserOut`), `total`, `page`, `page_size`, see section 8 of the conventions.

`RegisterIn` (planned)

| Field | Type | Null | Notes |
|---|---|---|---|
| `email` | string | no | Unique, compared without case |
| `password` | string | no | At least 8 characters |
| `full_name` | string | no | 1 to 120 characters |
| `goal_id` | integer | yes | Lets the recommender suggest a course before the first quiz |

`LoginIn` (planned): `email` and `password`, both strings.

`TokenOut` (planned)

| Field | Type | Null | Notes |
|---|---|---|---|
| `access_token` | string | no | Sent back as `Authorization: Bearer <access_token>` |
| `token_type` | string | no | Always `bearer` |
| `user` | `UserOut` | no | Saves the frontend a call to `/api/me` right after signing in |

`UserAdminUpdate` (planned): `role` and `status`, both optional. Suspending an account sets `suspended_at`; an administrator cannot change their own role or status.
