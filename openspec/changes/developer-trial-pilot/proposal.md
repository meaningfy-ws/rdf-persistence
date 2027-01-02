<!-- Seeds, measurements and the owner's answers in full: inputs/. The PLAN: design.md and tasks.md.
     "Assumed" marks what nobody has confirmed. -->

# EPIC: find where a fresh developer fails with the documentation alone (pilot)

**Parents:** issue 1402 (part of 1401); the owner's word of 2027-01-02 to shape it
**Starts after:** none
**Extends:** the cold read of `docs-first-hour` (`evidence/cold-read.md`), from "follow this page" to "finish this task"; the approval and record form of Skillery's `tools/scenario_run.py`

## Why

We do not know whether a developer who has never seen the toolkit can build something with it. Our
examples are tested, which shows that our own code works. Our cold reads gave a fresh agent one
page and had it followed step by step, which shows that the page is right. Nobody was ever given a
task of their own and left to find the way.

So we cannot say which page, message or default to improve first, and the scorecard planned in
issue 1401 has no figure for "can a developer build with it".

This EPIC is a pilot: three tasks, a coding agent as the fresh developer, a check that decides, and
one table of results. It also tells us whether the method is worth extending to the other three
tasks of the issue.

## Appetite

**SMALL.** Three tasks, one script, one table. The built documentation, the released package and
the form of an existing runner are reused.

## Kind

development. Use case: a maintainer measures whether a fresh developer can finish a task with the
documentation alone. Scenarios, proposed invariants and risks: `inputs/qa.md`. No model changes.

## Solution outline

A *trial* is one attempt at one task by one fresh developer. In the pilot that is a coding agent in
a new session, with no memory and no added skills.

| The developer gets | The developer does not get |
|---|---|
| The built documentation of the release, as HTML pages in a folder | Our checkout, the examples folder, the hidden checks |
| The task, as a user would state it, and the names the check will call | Any hint which page helps |
| A container (a closed-off environment) with Python, uv, curl and the released toolkit installed | The internet: only the model's service is reachable, and the model's web tools are off |
| For tasks 2 and 3, a small working application to start from | The result of another trial |

The tasks use a subject the documentation never uses, hiring out tools (assumed):

| Task | Done when, over HTTP |
|---|---|
| 1. Serve a first API for a class of the developer's own | a tool is created and read back; a request without a token is refused |
| 2. Add a second class with a reference, and list by it | a tool refers to a depot; listing by one depot gives its tools and no others |
| 3. Restrict who may write one class | the wrong caller's create and change of a depot are refused and nothing is stored; the right caller's succeed; both can still write a tool |

After the session ends, the *hidden check* starts the application the developer left and sends these
requests. It answers yes or no. The session's record then gives the time, the cost, the error
messages met and whether the toolkit's source was opened. A person reads the records once and
writes down the wrong turns.

First the checks are proven without a model: each must pass on our own solution and fail on the
starting point. Then one rehearsal round finds faults in the setting; it does not count. Then
everything is fixed and the counted rounds run.

## Success measure

Measured: for each task, in how many of the counted trials the hidden check said yes, and in how
many of those without opening the source. Inputs: the released toolkit and its built documentation,
three task texts, three hidden checks, the owner's spending limit. Baseline: none for a task of
one's own; for a followed page, the second cold read of 2026-12-04 finished with no stuck point.

The pilot succeeds when the table is filled for all three tasks, and each difficulty met in two or
more trials is named with the page, message or default it points to. **A low score is a good result
of the pilot**, not a failure of it. Not to be used to reach it: a hint in the task text, a changed
page, task or check between counted trials, a dropped bad trial, or a check that knows one solution
only.

## Demo

The owner opens one table: three tasks, "done" as for example "3 of 5", "without opening the
source", median time, cost. Below it stands a short list of repeated difficulties, each with the
place to fix. With one command the owner sees the three checks pass on our solutions and fail on
the starting points, at no cost.

## Key decisions

- **DEC-1** (the owner, 2027-01-02) Model runs cost money. Decided: "30 USD in all, at most 3 USD
  per trial". Our reading: the rehearsal counts in the 30 USD. Because: the estimate is about
  17 USD, and its factor for harder tasks is assumed (`inputs/recheck.md`, "Cost"). So: no
  trial runs without a dated approval record, which also names the account that pays; a trial
  starts only if what is left covers its cap; the rehearsal's real cost is shown before the
  counted rounds.
- **DEC-2** (the owner, 2027-01-02) The model that plays the developer decides the cost and how
  strict the trial is. Decided: "Sonnet 5.6", for all trials. Because: our cost figures come mostly from that
  family, and a stronger model may hide a gap in the pages by guessing well (assumed). Not: a
  comparison of models.
- **DEC-3** (the owner, 2027-01-02) Too few repeats mistake luck for a result; each one costs money.
  Decided: "5 times", that is five counted trials per task. Because: a difficulty that hits half the developers then
  shows with a chance of 97 %. So: results are written as counts, "3 of 5", never as a percentage,
  and no two releases are compared with them.
- **DEC-4** (the owner, 2027-01-02) Issue 1402 wants two or three people to do the tasks too. Asked
  whether people take part in the pilot, the owner said "Nope". Our reading: no people in the
  pilot. So: whether people do the tasks later is not decided, and nothing here promises it.
- **DEC-5** (the owner, 2027-01-02) Easy install (draft pull request 1409) is planned at the same
  time. Asked whether the pilot should wait for it, the owner said "Any time". Our reading: no
  fixed order, so the pilot does not wait. Because: the toolkit is installed beforehand, so 1403
  changes nothing the three tasks measure. So: the pilot uses the latest release on the day of the
  rehearsal, the same for every trial, and records its version.
- **DEC-6** The source cannot be hidden completely: a Python package is installed as source. So it is
  noticed, not prevented: a trial that opened the toolkit's installed code counts as "done, needed
  the source" at best. Because: the issue counts that as a failure of the documentation. So:
  the checkout, GitHub and the checks are kept out by the container, and the installed code by
  reading the session's record.
- **DEC-7** Skillery has a runner for model sessions. We take over its approval row, its cap per run
  and its form of record, not its code. Because: it is fixed to Skillery's own folders, and its
  sessions can read the whole disk, so also the hidden checks (`inputs/recheck.md`). So: one small
  script here. Not: changing Skillery for a pilot; if the method stays, a shared runner is the next
  question.
- **DEC-8** If each task built on the last, one failure would spoil the rest. Each trial does one
  task, and tasks 2 and 3 start from a small application we wrote. Because: every figure then
  speaks of its own task.
- **DEC-9** A task has more than one right solution. The check looks only at what a client sees,
  through the names that the task text gives. For task 3 any refusal that stores nothing is right,
  whatever its status code. Because: the documented way answers 422 or 409, and not 403.
- **DEC-10** The repository is public. The table, the difficulties and the cost go into
  `evidence/`; the full session records stay out of the repository. Because: a record can hold
  paths and credentials of the machine.

## No-gos

- No tasks 4 to 6 of issue 1402. Task 5 waits for issue 1404 and task 6 for issue 1405; task 4 comes
  with the next set if the pilot is worth it.
- No scorecard page; that is issue 1401. The pilot gives it its first figures.
- No fix of a page, message, default or the API. The difficulties are listed; each fix is a change
  of its own, and so is the proof that it helped.
- No trial on a push, in CI or on a schedule, and none without the approval record (DEC-1).
- No human testers in the pilot (DEC-4).
- No measurement of the installation; the toolkit is installed beforehand.
- No comparison of models, releases or other toolkits.
- No change to Skillery and no general framework for trials.
- No search for the misspelt name that gives a traceback. Issue 1407 knows it; if a trial meets it,
  the list names that issue and nothing more.

---

## What Changes

- Three task texts, two starting applications, our three solutions and three hidden checks, in
  `docs/tools/developer_trial/`, which is not part of the published package or the built
  documentation. Our solution of one task is the starting application of the next.
- One small runner that runs a trial in a container under an approval record, and one `make` target
  that proves the checks, the closed container and the limits without a model.
- `evidence/` of this change: the table, the difficulties, the record of cost.
- A page in `docs/modules/ROOT/pages/develop/` only if the method stays; not in the pilot.

## Capabilities

### New Capabilities

- `rp-developer-trial`: what a trial gives the developer, what it keeps out of reach, what decides
  success, and that no trial runs without an approved limit.

### Modified Capabilities

None.

## Impact

- The library, the generator and their users: none.
- The maintainer's machine needs Docker, which is present, and a key of the account that pays,
  which the owner chooses (`design.md`, Open Questions).
- The open changes were searched by title and roadmap row only; none owns this. Draft pull request
  1408 changes the roadmap, so this change leaves `openspec/roadmap.yaml` alone.
