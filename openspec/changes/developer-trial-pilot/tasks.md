> Derives from: [`proposal.md`](proposal.md) (EPIC `developer-trial-pilot`), DEC-1 to DEC-10.

`T/` is `docs/tools/developer_trial/`, `U/` is `tests/unit/tooling/`. D-n, the error rows and the
words *gateway*, *meter*, *ledger*, *layer* and *setup mark* are defined in `design.md`.

Three stages, one pull request each into `develop`, in this order:

| Stage | Gives | Costs |
|---|---|---|
| 1 | three tasks whose checks are proven: pass on our solutions, fail on the starts | nothing |
| 2 | a closed session with both limits, proven with a stand-in for the model | nothing |
| 3 | the rehearsal, the counted trials, the table | at most 30 USD; needs the owner's choice of account |

The riskiest task is 2.2 (it holds INV-1). Stages 1 and 2 do not wait for the owner. Stage 3 waits
for the answer to Q-1 of `design.md`.

**Guards for builders** (`AGENTS.md`, pasted into each brief word for word by the lead): never run by
hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice; stop a process by PID
only. Added for this change: **never run `trial.py run`, and never look for, read or print a key.**

## 1. Three tasks and their proven checks

- [ ] 1.1 Write the blank start and the first solution · D-1 · D-2 · DEC-8
  Files: `T/apps/0/pyproject.toml`, `T/apps/1/app.py`, `T/apps/1/models/hire.yaml`; test:
  `U/test_developer_trial_apps.py`
  Steps: layer 0 is a `pyproject.toml` with the dependencies `rdf-persistence` and `uvicorn` only.
  Layer 1 serves `Tool`, with `Branch` as tenant and `BranchAccess` as its access record, on the
  toolkit's in-memory test doubles, as `tutorials/first-api.adoc` shows. Use only what the pages show.
  Done when: the test generates layer 1 in a temporary folder without an error.
- [ ] 1.2 Add the token script and the generate table of the first solution · D-2 · small 20
  Files: `T/apps/1/sign_token.py`, `T/apps/1/pyproject.toml`; test: as 1.1
  Done when: the test starts the generated application in-process, and a token for `ada` creates a
  branch and a tool while a request without a token gets 401.
- [ ] 1.3 Add the layers of tasks 2 and 3 · D-1 · D-2 · DEC-6 · small 60
  Files: `T/apps/2/models/hire.yaml`, `T/apps/3/app.py`; test: as 1.1
  Steps: layer 2 adds `Depot` and the slot `depot`. Layer 3 adds the rule on `Depot` of
  `howto/access.adoc`, "Enforce your own rules on aggregate writes", comparing the caller's IRI.
  Done when: in the test the wrong caller's depot is refused with layer 3 and stored without it.
- [ ] 1.4 Write the three task texts · D-2 · DEC-9
  Files: `T/tasks/1.md`, `T/tasks/2.md`, `T/tasks/3.md`
  Done when: each text has the goal, "What we will call" with exactly the names of D-2 that its task
  needs, and the closing lines of D-2; none names a page, a setting or a class of the toolkit.
- [ ] 1.5 Write the hidden checks · D-3 · DEC-9 · error rows 10, 14
  Files: `T/check.py`; test: `U/test_developer_trial_check.py`
  Steps: `check.py <task>` with the steps of D-3 in order, one JSON line at the end, exit 0 for yes
  and no alike, exit 2 for an error of its own. The requests go through one function that a test
  can replace.
  Done when: the tests show: a 422, a 409 and a 403 that store nothing all count as refused; a 403
  that stores, and a 500, do not; a solution that also blocks tools fails at `both write tools`; a
  list with one tool too many fails.
- [ ] 1.6 Build the image · D-4 · D-10 · error row 13
  Files: `T/Dockerfile`, `T/trial.py` (`prepare`), `.gitignore` (only if the build folder needs it)
  Steps: as D-4 and D-10, with the command line pinned to 2.1.358 and the build folder outside the
  repository.
  Done when: `trial.py prepare 0.44.0` ends well, and in the image with `--network none`
  `uv run rp-generate` works on layers 0 and 1, `claude --version` says 2.1.358, and `/docs` holds the
  first tutorial.
- [ ] 1.7 Prove the checks in the container · D-3 · DEC-10
  Files: `T/trial.py` (`prove`), `Makefile` (`check-trials`)
  Steps: for each task run the check on the solution and on the start, each in a container with no
  network. `make check-trials` runs `prove`; it is not in `CHECKS`, because it needs the image.
  Done when: `make check-trials` prints three "passes on our solution" and three "fails on the
  start at <step>", with the steps of D-3; with the rule taken out of layer 3 it fails.

## 2. A closed session that cannot pass its limits

- [ ] 2.1 Write the gateway · D-5 · INV-1 · error rows 5, 9, 12
  Files: `T/gateway.py`; test: `U/test_developer_trial_gateway.py`
  Steps: two pure functions, `refusal(request, size, spent)` and `cost(usage, complete, status,
  reserve)`, and a handler of `http.server` around them. The key comes from `/run/key`. The address
  of the real service is an argument with `api.anthropic.com` as default.
  Done when: the tests show each refusal of D-5 by its own case; a property test: for any order of
  requests and answers within the reserve, the sum never passes 3; an answer that broke off costs
  its reserve; an HTTP error costs 0.
- [ ] 2.2 Write the rules of the ledger · D-6 · D-8 · INV-1 · INV-2 · INV-3 · INV-5 · error rows 1, 3, 7, 8
  Files: `T/ledger.py`; test: `U/test_developer_trial_ledger.py`
  Steps: pure functions over the lines read: charged sum, may this trial start and why not, charge
  from a meter, outcome of D-8, setup mark, source candidates. Writing only appends.
  Done when: a property test: for any sequence of started, finished and broken trials the sum never
  passes 30; the worked example of D-6; each row of D-8's table; no counted trial without a
  rehearsal of the same mark, nor a sixth; a line with another field is refused; a path in an error
  message is no source candidate, a command that reads it is.
- [ ] 2.3 Run one session, closed · D-4 · INV-4 · error rows 11, 12
  Files: `T/trial.py`, `T/stub_model.py`
  Steps: one function runs agent and gateway and always removes both; `prove` calls it with the stub
  as the real service (step 2 of "Algorithm").
  Done when: `make check-trials` also prints that `pypi.org`, a listener on this machine, the hidden
  check and the key file were out of reach, and that the gateway refused nothing. Without the
  `isolated` option the step fails.
- [ ] 2.4 Put the limits around a session · D-6 · D-7 · D-8 · error rows 1, 2, 3, 4, 7, 8, 13, 14
  Files: `T/trial.py` (`run`); test: `U/test_developer_trial_run.py`
  Steps: `run` as in "Algorithm", and steps 3 and 4 of `prove`. In the tests the Docker calls go
  through one function that is replaced.
  Done when: the tests show that without an approval record, with another figure in it, without a key
  file, with a key file or a records folder inside the repository, or with 27.10 charged, no Docker
  command is called; that `started` is on disk before the first one; that a round stops after a
  broken trial. `make check-trials` shows steps 3 and 4.

## 3. The pilot (paid; the lead runs it, no builder)

- [ ] 3.1 Record the approval and prepare the release of the day · DEC-1 · DEC-5 · D-7 · D-10
  Files: `evidence/approval.json`
  Steps: after the owner has answered Q-1 and made the key file, read the price list again (RISK-10),
  run `prepare` with the latest release, then `make check-trials`.
  Done when: the record is committed with the owner's words in `inputs/qa.md`, and `make check-trials`
  passes on that release. If the documented way no longer solves a task, stop.
- [ ] 3.2 Rehearse · DEC-1 · RISK-1 · RISK-2 · RISK-9 · error row 6
  Files: `evidence/runs.jsonl`
  Steps: one rehearsal round. The first trial is also the first real answer through the gateway; if
  it breaks, stop (error row 6). Read the three records for faults of ours. A repair is committed,
  proven with `make check-trials`, and rehearsed again.
  Done when: each task has a rehearsal that did not break; the owner has been shown its real cost and
  what the counted trials would cost. If that passes 30 USD in all, the owner decides first.
- [ ] 3.3 Run the counted trials · DEC-3 · INV-2
  Files: `evidence/runs.jsonl`
  Steps: five rounds; the ledger is committed after each. Nothing in `T/` changes.
  Done when: each task has five counted trials that did not break, or the limit is reached.
- [ ] 3.4 Write the table and the difficulties · DEC-6 · DEC-10 · D-9 · INV-5
  Files: `evidence/results.md`
  Steps: read each counted record once; confirm or drop each source candidate; read every "no"
  against the application left. If a "no" was our fault, say so beside the figure and change no
  figure. Name each difficulty met in two or more trials with its page, message or default; for
  the misspelt name, name issue 1407 only. Before the commit run
  `grep -nEi '/home/|/Users/|sk-ant|[a-z0-9._-]+@[a-z0-9-]+\.[a-z]' evidence/approval.json evidence/runs.jsonl evidence/results.md`.
  Done when: the table of the Demo is filled for three tasks, with the number of broken trials, and the
  search finds nothing. The owner reads the table (`@manual`); then the records folder, the images and
  the key are removed.

## Verification

- Each task: `uv run pytest <its test file>`, `make lint`, `make check-quality`.
- Stages 1 and 2, by the lead: `make check-trials`; `make scenario-map` after the tests have their
  markers; `make check-all` once before the pull request.
- Stage 3: `make check-spec`. No trial runs in CI.
- The scenarios of `features/developer-trial.feature` are shown by the tests and by `make check-trials`
  as the comments there say; the last one is by hand.
