## MODIFIED Requirements

### Requirement: CI runs the static checks and the tests in parallel jobs, without containers

The CI workflow SHALL run on pull requests into `develop`, one job per make group, in parallel:
`check-style`, `check-types`, `check-architecture`, `check-spec-docs` with `check-generation`, the
feature tests and `check-example`; each group SHALL be a make target that runs alone. The feature
tests SHALL run as `test-feature-ci` in `FEATURE_SPLITS` shards (3), each a job of its own, whose
combined coverage SHALL fail under 50 % of `rdf_persistence`, checked once after every shard. The
CI workflow SHALL NOT run on a pull request that changes only files under `docs/`, `openspec/` or
Markdown files; the docs workflow SHALL run `check-spec` when a pull request changes `openspec/`.
The `check-example` job SHALL install Python and uv only, not the toolkit's own environment, and
SHALL run when a pull request changes `examples/`. It SHALL NOT run the unit lane. A generator
workflow SHALL run `test-generator` on pull requests into `develop` that change the generator
package, the LinkML models, a file listed under `inputs` of an `rp-manifest.json`,
`tests/generator/`, the lock file, the `Makefile`, `pytest.ini` or the workflow itself, in 3 shards
whose combined coverage SHALL fail under 80 % of `rdf_persistence_generation`; it SHALL NOT be a
required check. A nightly workflow SHALL run on a schedule and by hand, on `develop`: the unit lane
in shards whose combined coverage SHALL fail under 80 % of `rdf_persistence`, the feature tests in
the same shards as the pull requests, and `test-generator`, which SHALL fail under 80 % coverage of
`rdf_persistence_generation`. `test-feature` SHALL fail under 50 %; `test-unit`, `test-feature` and
`test-feature-ci` SHALL NOT collect `tests/generator/`. `test-generator` SHALL run the generator's
unit, feature and integration tests, slow ones included. Neither workflow SHALL run container, e2e
or Fuseki work; `make test-containers` runs locally.

#### Scenario: a failing lint in CI
- **GIVEN** a PR with a lint error and a failing feature test
- **WHEN** CI runs
- **THEN** the style job and the feature shard holding the test both fail and report, without one
  waiting for the other

#### Scenario: no containers in CI
- **WHEN** CI runs on a PR, or the generator or nightly workflow runs
- **THEN** no job starts a Docker container or builds the Fuseki image

#### Scenario: a PR runs no unit or generator tests
- **GIVEN** a PR into `develop` that changes only `rdf_persistence/api/`, a path no generator test depends on
- **WHEN** CI runs
- **THEN** no job runs `make test-unit-ci` or `make test-generator`, and the PR's gate takes minutes,
  not a quarter of an hour

#### Scenario: the feature tests in shards
- **GIVEN** a PR into `develop` that changes `rdf_persistence/`
- **WHEN** CI runs
- **THEN** 3 feature shards run in parallel, each with a part of the feature tests, and one job
  after them fails when their combined coverage of `rdf_persistence` is under 50 %

#### Scenario: a PR that changes only the spine
- **GIVEN** a PR into `develop` that changes files under `openspec/` and nothing else
- **WHEN** the workflows run
- **THEN** the CI workflow does not run, and the docs workflow runs `check-spec` and reports

#### Scenario: a PR that changes the spine and the code
- **GIVEN** a PR into `develop` that changes a file under `openspec/` and the `Makefile`
- **WHEN** the workflows run
- **THEN** every job of the CI workflow runs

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

## ADDED Requirements

### Requirement: Shards are balanced on durations the nightly keeps fresh

Every sharded test job (the nightly unit and feature shards, the pull-request feature shards and
the generator shards) SHALL split its tests with pytest-split's `least_duration` algorithm on
`.test_durations`, restored before the split from the newest durations the nightly saved, and
SHALL fall back to the committed file when none is saved. The nightly SHALL record the durations of
every unit shard, feature shard and the generator job, also when tests failed, merge them onto the
restored file and save it for the next runs. `make test-durations` SHALL record the unit (not slow),
feature and generator lanes into the committed file. Recording SHALL NOT change what a lane
selects or its coverage floor.

#### Scenario: the nightly refreshes the durations
- **GIVEN** a nightly run on `develop` whose shards all pass
- **WHEN** its durations job runs
- **THEN** it saves one durations file holding every unit, feature and generator test the run executed

#### Scenario: a sharded job restores the newest durations
- **GIVEN** durations saved by an earlier nightly
- **WHEN** a pull request's feature shard starts
- **THEN** it splits on the saved durations, not on the committed file

#### Scenario: no saved durations
- **GIVEN** no durations saved yet, or the saved ones evicted
- **WHEN** a sharded job starts
- **THEN** it splits on the committed `.test_durations` and runs

#### Scenario: a failed shard
- **GIVEN** a nightly whose second unit shard has a failing test and whose third stops before
  writing durations
- **WHEN** the durations job runs
- **THEN** it merges the durations of every shard that wrote them, the failing one included, onto
  the restored file, so the third shard's tests keep their earlier values, and saves the result

#### Scenario: a plain lane records nothing
- **WHEN** a developer runs `make test-unit-ci` without `STORE_DURATIONS`
- **THEN** no durations file is written and the lane runs as before

### Requirement: The router's unit tests share one service per module

The unit tests under `tests/unit/api/` that take the `service`, `client` or `scene` fixture SHALL
share one toy service per test module and worker, built through `ToyService`, and SHALL each get
their own client and, through `scene`, their own tenant. A test that changes the service, arms a
fault on a fake, reads beyond its own tenant or depends on what the store held before it SHALL take
`fresh_service`, `fresh_client` or `fresh_scene`, built per test. The shared service SHALL fail its
module's teardown, naming `fresh_service`, when a test changed its settings or its routes.

#### Scenario: two tests share one service
- **GIVEN** two tests of one module under `tests/unit/api/` that take `scene`
- **WHEN** they run on the same worker
- **THEN** they see the same service and each its own tenant

#### Scenario: a test changes the shared service
- **GIVEN** a test on the shared `service` that changes one of its settings
- **WHEN** its module ends
- **THEN** the teardown fails, naming the module and `fresh_service`

#### Scenario: a test that reads beyond its tenant
- **GIVEN** a test that asserts the number of tenants the service lists
- **WHEN** it runs
- **THEN** it takes `fresh_client`, and passes in every order of the module's tests
