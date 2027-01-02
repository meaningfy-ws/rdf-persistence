> Derives from: [`proposal.md`](proposal.md) (EPIC `developer-trial-pilot`), DEC-1 to DEC-10.

`T/` is `docs/tools/developer_trial/`, `U/` is `tests/unit/tooling/`. `P/`, D-n, the error rows and the
words *gateway*, *meter*, *ledger*, *layer* and *setup mark* are defined in `design.md`.

Three stages, one pull request each into `develop`, in this order:

| Stage | Gives | Costs |
|---|---|---|
| 1 | three tasks whose checks are proven: pass on our solutions, fail on the starts | nothing |
| 2 | a closed session with both limits, proven with a stand-in for the model | nothing |
| 3 | the rehearsal, the counted trials, the table | at most 30 USD; needs the owner's workspace, key file and word |

The riskiest task is 2.2 (it holds INV-1 to INV-3). The owner allowed stages 1 and 2 on
2027-01-02. Stage 3 waits for the workspace and the key file of Q-1 in `design.md`, and for the owner's word.

**Guards for builders** (`AGENTS.md`, pasted into each brief word for word by the lead): never run by
hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice; stop a process by PID
only. Added for this change: **never run `trial.py run`, and never look for, read or print a key.**

## 1. Three tasks and their proven checks

- [x] 1.1 Write the three task texts · D-2 · DEC-9
  Files: `T/tasks/1.md`, `T/tasks/2.md`, `T/tasks/3.md`
  Done when: each text has the goal, "What we will call" with exactly the names of D-2 that its task
  needs, and the closing lines of D-2; none names a page, a setting or a class of the toolkit.
- [x] 1.2 Write the hidden checks · D-3 · DEC-9 · error rows 10, 14
  Files: `T/check.py`; test: `U/test_developer_trial_check.py`
  Steps: `check.py <task>` with the steps of D-3 in order, one JSON line at the end, exit 0 for yes
  and no alike, exit 2 for an error of its own. The requests go through one function that a test
  can replace.
  Done when: the tests show: a 422, a 409 and a 403 that store nothing all count as refused; a 403
  that stores, and a 500, do not; a solution that also refuses tools from `sam` fails at `both write
  tools`; a list with one tool too many fails; a check out of time prints the step it was at.
- [x] 1.3 Build the image · D-4 · D-10 · error row 13
  Files: `T/Dockerfile`, `T/trial.py` (`prepare`)
  Steps: as D-4 and D-10, with the command line pinned to 2.1.358 and the build folder in `P/`.
  Done when: `trial.py prepare 0.44.0` ends well, and in the image with `--network none`
  `claude --version` says 2.1.358, `uv run rp-generate --help` answers, and `/docs` holds the first
  tutorial.
- [x] 1.4 Write the proof of the checks · D-1 · D-3 · DEC-10
  Files: `T/trial.py` (`prove`), `Makefile` (`check-trials`); test: `U/test_developer_trial_prove.py`
  Steps: for each task copy the layers, generate if they hold a model, and run the check on the
  solution and on the start, each in a container with no network. The Docker calls go through one
  function that a test can replace. `make check-trials RELEASE=<release>` runs `prove <release>`
  (D-10); it is not in `CHECKS`, because it needs the image.
  Done when: the test, marked with the scenario "The checks are proven without a model", shows that
  `prove` fails when a solution fails, when a start passes and when a start fails at another step;
  `make check-trials` runs and fails, because the layers are not there yet (red).
- [x] 1.5 Write the blank start and the first model · D-1 · DEC-8 · small 50
  Files: `T/apps/0/pyproject.toml`, `T/apps/1/pyproject.toml`, `T/apps/1/models/hire.yaml`
  Steps: layer 0 has the dependencies `rdf-persistence` and `uvicorn` only; layer 1 adds the
  `[tool.rp-generate]` table. The model has `Tool`, `Branch` as tenant and `BranchAccess` as its
  access record. Use only what the pages show.
  Done when: in the image without a network, `uv run rp-generate` ends well on layer 1 copied over layer 0.
- [x] 1.6 Serve the first solution · D-1 · D-2 · small 45
  Files: `T/apps/1/app.py`, `T/apps/1/print_token.py`
  Steps: on the toolkit's in-memory test doubles, as `tutorials/first-api.adoc` shows.
  Done when: `make check-trials` prints for task 1 "passes on our solution" and "fails on the start at
  application starts".
- [x] 1.7 Add the layers of tasks 2 and 3 · D-1 · D-2 · DEC-6 · small 60
  Files: `T/apps/2/models/hire.yaml`, `T/apps/3/app.py`
  Steps: layer 2 adds `Depot` and the optional slot `depot`. Layer 3 adds the rule on `Depot` of
  `howto/access.adoc`, "Enforce your own rules on aggregate writes", comparing the caller's IRI.
  Done when: `make check-trials` is green: three solutions pass, and the starts fail at the steps D-3
  names. The start of task 3 is layer 3 without the rule, so the rule is shown to decide.

## 2. A closed session that cannot pass its limits

- [x] 2.1 Write the gateway · D-5 · INV-1 · INV-5 · error rows 5, 9, 12, 16
  Files: `T/gateway.py`; test: `U/test_developer_trial_gateway.py`
  Steps: two pure functions, `refusal(request, size, spent)` and `cost(usage, complete, status,
  reserve)`, and a handler of `http.server` around them. The key comes from `/run/key`. The address
  of the real service is an argument with `api.anthropic.com` as default.
  Done when: the tests show: a request with the fields of `inputs/recheck.md` passes; each refusal of
  D-5 has its own case, an image inside a `tool_result`, a document and an unknown field
  included, answers 400 and leaves a `refused` line with its reason; only
  the headers of D-5 are passed on, with the key in place of the made-up one; a property test: for any
  order of requests and answers within the reserve, the sum never passes 3; an answer that broke
  off costs its reserve; an HTTP error costs 0; with a made-up key that holds a line break, neither
  the log nor an answer contains the key.
- [x] 2.2 Write the rules of the ledger · D-6 · D-8 · INV-1 · INV-2 · INV-3 · INV-5 · error rows 3, 7, 8, 15, 17
  Files: `T/ledger.py`; test: `U/test_developer_trial_ledger.py`
  Steps: pure functions over the lines read: charged sum; may this trial start, and why not; charge
  from a meter; setup mark. Writing only appends.
  Done when: a property test: for any sequence of started, finished and broken trials the sum never
  passes 30; the worked example of D-6; no counted trial without a rehearsal of the same mark, nor a
  sixth of one mark; trials of an older mark do not count; a copy that is not the beginning of the
  ledger stops the start; a line with another field is refused.
- [x] 2.3 Write how a trial ended · D-8 · DEC-6
  Files: `T/ledger.py`; test: as 2.2
  Steps: two pure functions, the outcome from the session's end, the meter and the check, and the
  source candidates from a session record.
  Done when: each row of D-8's table has a test, and so has a session stopped by time in the middle
  of an answer (`not done`), one that ended with an error while a request had no answer (`broken`),
  an exit code 0 with `is_error: true` (an error) and one that ended normally after a refused request of its own (what the
  check says); a command with `/opt/venv` is a candidate, the same path in an error message is not.
- [x] 2.4 Run one session, closed · D-4 · INV-4 · error rows 11, 12
  Files: `T/trial.py`, `T/stub_model.py`; test: `U/test_developer_trial_prove.py`
  Steps: one function runs agent and gateway and always removes both; `prove` calls it with the stub
  as the real service (step 2 of "Algorithm").
  Done when: the test, marked with the scenario "The session is closed", shows that the agent's
  container joins the isolated network only and mounts only the work volume, and that `prove` fails
  when one of the four is reached; `make check-trials` also prints that `pypi.org`, a listener on this machine, the hidden
  check and the key file were out of reach, and that the gateway refused and dropped nothing. Without the
  `isolated` option the step fails.
- [x] 2.5 Put the limits around a session · D-6 · D-7 · error rows 1, 2, 3, 4, 7, 8, 13, 15
  Files: `T/trial.py` (`run`); test: `U/test_developer_trial_run.py`
  Steps: `run` as in "Algorithm", and steps 3 and 4 of `prove`, which use a ledger in a temporary
  folder. In the tests the Docker calls go through one function that is replaced, and `P/` is a
  temporary folder.
  Done when: the tests show that without an approval record, with another figure in it, without a key
  file, with a key file inside the repository, without an image of the approved release, with 27.10 charged, or with a copy that disagrees, no
  trial starts and nothing is charged; that `started` is on disk before the first container; that a
  round stops after a broken trial. `make check-trials` shows steps 3 and 4.

## 3. The pilot (paid; the lead runs it, no builder)

**Leak search**, before each commit of this stage, over the files that exist. It must find nothing:
`grep -nE '/home/|/Users/|sk-ant|[A-Za-z0-9._-]+@[A-Za-z0-9-]+\.[A-Za-z]' evidence/approval.json evidence/runs.jsonl evidence/results.md inputs/qa.md`.
Names of people are looked for by reading.

- [ ] 3.1 Record the approval and prepare the release of the day · DEC-1 · DEC-5 · D-7 · D-10
  Files: `evidence/approval.json`
  Steps: after the owner has answered Q-1 and made the key file, read the price list again (RISK-10) and check the workspace's defaults (D-19),
  write the record (`{"date": "<text>", "account": "<text>", "release": "<x.y.z>", "model": "claude-sonnet-5-6", "trial_usd": 3, "pilot_usd": 30}`),
  run `prepare` with the latest release, then `make check-trials RELEASE=<that release>`. Leak search.
  Done when: the record is committed with the owner's words in `inputs/qa.md`, and `make check-trials`
  passes on that release. If the documented way no longer solves a task, stop.
- [ ] 3.2 Rehearse · DEC-1 · RISK-1 · RISK-2 · RISK-9 · error rows 6, 12
  Files: `evidence/runs.jsonl`
  Steps: one rehearsal round. The first trial is also the first real answer through the gateway; if
  it breaks, stop (error row 6). Read the three records and meters for faults of ours. A repair is
  committed, proven with `make check-trials RELEASE=<the approved release>`, and rehearsed again. Leak search.
  Done when: each task has a rehearsal that did not break; the owner has been shown its real cost and
  what the counted trials would cost (five times the round). If that passes 30 USD in all, the owner
  decides first.
- [ ] 3.3 Run the counted trials · DEC-3 · INV-2 · error row 17
  Files: `evidence/runs.jsonl`
  Steps: five rounds; after each, leak search and commit. Nothing in `T/` changes.
  Done when: each task has five counted trials that did not break, or the limit is reached.
- [ ] 3.4 Write the table and the difficulties · DEC-6 · DEC-10 · D-9 · INV-5
  Files: `evidence/results.md`
  Steps: read each counted record once: confirm or drop each source candidate, and look for a reading
  of the source that has no mark; read every "no" against the application left. If a "no" was our
  fault, say so beside the figure and change no figure. Name each difficulty met in two or more
  trials with its page, message or default; for the misspelt name, name issue 1407 only. Leak search.
  Done when: the table of the Demo is filled for three tasks, with the number of broken and set-aside
  trials. The owner reads the table (`@manual`); then `P/`, the images and the key are removed.

## Verification

- Each task: `uv run pytest <its test file>` where it has one, `make lint`, `make check-quality`.
- Stages 1 and 2, by the lead: `make check-trials`; `make scenario-map` after the tests have their
  markers; `make check-all` once before the pull request. At the end of stage 2, the last with code:
  `make check-map CHANGE=developer-trial-pilot`, so that every scenario of the spec has a marked test.
- Stage 3: `make check-spec`. No trial runs in CI.
- The scenarios of `features/developer-trial.feature` are shown by the tests and by `make check-trials`
  as the comments there say; the last one is by hand.
