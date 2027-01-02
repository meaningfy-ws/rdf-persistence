> Derives from: [`proposal.md`](proposal.md) (EPIC `developer-trial-pilot`), DEC-1 to DEC-12.

`T/` is `docs/tools/developer_trial/`, `U/` is `tests/unit/tooling/`. `P/`, D-n, the error rows and the
words *gateway*, *meter*, *ledger*, *layer* and *setup mark* are defined in `design.md`.

Four stages, into `develop`. **The order is 1, 2, 4, 3** (D-31): stage 4 came later and keeps its number, but it is
built and merged before stage 3 begins.

| Order | Stage | Gives | Costs |
|---|---|---|---|
| first | 1 | three small tasks whose checks are proven: pass on our solutions, fail on the starts | nothing |
| second | 2 | a closed session with both limits, proven with a stand-in for the model | nothing |
| third | 4 | the larger task, proven in the same way, and a runner that is told which tasks to pay for | nothing |
| last | 3 | the rehearsals, the counted trials, the table | allowance of the owner's Claude plan, at most 30 USD by the price list; needs the owner's token file and word |

Stages 1, 2 and 4 share one full check and one pull request (D-11, D-43).

The riskiest task is 2.2 (it holds INV-1 to INV-3); in stage 4 it is 4.5, because only there text, check and
solution meet. The owner allowed stages 1 and 2 on
2027-01-02. Stage 3 waits for stage 4, for the token file of Q-1 in `design.md`, and for the owner's word.

**Guards for builders** (`AGENTS.md`, pasted into each brief word for word by the lead): never run by
hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice; stop a process by PID
only. Added for this change: **never run `trial.py run`, and never look for, read or print a login, a token or a key.**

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

- [x] 2.1 Write the gateway · D-5 · INV-1 · INV-5 · error rows 5, 9, 12
  Files: `T/gateway.py`; test: `U/test_developer_trial_gateway.py`
  Steps: two pure functions, `refusal(request, size, spent)` and `cost(usage, complete, status,
  reserve)`, and a handler of `http.server` around them. The login comes with each request (D-45). The address
  of the real service is an argument with `api.anthropic.com` as default.
  Done when: the tests show: a request with the fields of `inputs/recheck.md` passes; each refusal of
  D-5 has its own case, an image inside a `tool_result`, a document and an unknown field
  included, answers 400 and leaves a `refused` line with its reason; only
  the headers of D-5 are passed on, the login among them, and a request without a login or with it in the body is refused; a property test: for any
  order of requests and answers within the reserve, the sum never passes 3; an answer that broke
  off costs its reserve; an HTTP error costs 0; the headers of a used-up allowance come back; neither
  the log, the meter nor an answer contains the login.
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
  when one of the ways out is open or the record shows the login; `make check-trials` also prints that another address for
  the model, `pypi.org`, a listener on this machine, the hidden
  check and the login were out of reach, and that the gateway refused and dropped nothing. Without the
  `isolated` option the step fails.
- [x] 2.5 Put the limits around a session · D-6 · D-7 · error rows 1, 2, 3, 4, 7, 8, 13, 15, 16, 23
  Files: `T/trial.py` (`run`); test: `U/test_developer_trial_run.py`
  Steps: `run` as in "Algorithm", and steps 3 and 4 of `prove`, which use a ledger in a temporary
  folder. In the tests the Docker calls go through one function that is replaced, and `P/` is a
  temporary folder.
  Done when: the tests show that without an approval record, with another figure in it, without a token
  file, with one inside a repository or open to others, without an image of the approved release, with 27.10 charged, or with a copy that disagrees, no
  trial starts and nothing is charged; that `started` is on disk before the first container; that a
  round stops after a broken trial, after a file without a token, and after a session that left a login, of which nothing is kept. `make check-trials` shows steps 3 and 4.

## 4. The larger task (free; built and merged before stage 3)

No generator input and no module of the toolkit is touched, only `T/` and its tests. The `impact` lines were not
run: the planning brief keeps GitNexus out, and nothing outside `T/` and `U/` uses these symbols.

- [x] 4.1 Write the text of the larger task · D-33 · DEC-9 · DEC-12 · RISK-15
  Files: `T/tasks/4.md`
  Done when: it holds every address, field, user and role of D-33 and nothing else the check could need; it
  has the closing lines of the other texts; it names no page, setting, class or action of the toolkit.
- [x] 4.2 Write the hidden check of the larger task · D-34 · DEC-9 · RISK-1 · small 150
  Files: `T/check.py`; test: `U/test_developer_trial_check.py`
  Steps: the fourteen steps of D-34 in order; the steps of tasks 1 to 3 do not change. `request`, `document`, `texts`,
  `store`, `require_refused` and the first two steps are used as they are. Three helpers do less than D-34 needs:
  `listed` reads as `ada` only, `store` compares no reference and no day, and `roles_are_given` copies `ada`'s own role.
  Done when: the tests show, against an application in memory that does what the text says: "done"; and "not
  done", each at its own step, when somebody without a role can read a hive or its comments; when a role counts in
  another association too; when the visitor can give a role; when the keeper cannot create a hive; when a hive
  without an apiary or a treatment with the day "soon" is stored; when the inspector can create; when the visitor
  can change; when the inspector cannot comment; when the visitor can comment; when a comment names another writer;
  when a comment shows on another hive. The tests of tasks 1 to 3 pass unchanged. Two tests are marked with the
  scenarios "A role that may too much or too little is not done" and "A comment shows its text and its writer".
- [x] 4.3 Name the tasks that a round may pay for · D-36 · DEC-11 · error row 18 · small 15
  Files: `T/trial.py`; test: `U/test_developer_trial_run.py`
  Done when: the tests show: `--tasks 1,3` runs these two and charges nothing for task 2, also when task 2 misses
  a trial; without the list, and with an empty or unknown one, nothing starts, nothing is
  charged and the usage line is printed; "… are missing" counts the named tasks only. The first is marked with the scenario "Only
  the named tasks are paid for".
- [x] 4.4 Let a task start from nothing · D-32 · INV-2 · small 20
  Files: `T/ledger.py`, `T/trial.py`; tests: `U/test_developer_trial_ledger.py`, `U/test_developer_trial_prove.py`, `U/test_developer_trial_run.py`
  Steps: `STARTS` in `ledger.py`; `setup_mark`, `run_trial` and `prove` read it in place of `range(int(task))`;
  `START_FAILS_AT` gets task 4 with `application starts`.
  Done when: the tests show: the session and the check of task 4's start get a volume without any layer (marked with
  the scenario "The larger task starts from nothing"); `prove` checks
  our solution of task 4 from layer 4 alone; the mark of task 4 changes with its text and with a shared file, and not with
  a file of `T/apps/0`; tasks 1 to 3 get the layers they had; `--tasks 1,3` also charges nothing for task 4, and the 9 USD of D-29
  do not count a rehearsal of task 4. `make check-trials` fails for task 4, because layer 4 is
  not there yet (red).
- [x] 4.5 Solve the larger task by the documented way · D-32 · D-34 · DEC-6 · small 140
  Files: `T/apps/4/pyproject.toml`, `T/apps/4/models/bees.yaml`, `T/apps/4/app.py`, `T/apps/4/print_token.py`
  Steps: one schema with the association as tenant, its access record, `Apiary`, `Hive` and `Treatment`; the roles as
  `rp_policy`; the import of `rp_discussion`; the generated roles file as `rules` of `install_service`. In-memory test
  doubles, as layer 1. Use only what the pages show; name each page used in the report. `inputs/recheck.md`, "It can be
  solved by the documented way", shows that this is enough.
  Done when: `make check-trials` is green for all four tasks: our solution of task 4 passes, and its start fails at
  `application starts`. With the role `visitor` allowed to comment, and then with `inspector` allowed to change records
  (tried by hand, not committed), the check says "not done" at `visitor's comment is refused` and `reader's write is
  refused`.

## 3. The pilot (paid; the lead runs it, no builder; after stage 4)

**Leak search**, before each commit of this stage, over the files that exist. It must find nothing:
`grep -nE '/home/|/Users/|sk-ant|[A-Za-z0-9._-]+@[A-Za-z0-9-]+\.[A-Za-z]' evidence/approval.json evidence/runs.jsonl evidence/results.md evidence/decisions-log.md inputs/qa.md`.
Names of people are looked for by reading.

- [ ] 3.1 Record the approval and prepare the release of the day · DEC-1 · DEC-5 · D-7 · D-10
  Files: `evidence/approval.json`
  Steps: the owner has switched extra usage ("usage credits") off or capped it, because work beyond the allowance is
  otherwise billed, has made the token with `claude setup-token` in a terminal outside Orca, because agents can read the
  terminals of Orca, and has put it in the file `~/.config/rp-developer-trial/token`, in this way:
  1. make the file, empty and closed to others:
     `mkdir -p -m 700 ~/.config/rp-developer-trial && install -m 600 /dev/null ~/.config/rp-developer-trial/token`
  2. open it with plain `nano`, which keeps no copy, and paste the token, so that the token is never part of a command;
  3. check it: `stat -c '%a %U' ~/.config/rp-developer-trial/token` must print `600` and the owner's user name.

  The token is the only line of the file: a terminal may break the long line on copying, and a file with a second
  line is refused. The owner closes that terminal window afterwards, because the command prints the token there. The owner also finds the place where such a
  token is revoked, before the first session: the documentation that we read does not name it, and we know of none to name here. The lead asks for
  the owner's word on each of these points and opens nothing; this takes the place of the workspace check of D-19.
  Read the price list again (RISK-10),
  write the record (`{"date": "<text>", "account": "subscription login", "release": "<x.y.z>", "model": "claude-sonnet-5-6", "trial_usd": 3, "pilot_usd": 30}`),
  run `prepare` with the latest release, then `make check-trials RELEASE=<that release>`. Leak search.
  Done when: the record is committed with the owner's words in `inputs/qa.md`, and `make check-trials`
  passes on that release. If the documented way no longer solves a task, stop.
- [ ] 3.2 Rehearse and decide what is repeated · DEC-1 · DEC-11 · D-31 · D-35 · RISK-1 · RISK-2 · RISK-9 · RISK-13 · RISK-15 · RISK-16 · error rows 4, 6, 12, 19, 20, 21, 22, 23
  Files: `evidence/runs.jsonl`, `evidence/decisions-log.md`
  Steps:
  1. Once the owner has said that their steps of 3.1 are done (D-52): `run --token-file ~/.config/rp-developer-trial/token --tasks 1 --rehearsal`,
     alone (D-50): it is also the first real answer through the gateway; if
     it breaks, stop (error row 6). Read in its record and meter that nothing was refused or dropped, and ask the owner how much of the
     allowance it used (RISK-16). Only if it went well, `run --token-file ~/.config/rp-developer-trial/token --tasks 2,3 --rehearsal`, all within the 9 USD of D-29. Read the three records and meters for faults of ours. A repair is
     committed, proven with `make check-trials RELEASE=<the approved release>`, and rehearsed again.
  2. Apply D-35, write its one line in the decisions log, and show the owner the cost, the decision, each marked command,
     each reading of the source without a mark, and each rehearsal set aside by name with its reason. Go on without
     waiting: step 3 is needed in both cases.
  3. `run --token-file ~/.config/rp-developer-trial/token --tasks 4 --rehearsal`. Read its record in the same way; one repeat at most, then ask the owner (D-31). If it ended by `limit` or `time`, stop and
     bring Q-2 to the owner with its figures (error row 19).
  4. Leak search after each round.
  Done when: each task that will be counted has a rehearsal with the current mark that did not break; the line of
  D-35 is committed; the owner has been shown the real cost and what the counted trials would cost (five times
  task 4, or five times all four), and has answered. No counted trial starts before that answer.
- [ ] 3.3 Run the counted trials · DEC-3 · DEC-11 · DEC-12 · D-37 · INV-2 · error rows 17, 21
  Files: `evidence/runs.jsonl`
  Steps: five rounds of `run --token-file ~/.config/rp-developer-trial/token --tasks 4`, or with `--tasks 1,2,3,4` if the agent struggled; after each, leak search and
  commit. Nothing in `T/` changes.
  Done when: each of these tasks has five counted trials that did not break, or the limit is reached.
- [ ] 3.4 Write the table and the difficulties · DEC-6 · DEC-10 · DEC-11 · D-9 · INV-5 · RISK-14
  Files: `evidence/results.md`
  Steps: first search all records once more, because the last run may have been interrupted: `grep -rl 'sk-ant-oat' P/trials`, with the
  folder that `P/` stands for, must name no file; if it does, error row 23. Look with `ls /var/lib/systemd/coredump` for a core
  of `claude` from the days of the trials; if there is one, the owner deletes it as root (D-53). Read each counted record once, and the rehearsal of each small task that was not repeated: confirm or drop each source candidate, and look for a reading
  of the source that has no mark; read every "no" against the application left. If a "no" was our
  fault, say so beside the figure and change no figure. For each "yes" of task 4, look whether the application
  left uses the toolkit, and say how many do not. Name each difficulty met in two or more
  trials with its page, message or default; for the misspelt name, name issue 1407 only. Leak search.
  Done when: the table of the Demo is filled for four tasks, with the number of broken and set-aside
  trials; a small task that was not repeated reads "1 rehearsal, done", with "source opened" added where a person found
  it, and is never written as "1 of 1". The owner reads the table (`@manual`); then `P/` and the images are removed, and the owner
  revokes the token at the place found in 3.1, says that it is done, and deletes `~/.config/rp-developer-trial/token`.

## Verification

- Each task: `uv run pytest <its test file>` where it has one, `make lint`, `make check-quality`.
- Stages 1, 2 and 4, by the lead: `make check-trials` (it needs the image: `trial.py prepare <release>` first, for the
  release in `VERSION`); `make scenario-map` after the tests have their
  markers; `make check-all` once before the pull request. At the end of stage 2, and again of stage 4, the last with code:
  `make check-map CHANGE=developer-trial-pilot`, so that every scenario of the spec has a marked test.
- Stage 3: `make check-spec`. No trial runs in CI.
- The scenarios of `features/developer-trial.feature` are shown by the tests and by `make check-trials`
  as the comments there say; the two of stage 3 are by hand.
