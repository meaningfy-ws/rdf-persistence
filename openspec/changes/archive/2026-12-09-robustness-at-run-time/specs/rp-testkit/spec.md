## ADDED Requirements

### Requirement: The test-control tools are their own distribution

The test queue, the selection data, the changed-tests planner and the wide-run plugin SHALL ship
in the distribution `rdf-persistence-test-control`, import package
`rdf_persistence_test_control`, built from this repository and released at the same version as
`rdf-persistence`, on which it depends at that version. The `rdf-persistence` wheel SHALL NOT carry
them, but for one release SHALL carry shims at their old paths
(`rdf_persistence.testkit.run_queue`, `.selection_data`, `.changed_tests`, `.wide_run`) that warn
with a `FutureWarning` naming the new path and then behave as the new module; without the new
distribution installed, a shim SHALL raise `ModuleNotFoundError` naming it. The library SHALL NOT
import the new package outside these shims.

#### Scenario: run by its new name
- **GIVEN** an environment with both distributions installed and a working directory outside the repository
- **WHEN** `python -I -m rdf_persistence_test_control.run_queue --workers` runs
- **THEN** it prints a positive worker count and exits 0

#### Scenario: the old name during the deprecation release
- **GIVEN** an environment with both distributions installed
- **WHEN** `python -I -m rdf_persistence.testkit.run_queue --workers` runs
- **THEN** stderr carries a warning naming `rdf_persistence_test_control.run_queue`
- **AND** it prints the same worker count and exits 0

#### Scenario: the old name without the new distribution
- **GIVEN** an environment with `rdf-persistence` only
- **WHEN** a test imports `rdf_persistence.testkit.selection_data`
- **THEN** the import fails naming `rdf-persistence-test-control`

#### Scenario: one version for both
- **WHEN** the release version is read from `VERSION`
- **THEN** the test-control distribution's version equals it
- **AND** it accepts only an `rdf-persistence` of that version

## MODIFIED Requirements

### Requirement: A project queues and selects its tests with the testkit

The test-control distribution SHALL ship the test queue (`rdf_persistence_test_control.run_queue`),
the selection data (`rdf_persistence_test_control.selection_data`) and the changed-tests planner
(`rdf_persistence_test_control.changed_tests`) as public modules run with `python -m` from the
installed package. A project SHALL supply only a classifier (what a changed path selects, and
which paths testmon sees) and a layout; the planning, the pytest runs, the exit codes and the
locks SHALL be the distribution's. The modules SHALL NOT be loaded by importing the testkit's root,
and SHALL directly import nothing of the library but the testkit's generated types (and, for the
planner, the selection data).

#### Scenario: run from outside the repository
- **GIVEN** an environment with the toolkit and its test-control distribution installed and a
  working directory outside its repository
- **WHEN** `python -I -m rdf_persistence_test_control.run_queue --workers` runs
- **THEN** it prints a positive worker count and exits 0

#### Scenario: a project's own classifier
- **GIVEN** a classifier that maps `src/app/x.py` to `tests/unit/app/`
- **WHEN** the planner runs with `src/app/x.py` changed and no selection data
- **THEN** it runs pytest on `tests/unit/app/` with the layout's ignores and markers, and hints
  that the lead runs `make test-seed`

#### Scenario: the root stays light
- **WHEN** a test imports `rdf_persistence.testkit`
- **THEN** none of the three modules is loaded

### Requirement: The testkit stops a wide run on one process outside make

The test-control distribution SHALL offer a pytest plugin, `rdf_persistence_test_control.wide_run`,
that a project enables in its root conftest. After collection and deselection, it SHALL stop the
session with pytest's usage-error exit, before any test runs, when the run is outside make
(`MAKELEVEL` unset), outside CI (`CI` unset), not allowed by `RP_WIDE_RUN=1`, on one process (no
xdist workers), not `--collect-only`, and selects more tests than the ini option
`rp_wide_run_limit` (default 300); one process means fewer than two xdist workers, or xdist not
loaded. The message SHALL give the number of tests, say to narrow to one test file, and name
`make test-changed` and `RP_WIDE_RUN=1`.

#### Scenario: a folder on one process
- **GIVEN** the plugin enabled and 301 tests collected
- **WHEN** pytest runs them on one process (no `-n`, `-n 1`, or `-p no:xdist`), outside make and CI
- **THEN** no test runs, the exit is 4, and the message names `make test-changed` and
  `RP_WIDE_RUN=1`

#### Scenario: at the limit
- **GIVEN** the plugin enabled and 300 tests collected
- **WHEN** pytest runs them on one process, outside make and CI
- **THEN** the tests run

#### Scenario: runs it lets through
- **GIVEN** the plugin enabled and 301 tests collected
- **WHEN** pytest runs under make, or with `CI` set, or with `RP_WIDE_RUN=1`, or with `-n 2`, or
  with `--collect-only`, or with `-k` selecting fewer than 300
- **THEN** the session is not stopped
