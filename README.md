# Online Learning Platform · CO3103 Group 6

Course project for **CO3103 Programming Integration Project (Đồ án tổng hợp), semester 261**, Ho Chi Minh City University of Technology, VNU-HCM.

This README is written in English because the course requires English for every graded document, the presentation and the live demo. Team-facing process documents ([`CONTRIBUTING.md`](CONTRIBUTING.md), [`AGENTS.md`](AGENTS.md)) stay in Vietnamese so that all six members read them properly.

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

Roles are deliberately left blank. The team has not assigned them yet, and no member's name goes against a task until the team says so.

| # | Name | Student ID | GitHub | Responsibility |
|---|---|---|---|---|
| 1 | Đặng Hồng Phúc | 2450032 | @ |  |
| 2 | Trần Lê Tuấn Khải | 2452517 | @ |  |
| 3 | Nguyễn Đăng Khoa | 2452543 | @ |  |
| 4 | Nguyễn Đình Đăng Khoa | 2411630 | @DangKhoa0809 |  |
| 5 | Phạm Vũ Khôi Nguyên | 2412372 | @ |  |
| 6 | Trần Bảo Ngọc | 2452838 | @ |  |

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
├── docs/
│   ├── requirements/   User stories, use cases, MVP scope, out-of-scope, acceptance criteria
│   ├── design/         Architecture, data model, API contract, UI/UX
│   ├── advanced/       Direction 2: algorithm, baseline, metrics, evaluation results
│   ├── testing/        Test plan, test cases, execution results
│   ├── deployment/     Install guide, seed data, reproducibility notes
│   └── report/         Proposal, interim report, final report, AI usage disclosure
├── proposal/           Proposal build toolchain (content.json + scripts → .docx)
├── weekly-progress/    Weekly progress notes feeding the course Google Doc
├── .githooks/          Client-side git guards, enabled by scripts/setup.sh
├── AGENTS.md           Rules for AI agents (Claude Code, Cursor, Copilot and others)
└── CONTRIBUTING.md     Team workflow. Read this before your first commit.
```

Application source directories are **not created yet**, on purpose. The team has not agreed on a technology stack, and creating `frontend/` and `backend/` folders would quietly decide it.

---

## Getting started

```bash
git clone https://github.com/hcmut-dath-hk261/co3103-group6-learning-platform.git
cd co3103-group6-learning-platform
sh scripts/setup.sh        # REQUIRED, enables the team git hooks
```

Do not skip `setup.sh`. It enables two guards that run on your own machine: a block on pushing directly to `main`, and a check that rejects commit messages which do not follow Conventional Commits. A private repository on a GitHub Free organization has no server-side branch protection, so these hooks are the team's real protection.

Then read **[CONTRIBUTING.md](CONTRIBUTING.md)**. The three rules in short form:

1. Never push directly to `main`.
2. Every change goes through a Pull Request with at least one approval from someone else.
3. Branches are named `feature/<issue-number>-<description>`; commits follow Conventional Commits.

---

## Technology stack

Not decided yet. The team will agree on it in week 39, and this section plus `.gitignore` and the CI workflow will be filled in at that point. The course brief allows any stack provided the choice is justified and the system can be reinstalled from the documentation without depending on personal accounts the lecturer cannot access.

---

## Use of generative AI

The course brief **requires explicit disclosure** of generative AI and third-party service use. The team records it in [`docs/report/ai-usage.md`](docs/report/ai-usage.md) as it happens, rather than reconstructing it at the last minute.
