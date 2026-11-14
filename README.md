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

## Roadmap

This roadmap turns the five phases of the submitted proposal and the weekly plan in section 9 of the course brief into dates, checkpoints and deliverables for each area. It was drafted by the lead on 04/10/2026 and is to be confirmed at the team meeting in week 41. Tasks live in GitHub issues under the milestones `Interim report` and `Final + Demo`. The roadmap changes only when a phase, a date or an owner changes, and every such change goes through a pull request, so the history shows when and why the plan moved. The lead updates the status column every Sunday together with the weekly progress log.

**Status on Wednesday 07/10/2026, week 41.** Phase 1 is still open. The scaffold, CI and Docker setup are merged and staging runs at http://dath261-group6.indonesiacentral.cloudapp.azure.com, but the catch up due 07/10 was not met: the data model is ready to freeze, while the API conventions, the endpoint lists, the wireframes and the topic taxonomy have not started. All six members have been in the repository since 06/10, so the rest of Phase 1 and the week 41 implementation now run as one sprint from Thursday 08/10 to Wednesday 14/10, tracked in [#21](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/21).

### Phases

| Phase | When | Outcome | Done when | Status |
|---|---|---|---|---|
| 1. Foundation | Weeks 39 to 40, 21/09 to 04/10, catch up to 10/10 | Requirements settled; repository, CI, Docker and staging running; data model and API contract agreed; wireframes for the three roles; topic taxonomy drafted | The data model is frozen and merged, the API conventions and both endpoint lists are merged, the wireframes are linked from [#10](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/10) and [#11](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/11), the taxonomy files are merged, and every member has run the project locally | Late, catch up due 10/10 |
| 2. Core build | Weeks 41 to 43, 05/10 to 25/10 | Core features implemented and integrated; first recommender prototype scoring seeded courses | On staging a learner registers with a goal, enrolls, completes a lesson, takes a graded quiz and sees three recommended courses with a reason; an instructor publishes a course with a topic tagged quiz; the API refuses a suspended account; one automated end to end test covers the learner flow | Week 41 issues [#14](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/14) to [#20](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/20) due 14/10 |
| 3. Interim | Week 44, 26/10 to 01/11 | Integrated build verified and interim report submitted. No new features: each member fixes integration defects in their area and writes their part of the report | The interim build is tagged on `main` and running on staging, the lecturer has read access to the repository, and the report of at most 10 pages is emailed before 23:59 on 01/11 | Not started |
| 4. Complete and evaluate | Weeks 45 to 47, 02/11 to 22/11 | Core features and recommender completed, catalog seeded, simulation and classmate pilot run, then testing and defect repair | The feature freeze holds from 15/11, simulation and pilot results exist against both baselines, and the functional, security, usability and performance test report shows no open critical defect | Not started |
| 5. Ship | Weeks 48 to 50, 23/11 to 13/12 | Deployment stabilized; evaluation, report, slides and demo script completed; rehearsal; final submission | Every item of the final handover package in section 8.4 of the brief is in place before 23:59 on 13/12, including trial accounts for each role, seed data, the API specification, the install guide and test evidence | Not started |

### Checkpoints

| Date | Checkpoint | Issues |
|---|---|---|
| Thu 08/10 | Data model frozen and merged; shared API conventions merged | [#4](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/4), [#7](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/7) |
| Fri 09/10 | Every member runs the project locally; both endpoint lists merged; topic taxonomy and goals merged | [#6](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/6), [#8](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/8), [#9](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/9), [#12](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/12) |
| Sat 10/10 | Phase 1 done: wireframes linked from the issues | [#10](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/10), [#11](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/11) |
| Sun 11/10 | Every member has at least one pull request open, a draft is enough, and has filled in their row of the week 41 log | [#14](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/14) to [#20](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/20) |
| Wed 14/10 | First implementation merged in every area, first seed with trial accounts; issues for the next sprint opened | [#13](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/13) to [#20](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/20) |
| Sun 18/10 | The learning flow works through the API: enroll, complete a lesson, take a quiz, mastery updated | Opened 11/10 |
| Sun 25/10 | Phase 2 done: the acceptance flow runs on staging | Opened 11/10 |
| Sun 01/11 | Interim report submitted before 23:59 | Milestone Interim report |
| Sun 08/11 | Recommender target values, catalog size and pilot size fixed; staging resized to 4 GB and served over HTTPS | Opened in week 44 |
| Sun 15/11 | Feature freeze; catalog fully seeded; simulation run and classmate pilot held | Opened in week 44 |
| Sun 22/11 | Testing finished, test report written, critical defects repaired | Opened in week 44 |
| Sun 29/11 | Evaluation results final; report, slides and demo script drafted | Opened in week 47 |
| Sun 06/12 | Full demo rehearsal; demo package complete | Opened in week 47 |
| Sun 13/12 | Final report and demo package before 23:59 | Milestone Final + Demo |

### What each area delivers

Phase 1 work per area is listed in [#21](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/21). The table below gives what each area should have merged by the end of each later phase. Weeks 42 and 43 are broken into issues at the end of week 41.

| Area and owner | Weeks 41 to 43 | Weeks 45 to 47 | Weeks 48 to 50 |
|---|---|---|---|
| 1. Lead, platform and data: Nguyễn Đình Đăng Khoa | Registration, login and role checks on every route, suspension refused by the API, audit log, first seed with trial accounts and tagged courses, end to end test of the learner flow, staging redeployed after each merge | Catalog seeded from a template, simulated learners and the metric harness, classmate pilot, HTTPS and backup, test plan and test evidence | Stable deployment, trial accounts for each role, install and reproduction guide, final report assembled, demo package |
| 2. Frontend, learner: Nguyễn Đăng Khoa | Learner shell, registration with a goal and login, catalog and course detail, enrollment, lesson player with completion and resume, quiz taking with results, first dashboard with the recommendation panel | Results by topic and weakest topics, the explanation shown with each recommendation, recommendations at course completion, notifications, phone width layout and keyboard access | Usability fixes from testing and the pilot, English demo data on every learner screen |
| 3. Frontend, instructor and admin: Đặng Hồng Phúc | Shared components, instructor and administrator shell, course authoring with chapters, lessons and two material types, publish and unpublish, quiz authoring with topic tags, user list with suspension | Grading of file submissions with feedback, user and course management, reporting views for enrollment, completion and results, audit log and content report screens | Usability fixes from testing, English demo data on every instructor and administrator screen |
| 4. Backend, courses and enrollment: Phạm Vũ Khôi Nguyên | Catalog with search, filter and pagination, course detail with prerequisite topics, authoring API for chapters, lessons and materials, publishing, enrollment, completion, progress and resume, lists of courses in progress and finished | Material upload through the storage module, enrollment and completion figures for reporting, automated tests for the enrollment and progress rules | Defect repair, final API specification for this area |
| 5. Backend, assessment and interaction: Trần Lê Tuấn Khải | Quizzes with topic tagged questions and deadlines, automatic grading that updates topic mastery in the same transaction, attempt history, question threads per lesson | File submissions with instructor grading and feedback, notifications for new content, deadlines and results, content reports, result figures for reporting, automated tests for grading | Defect repair, final API specification for this area |
| 6. Recommender: Trần Bảo Ngọc | Recommender module, mastery formula, candidate generation and ranking on seeded courses, explanation text, both baselines, recommendation API that logs every recommendation | Recommendation from the stated goal alone for new learners, target values fixed with the lead in week 45, simulation and pilot analysis against both baselines | Evaluation results and figures, the advanced component sections of the report and slides |

### Dependencies

The critical path runs from the topic taxonomy through the seed and quiz grading to the recommender, because personalized recommendations need graded answers on topic tagged questions. Frontend work does not wait for the API: it starts against mock data shaped by the endpoint lists and switches to the real API when it is merged.

| Work | Waits for | Due |
|---|---|---|
| All backend implementation | Data model frozen, [#4](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/4) | 08/10 |
| Endpoint lists, [#8](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/8) and [#9](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/9) | API conventions, [#7](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/7) | 08/10 |
| Frontend shells, [#16](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/16) and [#17](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/17) | Wireframes, [#10](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/10) and [#11](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/11) | 10/10 |
| Seed [#15](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/15) and recommender [#20](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/20) | Topic taxonomy and goals, [#12](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/12) | 09/10 |
| Personalized recommendations | Quiz grading that updates topic mastery, [#19](https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform/issues/19) | 14/10 |
| Testing in week 47 | Feature freeze | 15/11 |
| Evaluation results | Simulation and pilot data | 15/11 |

### Open decisions with a date

| Decision | Decide by | Who |
|---|---|---|
| Product name | 25/10, so that the interim build and report carry it | Whole team |
| Catalog size and pilot size | 08/11, week 45, as the proposal states | Lead and recommender owner |
| Recommender target values | 08/11, week 45, as the proposal states | Recommender owner with the lead |

### Changes from the proposal plan

| Changed on | Change | Reason |
|---|---|---|
| 04/10/2026 | End of Phase 1 and the data model freeze moved from 04/10 to 07/10 | The week 40 targets were not met; see the week 40 entry of the weekly progress log |
| 07/10/2026 | End of Phase 1 moved from 07/10 to 10/10, data model freeze to 08/10, and the first implementation checkpoint from 11/10 to 14/10 | The catch up due 07/10 was not met, and three members only joined the repository on 05/10 and 06/10, so their issues could not be assigned earlier |

---

## Repository layout

```
.
├── backend/            FastAPI app, SQLAlchemy models, Alembic migrations, pytest
├── frontend/           React + TypeScript (Vite), Vitest
├── docker-compose.yml  PostgreSQL, backend and frontend in one command
├── deploy/             Staging override, deploy script and rebuild guide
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

To fill the database with the topics, the learning goals, one trial account per role and ten sample courses with topic tagged quizzes, set the three `SEED_*_PASSWORD` values in `.env`, then run `docker compose exec backend python -m app.seed`. See [backend/docs/seed.md](backend/docs/seed.md).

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

The Vite dev server forwards `/api` to `http://localhost:8000`. Registration and sign in go to the real backend. To try the screens with no backend running, start with `VITE_AUTH_API_MODE=mock npm run dev`, which keeps accounts in the browser's local storage only.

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

## Staging

The latest `main` runs at https://dath261-group6.indonesiacentral.cloudapp.azure.com on an Azure for Students virtual machine, with the same `docker-compose.yml` plus a small override in [`deploy/staging/`](deploy/staging/). The lead redeploys after each merge with one command:

```bash
bash deploy/staging/deploy.sh
```

How staging is set up, how to rebuild it from nothing, and how to read the trial account passwords are in [deploy/README.md](deploy/README.md).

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
