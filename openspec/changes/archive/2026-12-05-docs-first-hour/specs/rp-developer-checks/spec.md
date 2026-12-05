## ADDED Requirements

<!-- Derived 2026-12-04 from DEC-4 and DEC-8 (proposal.md), decided by the owner on 2026-12-04
     (D-Q4; B15-Q3 and B15-Q5 as recommended). -->

### Requirement: The first tutorial's example runs as the page shows it, at the PR and at its pinned release

The repository SHALL hold the first tutorial's example at `examples/first-api/`, whose
`pyproject.toml` names the toolkit by git tag, as a reader's project does. `make check-example`
SHALL run it against the toolkit of the working tree: generate and check its code, run `try_it.py`
and compare its output with `try_it.expected` other than in UUIDs, and fail unless a token that
`sign_token.py` signs in one process is accepted by the example's app in another. A nightly job
SHALL run the same steps with the toolkit installed from the tag the example names, and fail as
the PR run fails. The tutorial page SHALL show the example's files only by `include::`.

#### Scenario: a toolkit change breaks the first hour
- **GIVEN** a toolkit change under which the example's create request no longer answers 201
- **WHEN** `make check-example` runs
- **THEN** it fails, naming the first line of `try_it.expected` that differs

#### Scenario: the page teaches what the release lacks
- **GIVEN** an example that calls a route present on `develop` but not in the release it pins
- **WHEN** the nightly pinned run installs that release and runs the example
- **THEN** the job fails and names the step

#### Scenario: the example in step with both
- **GIVEN** an example that runs against the working tree and against its pinned release
- **WHEN** `make check-example` and the nightly pinned run execute
- **THEN** both pass

### Requirement: The first tutorial names the current release

`make check-docs` SHALL fail when the git tag that `examples/first-api/pyproject.toml` names for
`rdf-persistence` is not `v` followed by the content of `VERSION`, naming the file, the tag found and
the tag expected. The release configuration SHALL move that tag in the release pull request with
`VERSION`.

#### Scenario: a pin left behind
- **GIVEN** `VERSION` holds `0.28.0` and the example names tag `v0.27.0`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming `examples/first-api/pyproject.toml`, `v0.27.0` and `v0.28.0`

#### Scenario: a pin in step
- **GIVEN** `VERSION` holds `0.28.0` and the example names tag `v0.28.0`
- **WHEN** `make check-docs` runs
- **THEN** the pin check passes

### Requirement: Every docs page states its quadrant and when it was checked

`make check-docs` SHALL fail when a page under `docs/modules/ROOT/pages/` has no `:page-quadrant:`
attribute in its header, or one whose value is not `tutorial`, `how-to`, `reference`,
`explanation` or `archive`; and when a page whose quadrant is not `archive` has no `:page-checked:`
attribute, or one that is not a `YYYY-MM-DD` date, or a date later than the day of the run. It SHALL
fail when a page carries `:page-revised:`. Each failure SHALL name the page and the attribute.

#### Scenario: a page without a quadrant
- **GIVEN** a page whose header has `:page-checked: 2026-12-10` and no `:page-quadrant:`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page and `page-quadrant`

#### Scenario: a quadrant outside the five
- **GIVEN** a page whose header has `:page-quadrant: manual`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page and the value

#### Scenario: a product page without a date
- **GIVEN** a page with `:page-quadrant: how-to` and no `:page-checked:`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page and `page-checked`

#### Scenario: a date in the future or malformed
- **GIVEN** a page with `:page-checked: 2099-01-01`, and another with `:page-checked: last week`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming each page and its value

#### Scenario: an archive page without a date
- **GIVEN** a page with `:page-quadrant: archive` and no `:page-checked:`
- **WHEN** `make check-docs` runs
- **THEN** the tag check passes for that page

#### Scenario: the old marker
- **GIVEN** a page that still carries `:page-revised: 2026-11-10 by the developer`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page and `page-revised`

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
coverage SHALL fail under 80 % of `rdf_persistence`, `test-generator`, which SHALL fail under 80 %
coverage of `rdf_persistence_generation`, and the first tutorial's example against its pinned
release, installing Python and uv only. `test-feature` SHALL fail under 50 %; `test-unit` and
`test-feature` SHALL NOT collect `tests/generator/`. `test-generator` SHALL run the generator's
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

#### Scenario: the nightly pinned example
- **GIVEN** the nightly workflow on `develop`
- **WHEN** it runs
- **THEN** a job runs the first tutorial's example against the release it pins, apart from the unit
  and generator jobs, and reports on its own
