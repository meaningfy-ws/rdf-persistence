## ADDED Requirements

### Requirement: The testkit stops a wide run on one process outside make

The testkit SHALL offer a pytest plugin, `rdf_persistence.testkit.wide_run`, that a project
enables in its root conftest. After collection and deselection, it SHALL stop the session with
pytest's usage-error exit, before any test runs, when the run is outside make (`MAKELEVEL`
unset), outside CI (`CI` unset), not allowed by `RP_WIDE_RUN=1`, on one process (no xdist
workers), not `--collect-only`, and selects more tests than the ini option `rp_wide_run_limit`
(default 300); one process means fewer than two xdist workers, or xdist not loaded. The message
SHALL give the number of tests, say to narrow to one test file, and name `make test-changed`
and `RP_WIDE_RUN=1`.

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
