## MODIFIED Requirements

### Requirement: CI runs the static checks and the tests in parallel jobs, without containers

The CI workflow SHALL run on pull requests into `develop`, one job per make group, in parallel:
`check-style`, `check-types`, `check-architecture`, `check-spec-docs` with `check-generation`,
`test-feature` and `check-example`; each group SHALL be a make target that runs alone. The
`check-example` job SHALL install Python and uv only, not the toolkit's own environment, and SHALL
run when a pull request changes `examples/`. It SHALL NOT run the unit lane. A generator workflow
SHALL run `test-generator` on pull requests into `develop` that change the generator package, the
LinkML models, a file listed under `inputs` of an `rp-manifest.json`, `tests/generator/`, the lock
file, the `Makefile`, `pytest.ini` or the workflow itself, in 3 shards whose combined coverage
SHALL fail under 80 % of `rdf_persistence_generation`; it SHALL NOT be a required check. A nightly
workflow SHALL run on a schedule and by hand, on `develop`: the unit lane in shards whose combined
coverage SHALL fail under 80 % of `rdf_persistence`, and `test-generator`, which SHALL fail under
80 % coverage of `rdf_persistence_generation`. `test-feature` SHALL fail under 50 %; `test-unit`
and `test-feature` SHALL NOT collect `tests/generator/`. `test-generator` SHALL run the generator's
unit, feature and integration tests, slow ones included. Neither workflow SHALL run container, e2e
or Fuseki work; `make test-containers` runs locally.

#### Scenario: a failing lint in CI
- **GIVEN** a PR with a lint error and a failing feature test
- **WHEN** CI runs
- **THEN** the style and feature jobs both fail and report, without one waiting for the other

#### Scenario: no containers in CI
- **WHEN** CI runs on a PR, or the generator or nightly workflow runs
- **THEN** no job starts a Docker container or builds the Fuseki image

#### Scenario: a PR runs no unit or generator tests
- **GIVEN** a PR into `develop` that changes only `rdf_persistence/api/`, a path no generator test depends on
- **WHEN** CI runs
- **THEN** no job runs `make test-unit-ci` or `make test-generator`, and the PR's gate takes minutes,
  not a quarter of an hour

#### Scenario: a PR that changes the generator
- **GIVEN** a PR into `develop` that changes a file under `rdf_persistence_generation/` and breaks a generator test
- **WHEN** CI runs
- **THEN** the generator workflow runs its 3 shards, the shard holding the test fails, and the PR shows it before merge

#### Scenario: a generator change
- **GIVEN** a commit on `develop` that breaks a generator test only
- **WHEN** the nightly workflow runs
- **THEN** its `test-generator` job fails and its unit jobs pass

#### Scenario: a change to the example only
- **GIVEN** a PR into `develop` that changes a file under `examples/` and nothing else
- **WHEN** CI runs
- **THEN** the example job runs and reports

### Requirement: The fast lane leaves out slow tests

`make test-fast` SHALL run every unit and feature test not marked `slow`, in parallel, without
coverage. A test that takes seconds on its own, because it runs a tool, a subprocess or a whole
generation, SHALL carry `@pytest.mark.slow`. `make check-all`, `make test`, `make test-unit`,
`make test-feature` and `make test-generator` SHALL run slow tests too, with their coverage floors
unchanged; the nightly unit shards SHALL leave them out.

#### Scenario: the fast lane
- **WHEN** `make test-fast` runs
- **THEN** no test marked `slow` runs, every other unit and feature test runs, and no coverage is
  measured

#### Scenario: the stage gate
- **WHEN** `make check-all` runs
- **THEN** the tests marked `slow` run, and the 80 % coverage floor applies as before

#### Scenario: the generator lane
- **WHEN** `make test-generator` runs
- **THEN** the generator tests marked `slow` run

### Requirement: A test cannot hang the checks

Every pytest run, parallel (xdist) or serial, SHALL stop a test that runs longer than 120 s, fail
it naming it, and run the next test (the worker survives). A test marked `slow` MAY carry its own
`pytest.mark.timeout`, set from its measured time and at most 600 s; no other test SHALL carry one,
except a test the tooling test names with its reason (a race whose own watchdog must report before
pytest stops it). Every CI job SHALL stop after 30 minutes, except the nightly
generator job, which SHALL stop after 45 minutes.

#### Scenario: a test that never returns, in a parallel lane
- **GIVEN** a unit test that awaits an event nobody sets
- **WHEN** `make test` runs (parallel, `-n auto`)
- **THEN** the test fails after 120 s naming itself, the worker is not replaced, and the other tests still run

#### Scenario: a test that never returns, in a serial run
- **GIVEN** a unit test that awaits an event nobody sets
- **WHEN** pytest runs it without xdist
- **THEN** the test fails after 120 s naming itself, and the next test still runs

#### Scenario: a whole-pipeline test on a loaded runner
- **GIVEN** a generator test that runs the CLI four times and carries `pytest.mark.timeout(300)`
- **WHEN** it takes 150 s on a loaded runner
- **THEN** it passes, and a test without its own mark still stops at 120 s

#### Scenario: a timeout mark where none is allowed
- **GIVEN** a test not marked `slow` and not named as an exception, that carries `pytest.mark.timeout(300)`; or any test with a mark above 600 s; or a mark on a class or a module
- **WHEN** the tooling tests run
- **THEN** they fail naming the test
