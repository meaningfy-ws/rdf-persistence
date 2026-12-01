## ADDED Requirements

### Requirement: The test queue shares a machine's core slots among one user's runs

The test queue (`python -m rdf_persistence.testkit.run_queue -- <command>`) SHALL share the
machine's core slots (the cores minus 3 on a machine of more than 6 cores, else the cores) among
the queued runs of one user across every repository on the machine. A run with `-n @workers` SHALL
take the free slots except two, which it SHALL always leave free, and SHALL start once it holds 4
slots (the slots less two, at least 1, on a machine of fewer) and memory for as many workers, or as
soon as no other run holds a slot. Any other run SHALL hold `TEST_QUEUE_SLOTS` slots (default 1)
and, when `TEST_QUEUE_MB` is set, start only once that much memory is available beyond the
reservations of the other runs, unless no other run holds a slot. A run with `-n @workers` and
`TEST_QUEUE_SLOTS=<min>-<max>` SHALL take up to `<max>` slots (the two reserved ones included),
limited by the free slots and the memory, start once it holds `<min>` or when no other run holds a
slot, and run on as many workers as slots it holds. The worker count of a run with `-n @workers`
SHALL be the number of core slots the run holds (at most the slots less the two it leaves free), and
no more than the available memory, less the reservations of the other runs, divided by
`PYTEST_WORKER_MB` (default 1536), at least 1, counted when the run leaves the queue; `PYTEST_N`
SHALL override it and SHALL be the number of slots the run holds. One run SHALL collect slots at a
time, and a run that cannot start SHALL hold no slot while it waits. Two queued runs in the same
working folder SHALL NOT run at the same time. A run that waits SHALL say once whose runs hold what
it waits for (folder, command, process, start time), and, when it starts, how long it waited.
Everything a run holds SHALL be released when it ends, however it ends, and the run SHALL exit with
its command's status.

#### Scenario: a container run and a lane side by side
- **GIVEN** 20 cores, 40 GB available, and a run of `TEST_QUEUE_SLOTS=2-6` reserving 3072 MB (a
  container lane) running in one folder
- **WHEN** a run with `-n @workers` starts in another folder
- **THEN** it starts without waiting, pytest starts 13 workers, and two slots stay free

#### Scenario: a narrow run beside a wide one
- **GIVEN** 20 cores, 40 GB available, and a run with `-n @workers` running alone in one folder
- **WHEN** a run of `TEST_QUEUE_SLOTS=2-6` starts in another folder
- **THEN** it starts without waiting

#### Scenario: a narrow run beside a waiting wide one
- **GIVEN** 20 cores and queued runs holding all but 5 slots, and a run with `-n @workers` waiting
  for its 4 slots and the 2 it leaves free
- **WHEN** a run of `TEST_QUEUE_SLOTS=2-6` starts in another folder
- **THEN** it starts without waiting

#### Scenario: two sessions start a lane
- **GIVEN** a session's run with `-n @workers` that holds every slot but the two it leaves free
- **WHEN** another session of the same user starts a run with `-n @workers` in another repository
  on the same machine
- **THEN** the second prints `waiting for the test queue:` with the first run's folder and its
  command, once, and starts only after the first run ends

#### Scenario: the same folder
- **GIVEN** a queued run in a folder
- **WHEN** another queued run starts in the same folder
- **THEN** it waits for the first, naming it, although slots are free

#### Scenario: a run is killed
- **GIVEN** a queued run that holds slots
- **WHEN** its process is killed
- **THEN** the next waiting run starts without any manual clean-up

#### Scenario: the worker count
- **GIVEN** a machine with 20 cores, 40 GB available, no `PYTEST_N` and no other queued run
- **WHEN** a run with `-n @workers` leaves the queue
- **THEN** pytest starts 15 workers (the 17 slots less the two a wide run leaves free)

#### Scenario: little memory available
- **GIVEN** a machine with 20 cores, 12 GB available, no `PYTEST_N` and no other queued run
- **WHEN** a run with `-n @workers` leaves the queue
- **THEN** pytest starts 8 workers, and the run says so

### Requirement: The planner runs what a project's classifier selects, the same way every time

The changed-tests planner (`rdf_persistence.testkit.changed_tests`) SHALL list the paths changed
against its base (`BASE`, default `develop`): committed, uncommitted, untracked and deleted, both
sides of a rename, each path as it is. It SHALL hand each path to the project's classifier and make
the pytest runs the selections call for: the selected folders and the selection by recorded
execution in parallel, on at most `PYTEST_CHANGED_N` workers (default: the layout's
`default_workers`; `PYTEST_N` is ignored),
and a selection of test files alone on one process. The same changes and the same selection data
SHALL give the same plan, and selecting SHALL NOT change the recorded data. The selection data
SHALL count as absent, with the message the testkit publishes for the case, when its file is
missing or damaged or the installed packages differ from those the seed recorded. A path whose
classification gives a fallback reason, or a selected folder that does not exist, SHALL make the
planner run no test and exit 75 (run the project's full fast suite), naming each reason by its
path; a changed file that no longer exists SHALL be dropped without a reason. A hint SHALL go to
stderr and SHALL NOT be a fallback. The planner SHALL exit 0 when its runs pass or there is
nothing to run, with pytest's status 1, 2 or 4 as it is, and with 2 for pytest's 3.

#### Scenario: no changed path
- **GIVEN** a branch equal to its merge base with the base and a clean working tree
- **WHEN** the planner runs
- **THEN** it runs no test, says that there is nothing to run, and exits 0

#### Scenario: the same plan twice
- **GIVEN** a classifier, selection data and a set of changed paths
- **WHEN** the plan is made twice
- **THEN** both plans are the same, and the selection data is unchanged

#### Scenario: a fallback reason
- **GIVEN** a classifier that gives a fallback reason for a changed path
- **WHEN** the planner runs
- **THEN** no pytest runs, stderr names the path and its reason, and the planner exits 75

#### Scenario: selection data recorded under other packages
- **GIVEN** selection data whose recorded packages differ from the installed ones
- **WHEN** the planner runs
- **THEN** it plans as without selection data, and the message names the changed packages

### Requirement: A bad worker count is a usage error

A `PYTEST_CHANGED_N` that is not an integer of at least 1 SHALL end the changed-tests planner with
exit status 2 and one line naming the value, before any git call and before any test runs.

#### Scenario: a bad count
- **WHEN** `PYTEST_CHANGED_N` is `abc`, `0`, `-1` or `2.5` and the planner runs
- **THEN** it prints `PYTEST_CHANGED_N must be a positive integer, got '<value>'` and exits 2

### Requirement: The planner prints its hints before its fallback reasons

When the changed-tests planner falls back, it SHALL print its hints (such as `make test-seed` when
no selection data exists) before the fallback reasons.

#### Scenario: a package file changed without selection data
- **GIVEN** a worktree without selection data
- **WHEN** a theme file and one shared file change and the planner runs
- **THEN** stderr names `make test-seed` and then the fallback reason, and the planner exits 75

### Requirement: The seed swaps its data in only when its run completed

The testkit's seed (`rdf_persistence.testkit.selection_data`) SHALL record which code each test
executed (pytest-testmon) and SHALL replace the selection data with what its run recorded only when
the run completed (pytest exit 0 or 1), in one step, leaving one readable file, so that a reader
never sees partial data. A run that is interrupted (a signal counts as 128 plus its number, a
keyboard interrupt as 130), or whose command cannot start (127), SHALL swap nothing: the earlier
data SHALL stay, the run's own data SHALL be deleted, and the seed SHALL exit non-zero. A swap
with no recorded run SHALL fail and keep the earlier data.

#### Scenario: the seed completes with a failing test
- **WHEN** a seed runs and one test fails
- **THEN** the selection data is replaced, and the failing test is selected by the next planner run

#### Scenario: the seed is interrupted
- **GIVEN** selection data from an earlier seed
- **WHEN** a seed is interrupted
- **THEN** the earlier data stays and the seed exits non-zero

### Requirement: The whole seed cycle runs inside one queued run

The seed SHALL delete the seed files of an earlier run, run the tests and swap the new data in, all
inside one run that holds the test queue, so that a second seed starts only after the first has
swapped. When the deletion fails, the seed SHALL stop with a non-zero exit and run no test.

#### Scenario: two seeds in one worktree
- **GIVEN** a seed running in a worktree
- **WHEN** a second seed starts in the same worktree
- **THEN** the second waits for the queue, and the first run's seed database is swapped in intact

### Requirement: A worktree reuses a green seed of its commit

The seed SHALL first look for a seed of the commit `HEAD` is on, recorded under the installed
packages, in the machine's seed cache (`seeds/` beside the test queue's lock). When one is found and
is intact, it SHALL become the worktree's selection data, with its commit, without running pytest
or taking the test queue. Otherwise the seed SHALL run as before. A seed that completed with every
test passing and a recorded commit SHALL be stored in the cache; a seed with failing tests SHALL be
kept in its worktree, SHALL NOT be stored, and SHALL say so. The cache SHALL keep the newest eight
seeds. A failure to store SHALL warn and SHALL NOT change the seed's exit.

#### Scenario: a second worktree on the same commit
- **GIVEN** a green seed stored for commit `C` under the installed packages
- **WHEN** a seed runs in another worktree whose `HEAD` is `C` and whose tracked files are clean
- **THEN** that worktree has the seed's selection data and commit, and no pytest ran

#### Scenario: another commit or other packages
- **GIVEN** a green seed stored for commit `C`
- **WHEN** a seed runs in a worktree on another commit, or with other installed packages
- **THEN** the seed runs in full and stores its own entry

#### Scenario: a seed with failing tests
- **WHEN** a seed completes with one failing test
- **THEN** the worktree's selection data is replaced, the output says the seed is not shared,
  and the cache has no entry for that commit

#### Scenario: a damaged cache entry
- **GIVEN** a cache entry for commit `C` that is not an intact database
- **WHEN** a seed runs on `C`
- **THEN** the entry is deleted and the seed runs in full

### Requirement: A test worker releases memory between test modules

With the testkit's memory plugin (`rdf_persistence.testkit.memory_plugin`) enabled, after every
test, a test process SHALL clear the caches of linkml-runtime's `SchemaView` and of FastAPI's
dependency models; when it moves from one test module to the next, and after its last test, it
SHALL also collect garbage and return freed memory to the system where the platform allows.
`TEST_RELEASE=off` SHALL turn the release off.

#### Scenario: the feature tests on one process (@manual, measured in agent-test-control task 1.3)
- **WHEN** the feature tests not marked slow run on one process
- **THEN** its maximum resident memory stays under 600 MB

#### Scenario: one module that builds a service per test (@manual, measured in agent-test-control task 1.3)
- **WHEN** `tests/unit/api/test_allowed_actions_adversarial.py` runs on one process
- **THEN** its memory does not grow with the number of tests it has run (about 35 MB per test
  before)

#### Scenario: apps no test holds
- **GIVEN** three service apps built and dropped by a test module
- **WHEN** the process moves to the next module
- **THEN** none of their service kits is still in memory

#### Scenario: a library drops its caches
- **GIVEN** a linkml-runtime or FastAPI release without the caches the release clears
- **WHEN** the tooling tests run
- **THEN** a test fails naming the library
