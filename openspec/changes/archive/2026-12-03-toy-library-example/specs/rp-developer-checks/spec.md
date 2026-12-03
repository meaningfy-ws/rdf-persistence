## ADDED Requirements

<!-- Derived 2026-12-01 from DEC-1 to DEC-13 (proposal.md), decided by the owner on 2026-12-01,
     as recommended. -->

### Requirement: The toy-library example runs as its tutorial shows it

The repository SHALL hold a toy-library example project at `examples/toy-library/`, with its own
`pyproject.toml` naming the local toolkit by path and its own committed `uv.lock`. `make
check-example` SHALL, in the example's own environment: fail when the example's lock is stale,
naming `make lock`; generate the example's code and check it with `rp-generate --check`; run
`try_it.py` and fail when its output differs from `try_it.expected` other than in UUIDs, naming
the first line that differs, or when it exits non-zero; and fail unless a token that
`sign_token.py` signs in one process is accepted by the example's app in another, which then
creates a library. `make check-all` SHALL run it. The example SHALL add no route of its own and its
server process SHALL print no token. A generator test SHALL draw the tutorial's step-2 model,
convert it as step 3 does, and fail when the written files differ from the example's `models/`.

#### Scenario: a toolkit change breaks the tutorial
- **GIVEN** a toolkit change under which the librarian's move to review no longer answers 200
- **WHEN** `make check-example` runs
- **THEN** it fails, naming line 3 of the expected output and the line `try_it.py` printed

#### Scenario: a run that differs only in its identifiers
- **GIVEN** `try_it.py` prints a library path with another UUID than the expected output's
- **WHEN** the output is compared
- **THEN** the comparison passes

#### Scenario: a token from another process
- **GIVEN** no key file in the example
- **WHEN** `sign_token.py ada` runs in one process and the example's app verifies its token in another
- **THEN** the token is accepted and a library is created

#### Scenario: a stale example lock
- **GIVEN** a toolkit version or dependency the example's lock does not record
- **WHEN** `make check-example` runs
- **THEN** it fails before generating, naming `make lock`

#### Scenario: the tutorial's drawing yields the example's model
- **GIVEN** the tutorial's step-2 model drawn with the test `.qea` builder
- **WHEN** it is converted as step 3 says
- **THEN** the written files equal the example's `models/` byte for byte, the report included

### Requirement: Every docs include resolves

`make check-docs` SHALL fail when an `include::` line of a docs page or partial names, in the
`example$` or `partial$` family of the component's own module, a file that does not exist, or a tag
(given by `tag=` or `tags=`, wildcards and negated names aside) that the file does not both open
with `tag::<name>[]` and close with `end::<name>[]`, naming the page, the include and what is
missing. Lines inside listing blocks SHALL be checked, as Asciidoctor resolves them; an escaped
`\include::` and a target naming another module or holding an attribute SHALL be skipped. A
symlinked examples folder SHALL be followed. `make build-docs` SHALL fail on any Asciidoctor
warning or error.

#### Scenario: a renamed tag
- **GIVEN** a page includes `example$toy-library/app.py[tag=service]` and `app.py` has no `tag::service[]`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page, the include and the missing tag

#### Scenario: a missing file
- **GIVEN** a page includes `partial$model/books.adoc[]` and no such partial exists
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page and the file

#### Scenario: an include shown as syntax
- **GIVEN** a listing on a page shows `\include::partial$model/books.adoc[]`
- **WHEN** `make check-docs` runs
- **THEN** the line is not checked

#### Scenario: a warning in the docs build
- **GIVEN** a page whose include names a tag its file does not hold
- **WHEN** `make build-docs` runs
- **THEN** the build fails, as Asciidoctor's warning reaches the failure level

#### Scenario: includes in step
- **GIVEN** every include of every page names an existing file and existing tags, through a symlinked folder or not
- **WHEN** `make check-docs` runs
- **THEN** the include check passes

## MODIFIED Requirements

### Requirement: CI runs the static checks and the tests in parallel jobs, without containers

The CI workflow SHALL run on pull requests into `develop`, one job per make group, in parallel:
`check-style`, `check-types`, `check-architecture`, `check-spec-docs` with `check-generation`,
`test-feature` and `check-example`; each group SHALL be a make target that runs alone. The
`check-example` job SHALL install Python and uv only, not the toolkit's own environment, and SHALL
run when a pull request changes `examples/`. It SHALL NOT run the unit lane or
`test-generator`. A nightly workflow SHALL run on a schedule and by hand, on `develop`: the unit
lane in shards whose combined coverage SHALL fail under 80 % of `rdf_persistence`, and
`test-generator`, which SHALL fail under 80 % coverage of `rdf_persistence_generation`.
`test-feature` SHALL fail under 50 %; `test-unit` and `test-feature` SHALL NOT collect
`tests/generator/`. `test-generator` SHALL run the generator's unit, feature and integration tests.
Neither workflow SHALL run container, e2e or Fuseki work; `make test-containers` runs locally.

#### Scenario: a failing lint in CI
- **GIVEN** a PR with a lint error and a failing feature test
- **WHEN** CI runs
- **THEN** the style and feature jobs both fail and report, without one waiting for the other

#### Scenario: no containers in CI
- **WHEN** CI runs on a PR, or the nightly workflow runs
- **THEN** no job starts a Docker container or builds the Fuseki image

#### Scenario: a PR runs no unit or generator tests
- **GIVEN** a PR into `develop`
- **WHEN** CI runs
- **THEN** no job runs `make test-unit-ci` or `make test-generator`, and the PR's gate takes minutes,
  not a quarter of an hour

#### Scenario: a generator change
- **GIVEN** a commit on `develop` that breaks a generator test only
- **WHEN** the nightly workflow runs
- **THEN** its `test-generator` job fails and its unit jobs pass

#### Scenario: a change to the example only
- **GIVEN** a PR into `develop` that changes a file under `examples/` and nothing else
- **WHEN** CI runs
- **THEN** the example job runs and reports
