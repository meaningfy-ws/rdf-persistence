## REMOVED Requirements

### Requirement: The unit and feature tests run in parallel

**Reason**: the worker count is the testkit queue's, for any project that queues its runs; only
this repository's use of it stays here. A MODIFIED block cannot drop the two scenarios that move.

**Migration**: `rp-testkit` "The test queue shares a machine's core slots among one user's runs"
states the count and carries the scenarios "the worker count" and "little memory available";
"The unit and feature lanes run on the queue's worker count" states `make test`.

### Requirement: Heavy test runs queue on the machine

**Reason**: the slot policy is the testkit queue's (`rdf_persistence.testkit.run_queue`), which a
consumer's Makefile runs too; only which targets queue, and how, stays here.

**Migration**: `rp-testkit` "The test queue shares a machine's core slots among one user's runs"
states the policy and carries the six scenarios of the policy under their names; "The heavy lanes
run through the testkit's queue" states this repository's targets and keeps "a narrow run".

### Requirement: The lead seeds the test selection of a worktree

**Reason**: the swap of the data is the testkit's seed; only what `make test-seed` runs stays here.

**Migration**: `rp-testkit` "The seed swaps its data in only when its run completed" states the
swap and carries "the seed completes with a failing test" and "the seed is interrupted"; "The lead
seeds a worktree with the testkit's seed" states `make test-seed`.

### Requirement: The changed-files run neither syncs nor hides its hints

**Reason**: the order of hints and reasons is the testkit planner's; only the sync stays here.

**Migration**: `rp-testkit` "The planner prints its hints before its fallback reasons" carries "a
package file changed without selection data"; "The changed-files run does not synchronise the
environment" keeps "the lock file changed".

### Requirement: A bad worker count is a usage error

**Reason**: the changed-tests planner of the testkit checks `PYTEST_CHANGED_N`, for any project
that uses it; the behaviour belongs to `rp-testkit`.

**Migration**: `rp-testkit` "A bad worker count is a usage error" states it, generalised from
`make test-changed` to the planner (the change's `inputs/moves.md#moves`, B).

### Requirement: A worktree reuses a green seed of its commit

**Reason**: the seed cache is the testkit's seed (`rdf_persistence.testkit.selection_data`), the
same for any project; the behaviour belongs to `rp-testkit`.

**Migration**: `rp-testkit` "A worktree reuses a green seed of its commit" states it, generalised
from `make test-seed` to the seed (`inputs/moves.md#moves`, R); this repository's `make test-seed` runs that seed ("The lead seeds a worktree with the testkit's
seed").

### Requirement: The whole seed cycle runs inside one queued run

**Reason**: the cycle (clean, run, swap under one queued run) is the testkit's seed; the behaviour
belongs to `rp-testkit`.

**Migration**: `rp-testkit` "The whole seed cycle runs inside one queued run" states it,
generalised from `make test-seed` to the seed (`inputs/moves.md#moves`, C); "The lead seeds a worktree with the testkit's seed" says `make test-seed` runs it.

### Requirement: A test worker releases memory between test modules

**Reason**: the release is the testkit's memory plugin (`rdf_persistence.testkit.memory_plugin`),
which a consumer enables in its own conftest; the behaviour belongs to `rp-testkit`.

**Migration**: `rp-testkit` "A test worker releases memory between test modules" states it,
with the plugin named as its subject (`inputs/moves.md#moves`, M).

## ADDED Requirements

### Requirement: The changed-files run does not synchronise the environment

`make test-changed` SHALL NOT synchronise the project environment; it SHALL show the hints and the
fallback reasons the testkit's planner prints, in its order (`rp-testkit`: "The planner prints
its hints before its fallback reasons").

#### Scenario: the lock file changed
- **WHEN** `uv.lock` changed and `make test-changed` runs
- **THEN** the environment is not synchronised, and the fast lane runs

### Requirement: The unit and feature lanes run on the queue's worker count

`make test` SHALL run the unit and feature tests on several worker processes (`pytest-xdist`) with
the same coverage floor as before, on the worker count the testkit's queue gives a run with
`-n @workers` (`rp-testkit`: "The test queue shares a machine's core slots among one user's
runs"); `PYTEST_N` SHALL override it.

#### Scenario: make test
- **WHEN** `make test` runs
- **THEN** pytest reports several workers, every test passes and coverage is measured over all of them

### Requirement: The heavy lanes run through the testkit's queue

Every make target that runs a parallel test lane, `make test-containers` and `make test-seed` SHALL
run its pytest command through the testkit's test queue (`rp-testkit`: "The test queue shares a
machine's core slots among one user's runs"), a parallel lane as a run with `-n @workers`.
`make test-containers` SHALL be a run of 2 to 6 slots by default (`CONTAINERS_N=<n>` fixing it),
and reserve 3072 MB. A named-file run (`uv run pytest <file>`) and `make test-changed`'s own runs
SHALL NOT queue.

#### Scenario: a parallel lane
- **WHEN** `make test-fast` runs
- **THEN** its pytest command runs through the test queue with `-n @workers`

#### Scenario: the container lane
- **WHEN** `make test-containers` runs without `CONTAINERS_N`
- **THEN** its pytest command runs through the test queue taking 2 to 6 slots and reserving
  3072 MB

#### Scenario: a narrow run
- **GIVEN** queued runs that hold every slot
- **WHEN** a builder runs `make test-changed` or `uv run pytest <file>`
- **THEN** it runs at once

### Requirement: The lead seeds a worktree with the testkit's seed

`make test-seed` SHALL run the testkit's seed over every unit and feature test of the worktree,
slow tests included, without coverage, through the test queue, writing its own selection data
file. It SHALL reuse a green seed of the same commit and packages first, and seed only on a miss
(`rp-testkit`: "A worktree reuses a green seed of its commit"); its whole cycle SHALL run inside
one queued run (`rp-testkit`: "The whole seed cycle runs inside one queued run"), and the data
SHALL be swapped in as `rp-testkit` "The seed swaps its data in only when its run completed"
states.

#### Scenario: the seed target
- **WHEN** `make test-seed` runs on a commit with no green seed in the cache
- **THEN** it runs the unit and feature tests, slow ones included, without coverage, through the
  test queue, and the worktree's selection data is replaced when the run completes

## MODIFIED Requirements

### Requirement: The tests of the changed files run on their own

`make test-changed` SHALL run, without coverage and through the testkit's changed-tests planner
(`rp-testkit`: "The planner runs what a project's classifier selects, the same way every time"),
the unit and feature tests that the files changed against the merge base with `develop`
(committed, uncommitted and untracked) reach, slow tests included, on at most `PYTEST_CHANGED_N` workers (default 4). When the worktree has selection
data (`make test-seed`), a changed Python file under `rdf_persistence/`,
`rdf_persistence_generation/` or `tests/` (container and perf tests and `tests/fixtures/` aside)
SHALL select the tests whose execution recorded by the seed it touches. A file under
`rdf_persistence_generation/` or `tests/generator/` SHALL also select `tests/generator/`. Every
other file SHALL select by folder: a file of `rdf_persistence/<theme>/` selects
`tests/unit/<theme>/`, a test under a folder of `tests/unit/` selects that folder, a file under
`docs/` selects the docs check. Without selection data every file SHALL select by folder, and the
command SHALL say that the lead runs `make test-seed`. A change in the `core` theme, to shared test
infrastructure, or to a file that neither rule maps SHALL run `make test-fast` instead, except that
with selection data a Python file selected by recorded execution never does. Container tests SHALL
NOT run; a changed container test SHALL be named with the hint `make test-containers`.

#### Scenario: a change in one layer
- **GIVEN** a branch whose only change against `develop` is in `rdf_persistence/persistence/services/`
  and a worktree without selection data
- **WHEN** `make test-changed` runs
- **THEN** pytest runs `tests/unit/persistence/`, its slow tests included, and no other folder, and
  the output names `make test-seed`

#### Scenario: a change in the core theme, with selection data
- **GIVEN** selection data and a branch whose only change is one function of
  `rdf_persistence/core/domain/sparql.py`
- **WHEN** `make test-changed` runs
- **THEN** pytest runs the tests that executed that function, `tests/unit/core/test_sparql.py`
  among them, and not `make test-fast`

#### Scenario: a change in the core theme
- **GIVEN** no selection data and a branch whose only change is in `rdf_persistence/core/domain/`
- **WHEN** `make test-changed` runs
- **THEN** it runs `make test-fast` and says that `core` is imported by every theme

#### Scenario: a changed test helper, with selection data
- **GIVEN** selection data and an edited `tests/library_app.py` and `tests/e2e/world.py`
- **WHEN** `make test-changed` runs twice
- **THEN** each run executes the same tests, those that executed the helpers, and not
  `make test-fast`

#### Scenario: a change outside a theme
- **GIVEN** no selection data and a branch whose only change against `develop` is
  `rdf_persistence/__init__.py`
- **WHEN** `make test-changed` runs
- **THEN** pytest runs `tests/unit/package/` and no theme folder

#### Scenario: a changed test file
- **GIVEN** no selection data and an edited `tests/unit/tenancy/test_tenancy_stores.py` and nothing else
- **WHEN** `make test-changed` runs
- **THEN** pytest runs `tests/unit/tenancy/`, in parallel

#### Scenario: a changed root-level test file
- **GIVEN** no selection data and an edited test file directly in `tests/unit/` (a new one) and
  nothing else
- **WHEN** `make test-changed` runs
- **THEN** pytest runs that file only, on one process

#### Scenario: a changed tooling test file
- **GIVEN** no selection data and an edited `tests/unit/tooling/test_markers.py` and nothing else
- **WHEN** `make test-changed` runs
- **THEN** pytest runs `tests/unit/tooling/`, in parallel

#### Scenario: a change to shared test infrastructure
- **GIVEN** no selection data and an edited `tests/conftest.py`, `pytest.ini`, `pyproject.toml`,
  `uv.lock`, `Makefile`, `tests/toy_service.py`, a schema under `rdf_persistence/model/` or
  `tests/e2e/library_app.py`
- **WHEN** `make test-changed` runs
- **THEN** it runs `make test-fast` and says why

#### Scenario: a change to shared configuration, with selection data
- **GIVEN** selection data and an edited `pytest.ini`, `Makefile`, `.coveragerc`,
  `pyproject.toml`, `uv.lock`, a schema under `rdf_persistence/model/` or a file under
  `tests/fixtures/`
- **WHEN** `make test-changed` runs
- **THEN** it runs `make test-fast` and says why

#### Scenario: a changed container test
- **GIVEN** an edited `tests/integration/store/test_fuseki_store.py` and nothing else
- **WHEN** `make test-changed` runs
- **THEN** it runs no test and names the file with the hint `make test-containers`

#### Scenario: nothing changed
- **GIVEN** a branch equal to its merge base with `develop` and a clean working tree
- **WHEN** `make test-changed` runs
- **THEN** it runs no test, says that there is nothing to run, and exits 0
