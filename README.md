# Online Learning Platform · CO3103 Group 6

Course project for **CO3103 Programming Integration Project (Đồ án tổng hợp), semester 261**, Ho Chi Minh City University of Technology, VNU-HCM.

This README is written in English because the course requires English for the presentation and every graded document. Team-facing process documents ([`CONTRIBUTING.md`](CONTRIBUTING.md), [`AGENTS.md`](AGENTS.md)) stay in Vietnamese so that all six members read them properly.

---

## What we are building

A web platform that teaches programming. The mandatory core scope, fixed by the course brief for every team, is:

| Area | Scope |
|---|---|
| Accounts and roles | At least three roles: learner, instructor, admin |
| Courses and content | Authoring, publishing and browsing of lessons |
| Enrollment and progress | Enrollment, progress tracking, completion state |
| Assignments and grading | Submission, grading, feedback |
| Interaction and notifications | Discussion, notifications, reporting of inappropriate content |
| Administration | Admin management, basic reporting, audit log of important admin actions |

On top of that, every team must deliver at least one **advanced component**. Group 6 has chosen **Direction 2, personalized learning paths and recommendations**: the system recommends what a learner should study next, explains why it recommends it, and is measured against a baseline such as most-popular or hand-written rules.

A component only counts as advanced when it is integrated into the main user flow, has data or test scenarios, has evaluation criteria, and can be demonstrated live. A static screen or a single API call does not qualify.

---

## Team, Group 6, class CC03

Work is split by layer. Roles were agreed by the team on 20 September 2026 and match the submitted proposal.

| # | Name | Student ID | Role | Responsibility |
|---|---|---|---|---|
| 1 | Nguyễn Đình Đăng Khoa | 2411630 | Team leader | Platform and data: repository, Docker, CI, data model, deployment |
| 2 | Nguyễn Đăng Khoa | 2452543 | Frontend | Learner interface |
| 3 | Đặng Hồng Phúc | 2450032 | Frontend | Instructor and admin interfaces |
| 4 | Phạm Vũ Khôi Nguyên | 2412372 | Backend | Courses and enrollment |
| 5 | Trần Lê Tuấn Khải | 2452517 | Backend | Assessment and interaction |
| 6 | Trần Bảo Ngọc | 2452838 | Advanced component | Recommender |

---

## Milestones

| Milestone | Due (23:59 Vietnam time) | Weight |
|---|---|---|
| Proposal | Sunday 20 September 2026 | 20% |
| Interim report | Sunday 1 November 2026 | 30% |
| Final report | Sunday 13 December 2026 | 25% |
| Presentation and demo | package ready 13 December 2026 | 25% |

Late submissions lose 20% of that item's marks per day. A corrupt file, a link without access permission, or an unreachable deployment counts as not submitted until fixed.

---

## Repository layout

```
.
├── backend/            FastAPI app, SQLAlchemy models, Alembic migrations, pytest
├── frontend/           React + TypeScript (Vite), Vitest
├── docker-compose.yml  PostgreSQL, backend and frontend in one command
├── .github/            CI workflow, pull request and issue templates
├── .githooks/          Client-side git guards, enabled by scripts/setup.sh
├── scripts/setup.sh    Run once after cloning
├── AGENTS.md           Rules for AI agents (Claude Code, Cursor, Copilot and others)
└── CONTRIBUTING.md     Team workflow. Read this before your first commit.
```

This repository holds **source code and the engineering setup around it, and nothing else**. Reports, the proposal, weekly progress notes and the tooling that generates those documents live outside the repository, on the course Google Docs.

---

## Getting started

```bash
git clone https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform.git
cd co3103-group6-learning-platform
sh scripts/setup.sh        # REQUIRED, enables the team git hooks
```

Do not skip `setup.sh`. It enables two guards that run on your own machine: a block on pushing directly to `main`, and a check that rejects commit messages which do not follow Conventional Commits. A private repository on a GitHub Free organization has no server-side branch protection, so these hooks are the team's real protection.

### Run the whole system

Requires Docker Desktop.

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:8080. The page calls `/api/health` and shows whether the API reaches PostgreSQL. The API alone is at http://localhost:8000/docs. Database migrations run automatically when the backend starts.

### Work on one side with hot reload

Keep the database and the API in Docker and run the side you are working on directly.

Backend, requires [uv](https://docs.astral.sh/uv/):

```bash
docker compose up -d db
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Frontend, requires Node.js 22:

```bash
docker compose up -d db backend
cd frontend
npm install
npm run dev
```

The Vite dev server forwards `/api` to `http://localhost:8000`.

### Checks CI runs on every pull request

| Side | Commands |
|---|---|
| Backend | `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest` |
| Frontend | `npm run lint`, `npm test`, `npm run build` |
| Whole system | `docker compose up --build`, then `GET /api/health` through nginx |

Run the ones for your side before pushing.

Then read **[CONTRIBUTING.md](CONTRIBUTING.md)**. The three rules in short form:

1. Never push directly to `main`.
2. Every change goes through a Pull Request with at least one approval from someone else.
3. Branches are named `feature/<issue-number>-<description>`; commits follow Conventional Commits.

---

## Technology stack

Agreed by the team on 20 September 2026.

| Layer | Choice | Why |
|---|---|---|
| Frontend | React with TypeScript, built by Vite | The three role interfaces share most of their components |
| Backend | FastAPI on Python 3.12 | The API and the recommender live in one language, removing an integration boundary on the riskiest part of the project |
| Database | PostgreSQL 17, SQLAlchemy 2, Alembic | Strongly relational data, and the evaluation queries enrollments and attempts directly |
| Packaging | Docker Compose, nginx in front of the built frontend | The system reinstalls from this repository alone |

No external AI service is used.
