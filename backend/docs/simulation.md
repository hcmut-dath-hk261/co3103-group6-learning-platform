# M1 simulation

Status: **issue #63**. This tool measures M1, the share of simulated learners whose three recommendations contain at least one right course (Hit@3), for the personalized recommender and the two baselines. The method and the targets were agreed in the target values comment of #67.

The code is [`app/recommender/simulation.py`](../app/recommender/simulation.py). If this page and the code disagree, the code wins.

## Run it

From the `backend` directory. It reads the seed CSV files directly and needs no database.

```bash
uv run python -m app.recommender.simulation
```

| Option | Default | Meaning |
|---|---|---|
| `--seed` | 63 | Seed of the random generator, so a run can be repeated exactly |
| `--per-pair` | 5 | Learners generated for each goal and topic pair of `goals.csv` |
| `--seed-dir` | `backend/seed` | Folder holding `topics.csv`, `goals.csv` and `courses.csv` |

The output is two Markdown tables: Hit@3 per goal and overall for the three algorithms and for a random pick, then the three courses each beginner (group S1) receives.

## What it simulates

Topic and course ids follow the row order of the CSV files, the same ids the seed creates on an empty database, so ties (smaller id first) break exactly as in the running system. A course without a `weight` column counts as weight 1.0, the database default.

| Group | How learners are generated | Used for |
|---|---|---|
| S1, beginners | One learner per goal with no mastery at all | Acceptance check: three courses, and every reason topic belongs to the goal. Not part of M1 |
| S2, one missing topic | `--per-pair` learners for every goal and topic pair (215 with the defaults). The goal topics and all their prerequisites, prerequisites of prerequisites included, get a random mastery between max(target, 0.6) and 1.0. The planted gap gets a random mastery between 0 and 0.4. A course that teaches only topics mastered at 0.6 or more counts as already taken | M1 |

For a learner in S2, a right course is a course not yet taken that teaches the planted gap with weight 1.0, so a track or focused course and never a survey course. All three algorithms see the same mastery and the same taken courses. The most enrolled baseline counts enrolments across the S2 population itself. The fixed track order is the row order of `courses.csv`. The random column is the exact probability that three courses picked at random among the courses not yet taken include a right one.

The targets printed under the table come from #67: the personalized recommender at 0.90 or more, and at least 30 percentage points above the better baseline.

## Check against the first estimate

On the ten course catalog of the first seed batch the tool gives 1.00 for the recommender, 0.42 for the most enrolled baseline, 0.42 for the track order baseline and 0.34 for a random pick, the same four numbers as the quick estimate in #67, and the same with seeds 1, 2 and 3.

## Frozen parameters

The first run on the 30 course catalog fixes `SMOOTHING_K`, `PREREQUISITE_MASTERY`, `UNMET_PREREQUISITE_FACTOR`, the survey weight 0.4 and the `target_mastery` values of `goals.csv`. If any of them has to change after that run, run all three algorithms again and report both runs.

## Limits

The simulation uses the same topic model as the recommender, so M1 shows that the ranking routes a single gap to the right course as designed. It does not show that the design suits real learners. That needs a study with real learners: the project planned one as a pilot measuring M2 and M3, and the pilot was not run, so M2 and M3 have no result.

## Tests

[`tests/recommender/test_simulation.py`](../tests/recommender/test_simulation.py) runs on a four course catalog written by the test itself, never on the real seed, so running the test suite is never a run of M1 on the real catalog.
