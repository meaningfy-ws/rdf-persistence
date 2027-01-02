# rp-developer-checks Specification

## Purpose
The checks a developer and CI run on this repository: they give the same answer on every run,
the unit and feature tests run in parallel, CI runs one parallel job per make group without
containers, the testing checklist names only public testkit helpers, and how this repository's
Makefile and classifier use the testkit's test control.

## Requirements

### Requirement: The checks give the same answer on every run

`make check-all` and `make test-containers` SHALL pass or fail for the same commit regardless of
test order, the worker a test runs on, machine load or the availability of Maven Central, and SHALL
fail when a Python file is not formatted. Tests that assert a wall-clock budget SHALL run only in
their own lane (`make test-perf`), outside `make check-all` and CI.

#### Scenario: the listing test in the full suite
- **GIVEN** the full `make test` run, in any order and on any worker
- **WHEN** `test_an_item_is_what_a_read_of_the_same_book_returns` runs
- **THEN** it passes whenever the item and the read of the same book hold the same values, in any
  order of a multivalued slot

#### Scenario: Maven Central refuses a download
- **GIVEN** a local `temp/fuseki-image.tar` newer than `fuseki/` and `compose.yaml`
- **WHEN** `make fuseki-image` and then `make test-containers` run
- **THEN** Fuseki starts from the loaded image, without fetching from `repo1.maven.org`

#### Scenario: an unformatted file
- **GIVEN** a Python file that `ruff format` would change
- **WHEN** `make check-all` runs
- **THEN** it fails naming the file

#### Scenario: a timing budget under load
- **GIVEN** a test that asserts a wall-clock budget
- **WHEN** `make check-all` runs on a loaded machine
- **THEN** the test does not run; `make test-perf` runs it

#### Scenario: the worker count read under load
- **GIVEN** the free memory changes while `make check-all` runs, so the worker count make computes
  changes from one expansion of `PYTEST_N` to the next
- **WHEN** `test_on_ci_pytest_runs_unqueued_with_the_workers_counted_by_make` runs
- **THEN** it reads the count once, from `PARALLEL`, and passes whenever that count is a whole
  number within the worker bounds

#### Scenario: the pattern length test after a raised recursion limit
- **GIVEN** an earlier test in the same worker left Python's recursion limit raised
- **WHEN** `test_a_pattern_too_long_for_the_parser_is_refused_with_the_advice_to_split` runs
- **THEN** a pattern of more than `MAX_TRIPLE_PATTERNS` triple patterns is refused as too long to
  check, as it is at the default limit

#### Scenario: the frame race on a slow runner
- **GIVEN** a runner on which the frame race's calls, one at a time under the pyld lock, take more
  than a minute in all
- **WHEN** `test_threads_framing_at_once_do_not_break_pyld_s_caches` runs
- **THEN** it passes whenever no call fails and every thread ends within the race's one deadline,
  and a thread still running at that deadline is reported with every thread's stack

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
the same shards as the pull requests, `test-generator`, which SHALL fail under 80 % coverage of
`rdf_persistence_generation`, and the first tutorial's example against its pinned release,
installing Python and uv only. `test-feature` SHALL fail under 50 %; `test-unit`, `test-feature` and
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

#### Scenario: the nightly pinned example
- **GIVEN** the nightly workflow on `develop`
- **WHEN** it runs
- **THEN** a job runs the first tutorial's example against the release it pins, apart from the unit
  and generator jobs, and reports on its own

### Requirement: The testing checklist names only public helpers

`make check-docs` SHALL fail when `develop/testing.adoc` names a `testkit.<name>` that
`rdf_persistence.testkit` does not list in `__all__`.

#### Scenario: a helper the testkit does not export
- **GIVEN** `develop/testing.adoc` names `testkit.some_helper`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming `some_helper`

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

### Requirement: Check timings come from a repeatable profile

`make profile-tests` SHALL run the unit and feature tests without coverage and print the 15 slowest
tests with set-up and call times apart; `PROFILE_MARK` SHALL narrow the selection (a pytest `-m`
expression, default `unit or feature`). The timings table in `develop/index.adoc` SHALL give, for
`make check-all`, `make test-containers`, `make test-fast` and `make test-changed`, a measured time
with its date, and SHALL name the slowest tests.

#### Scenario: a developer refreshes the table
- **WHEN** a developer runs `make profile-tests` on the current `develop`
- **THEN** it prints the total time and the 15 slowest tests, set-up and call apart

#### Scenario: an unmarked slow test
- **GIVEN** a new test that takes 20 s and carries no `slow` mark
- **WHEN** a developer runs `make profile-tests PROFILE_MARK="(unit or feature) and not slow"`
- **THEN** the test is listed among the 15 slowest, so it can be marked

### Requirement: The docs' diagrams render with the site's mermaid

The `Makefile` SHALL pin one mermaid version (`MERMAID_VERSION`). `make check-docs` SHALL fail when
an Antora playbook loads another mermaid version. `make check-diagrams` SHALL render every
`[mermaid]` block of every docs page with that version, and SHALL fail when one does not render.
CI SHALL run both.

#### Scenario: a playbook loads another mermaid
- **GIVEN** the `Makefile` pins mermaid 12.3.0 and a playbook loads `mermaid@10`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the playbook

#### Scenario: a diagram does not parse
- **GIVEN** a docs page with a sequence diagram whose message holds a `;`
- **WHEN** `make check-diagrams` runs
- **THEN** it fails with the parse error, and the page is not published broken

### Requirement: A test cannot hang the checks

Every pytest run, parallel (xdist) or serial, SHALL stop a test that runs longer than 120 s (300 s in
the nightly feature shards), fail it naming it, and run the next test (the worker survives). A test
marked `slow` MAY carry its own `pytest.mark.timeout`, set from its measured time and at most 600 s;
no other test SHALL carry one, except a test the tooling test names with its reason (a race whose own
watchdog must report before pytest stops it, or a test that traces every allocation). Every CI job
SHALL stop after 30 minutes, except the nightly generator job (90 minutes) and the nightly unit and
feature shards (60 minutes).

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

#### Scenario: a feature test on a slow nightly runner
- **GIVEN** a feature test without its own mark
- **WHEN** it takes 150 s in a feature shard of the nightly
- **THEN** it passes, and the same test run locally still stops at 120 s

#### Scenario: a timeout mark where none is allowed
- **GIVEN** a test not marked `slow` and not named as an exception, that carries `pytest.mark.timeout(300)`; or any test with a mark above 600 s; or a mark on a class or a module
- **WHEN** the tooling tests run
- **THEN** they fail naming the test

### Requirement: A flaky test is quarantined, not retried

A test that passes and fails on unchanged code SHALL carry the `quarantine` marker with an issue
link; the unit and feature lanes SHALL leave quarantined tests out, and no lane SHALL retry a
failed test.

#### Scenario: a quarantined test
- **GIVEN** a test marked `quarantine` with an issue link
- **WHEN** `make test` runs
- **THEN** the test does not run and the lane does not fail on it

### Requirement: Property-based tests are derandomised in CI on every worker

The Hypothesis profiles SHALL be registered and loaded once, in `tests/conftest.py`; with `CI`
set, every `@given` test SHALL run the derandomised `ci` profile on every xdist worker.

#### Scenario: a property test on any worker
- **GIVEN** `CI` is set and `make test` runs on several workers
- **WHEN** `test_sparql.py::test_any_string_literal_round_trips` runs on any worker
- **THEN** it draws the same examples on every run

### Requirement: Mutation testing runs on demand

`make mutation` SHALL run mutmut with the selection in `setup.cfg` (by default the `domain`
layer, the iris and tenant-move modules, and the access, persistence and tenancy services, with
their unit tests) and print its results; it SHALL NOT be part of `make check-all` or CI. Every
surviving mutant of the access, persistence and tenancy services SHALL be listed as equivalent,
with why no test should kill it.

#### Scenario: the domain layer
- **WHEN** `make mutation` runs with the default selection
- **THEN** it reports killed, survived and untested mutants of `domain/`, generated code excluded

#### Scenario: the service layers
- **WHEN** `make mutation` runs with the default selection
- **THEN** it reports the mutants of the access, persistence and tenancy services too

### Requirement: The coverage floor covers the adapters

The unit and feature coverage floors SHALL measure every module of `rdf_persistence` except the
generated code and the modules that need a running container (`adapters/redis_events.py` and
`testkit/containers/`), which `make test-containers` exercises.

#### Scenario: an untested adapter
- **GIVEN** a new adapter module that no unit test imports
- **WHEN** `make test-unit` runs
- **THEN** the module counts at 0 % towards the 80 % floor

### Requirement: The lint selection is the Meaningfy template's

`make lint` SHALL run Ruff with the project-setup template's selection, including `S113`, `DTZ`,
`BLE001`, `TID251`, `PLR2004`, `PLR0912`, `PLR0913`, `PLR0915` and `PT018`; every suppression
SHALL name its code and its reason.

#### Scenario: a composite assertion
- **GIVEN** a test with `assert a and b`
- **WHEN** `make lint` runs
- **THEN** it fails with `PT018` naming the file and line

### Requirement: Every docs link resolves to a page and an anchor

`make check-docs` SHALL fail when an `xref:` in a docs page or in the nav names a page that does
not exist in the component (an alias declared with `:page-aliases:` counts as a page) or an anchor
the target page does not define, and when a `<<anchor>>` names an anchor its own page does not
define. An anchor is defined by `[#id]`, `[[id]]`, `anchor:id[]` or by a section title, whose
implicit id SHALL be computed as Asciidoctor computes it with the `idprefix` and `idseparator` the
site playbook sets (today `''` and `-`). A page SHALL be read with its `include::partial$` lines
replaced by the partials' text, recursively, so an anchor a partial defines belongs to the page that
includes it and a link written in a partial is checked on that page.

#### Scenario: a link to a moved section
- **GIVEN** a page links to `xref:user-manual/tenants.adoc#tenancy[...]` and no page defines that id there
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page, the link and the missing anchor

#### Scenario: a link through an alias
- **GIVEN** a page links to `xref:howto/adopt.adoc[...]` and `user-manual/index.adoc` declares `:page-aliases: howto/adopt.adoc`
- **WHEN** `make check-docs` runs
- **THEN** the link passes

#### Scenario: an anchor defined in an included partial
- **GIVEN** `reference/models.adoc` includes a model fragment that defines `[#rp_AggregateRoot]`, and another page links to `xref:reference/models.adoc#rp_AggregateRoot[...]`
- **WHEN** `make check-docs` runs
- **THEN** the link passes

#### Scenario: a broken link inside a partial
- **GIVEN** a partial holds `xref:nowhere.adoc[...]` and a page includes it
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the including page and `nowhere.adoc`

### Requirement: The generated reference is fresh

`make check-docs` SHALL fail when a file written by `docs/tools/reference.py` differs from what the
tool would write now: the reference partials (the public Python API with each name's signature and
docstring, the `rp-generate` and `rp-uml2linkml` options, the `[tool.rp-generate]` keys, the
settings groups and the IRI policy fields with their defaults and bounds, the problem types, and the
service's routes from the toy service's OpenAPI document) and `llms.txt`. The text SHALL be the same
on every run for the same code: no memory address and no module path of a default or an annotation.

#### Scenario: a name added to the public API
- **GIVEN** a name is added to `rdf_persistence.__all__` and the partials are not rewritten
- **WHEN** `make check-docs` runs
- **THEN** it fails saying the reference is stale and naming the command that rewrites it

#### Scenario: a setting's default changed
- **GIVEN** the default of `EventSettings.retention_seconds` is changed in its schema and the code regenerated
- **WHEN** `make check-docs` runs without `make docs-reference`
- **THEN** it fails naming the settings partial

#### Scenario: a route added
- **GIVEN** the served OpenAPI golden gains an operation
- **WHEN** `make check-docs` runs without `make docs-reference`
- **THEN** it fails naming the routes partial

#### Scenario: a page added to the nav
- **GIVEN** a page is added to the "How-to: data" nav section
- **WHEN** `make check-docs` runs without `make docs-reference`
- **THEN** it fails naming `llms.txt`

#### Scenario: two runs give one text
- **GIVEN** a public function whose default is a function and another whose default is an object
- **WHEN** `make docs-reference` runs twice
- **THEN** the partials are byte for byte the same and hold no `0x` address

### Requirement: CI counts workers quietly and never passes the token

Under `CI`, the worker count SHALL be computed only when a recipe needs it, print nothing on
failure, and fall back to pytest's own `auto` when it cannot be computed.

#### Scenario: a job without uv
- **GIVEN** `CI` set and no `uv` on the path
- **WHEN** a target that runs no test (`make lint`) is parsed
- **THEN** nothing is printed about `uv`

#### Scenario: no count
- **GIVEN** `CI` set and an empty `PYTEST_N`
- **WHEN** a parallel lane runs
- **THEN** pytest receives `-n auto`

### Requirement: A changed generation manifest selects no tests

`make test-changed` SHALL select no test for a changed `rp-manifest.json`, wherever it sits, and
SHALL name `make check-freshness` as the check that covers it; such a file SHALL NOT make the
command fall back to `make test-fast`. Every other file under a `generated/` folder SHALL be
classified as before.

#### Scenario: a generator change regenerates the core manifests
- **GIVEN** selection data and a branch whose changes are a generator template, the generated
  Python files and the `rp-manifest.json` files under `rdf_persistence/core/`
- **WHEN** `make test-changed` runs
- **THEN** the tests selected by recorded execution and `tests/generator/` run, `make test-fast`
  does not, and the output names `make check-freshness` for each manifest

#### Scenario: a schema edit still falls back
- **GIVEN** selection data and a branch whose changes include `rdf_persistence/model/rp.yaml`
- **WHEN** `make test-changed` runs
- **THEN** it runs `make test-fast`

#### Scenario: a core module still falls back
- **GIVEN** a worktree without selection data and a branch whose only change is
  `rdf_persistence/core/domain/sparql.py`
- **WHEN** `make test-changed` runs
- **THEN** it runs `make test-fast`

### Requirement: The scenario map is in step with the suite and the specs

`make check-map` SHALL collect the test suite, SHALL generate the scenario map from the tests'
`spec` markers in memory, and SHALL fail when the generated map lacks a row for a collected test,
names a capability, requirement or scenario that neither the living specs nor an open change's delta
specs hold, names a scenario that is not one of the row's requirement, or holds a row whose level,
named columns and confidence disagree, or a row of level `none` whose evidence does not start with
one of the reasons `tooling`, `design decision <id>`, `test helper` or `no requirement yet`; when a
`spec` marker is malformed; or when the committed `tests/audit/scenario-map.csv` differs from the
generated map. It SHALL list each such row or marker under what is wrong with it, SHALL NOT write the
map, and SHALL print one line when the map is sound. When the collection fails it SHALL fail saying
so, distinct from a bad row, and SHALL NOT judge the map. A malformed committed map, or an option that
applies only to the other mode, SHALL be refused before the suite is collected. `make check-all`
SHALL run it.

#### Scenario: a test renamed inside its file
- **GIVEN** a test `test_x` that carries a `spec` marker, a committed map generated from it, and
  `test_x` renamed to `test_y` with its marker
- **WHEN** `make scenario-map` runs and then `make check-map` runs
- **THEN** the map holds the row of `test_y` with the mapping of `test_x`, no row of `test_x`, and
  `make check-map` passes

#### Scenario: a committed map that was not regenerated
- **GIVEN** a test whose `spec` marker changed and a committed map not regenerated since
- **WHEN** `make check-map` runs
- **THEN** it fails, listing the committed row and the generated row that differ and naming
  `make scenario-map`, and the map is unchanged

#### Scenario: a row names a requirement the specs do not hold
- **GIVEN** a `spec` marker whose requirement is in no spec of its capability
- **WHEN** `make check-map` runs
- **THEN** it fails, naming the test and the requirement

#### Scenario: a row names a scenario of another requirement
- **GIVEN** a `spec` marker naming requirement A and a scenario that the spec holds under
  requirement B only
- **WHEN** `make check-map` runs
- **THEN** it fails, naming the test

#### Scenario: a none row without a reason
- **GIVEN** a test marked `spec(none="because")`
- **WHEN** `make check-map` runs
- **THEN** it fails, naming the test as inconsistent

#### Scenario: a malformed marker
- **GIVEN** a `spec` marker with no capability and no `none`, or with an argument it does not know
- **WHEN** `make check-map` runs
- **THEN** it fails, naming the test under malformed markers

#### Scenario: an option of the other mode
- **GIVEN** `--allow-unmapped` without `--check`
- **WHEN** the map tool runs
- **THEN** it refuses the option, naming it, before collecting the suite

#### Scenario: a map in step with the suite
- **GIVEN** a suite whose every test has a sound `spec` marker and a committed map generated from them
- **WHEN** `make check-map` runs
- **THEN** it passes, prints one line saying so, and the map is unchanged

#### Scenario: the collection fails
- **GIVEN** a test module that cannot be imported
- **WHEN** `make check-map` runs
- **THEN** it fails saying the collection failed, lists no row, and the map is unchanged

### Requirement: Every test is mapped to what it serves

Every test function SHALL carry, on itself, its class or its module, at least one `spec` marker
naming the most specific level it serves (scenario, requirement, capability), or
`spec(none=<reason>)` with one of the reasons `tooling`, `design decision <id>`, `test helper` or
`no requirement yet`. The `spec` markers of the closest of the function, its class and its module
that holds any SHALL apply, and SHALL replace those further out. Each applying marker SHALL give one
row. A test that pytest-bdd generates SHALL take its markers from its module's scenario table, keyed
by its Gherkin scenario title, before its module's default. `make scenario-map` SHALL write
`tests/audit/scenario-map.csv` from the markers, in a fixed order and with the columns `test`,
`level`, `capability`, `requirement`, `scenario`, `confidence`, `evidence`; on a branch whose map is
in step it SHALL change no byte and SHALL exit zero. The map SHALL NOT be edited by hand.

#### Scenario: a test that serves no requirement
- **GIVEN** a test of the repository's own tooling marked `spec(none="tooling")`
- **WHEN** the map is generated
- **THEN** its row has level `none`, confidence `none` and evidence starting with `tooling`

#### Scenario: a test's own marker replaces its module's default
- **GIVEN** a module whose `pytestmark` names requirement A, and in it a test marked with scenario s
  of requirement B
- **WHEN** the map is generated
- **THEN** the test has one row, for scenario s of B, and every unmarked test of the module has one
  row for A

#### Scenario: a test that serves several scenarios
- **GIVEN** a test carrying two `spec` markers, for scenarios s1 and s2
- **WHEN** the map is generated
- **THEN** the test has two rows, one per scenario

#### Scenario: a generated feature test
- **GIVEN** a feature module whose scenario table maps the Gherkin title "T" to scenario s
- **WHEN** the map is generated
- **THEN** the test pytest-bdd generates for "T" has the row of scenario s

#### Scenario: refreshing a map in step
- **GIVEN** a branch whose `make check-map` passes
- **WHEN** `make scenario-map` runs
- **THEN** it exits zero and the committed map is unchanged

#### Scenario: two branches add tests
- **GIVEN** two branches that each add marked tests and regenerate the map, the first merged
- **WHEN** the second is brought up to date and its map conflicts
- **THEN** taking either side of the map and running `make scenario-map` gives a map with the rows of
  both branches' tests, and `make check-map` passes

### Requirement: Relative links in the living specs resolve

`make check-docs` SHALL fail when a Markdown link in `openspec/specs/` names, by a relative path,
a file that does not exist, naming the spec and the link; a link with a title and a target holding
balanced parentheses SHALL be read like any other. A URL, an anchor within the page and a link
inside code SHALL NOT be checked. `make fix-spec-links` SHALL rewrite a broken relative link whose
path, without its leading `../` segments, names exactly one existing file, to the relative path of
that file, keeping the link's title, SHALL leave and report every other broken link, and SHALL
leave every resolving link as it is.

#### Scenario: a link the archive left one level too deep
- **GIVEN** a spec in `openspec/specs/` whose relative link to an existing docs page has one `../`
  too many
- **WHEN** `make check-docs` runs
- **THEN** it fails, naming the spec and the link

#### Scenario: a broken link with a title
- **GIVEN** a spec holding `[a](gone.md "t")`, and `gone.md` does not exist
- **WHEN** `make check-docs` runs
- **THEN** it fails, naming the spec and the link

#### Scenario: the fixer repairs the depth
- **GIVEN** that spec
- **WHEN** `make fix-spec-links` runs, then `make check-docs`
- **THEN** the link names the page at the right depth and `make check-docs` passes; a second
  `make fix-spec-links` changes nothing

#### Scenario: a link the fixer cannot place
- **GIVEN** a broken link whose path names no existing file, or several
- **WHEN** `make fix-spec-links` runs
- **THEN** the link is unchanged, and the run names it and exits non-zero

#### Scenario: links that are not checked
- **GIVEN** a spec holding a URL, a link to an anchor of the page and a link inside a code block
- **WHEN** `make check-docs` runs
- **THEN** none of them fails the check

### Requirement: The CHANGELOG has a section for the released version

`make check-docs` SHALL fail when `CHANGELOG.md` holds no `## [V] - YYYY-MM-DD` section for the
version `V` in `VERSION`, when that section does not link the GitHub release `vV`, when any
section, *Unreleased* included, repeats a `###` heading, or when the foot lacks the `[V]` link or
the `[Unreleased]` link compared from the topmost version section. A section cut for a version
above `V`, before its release merges, SHALL NOT fail it. Each failure SHALL name what to write.

#### Scenario: a release merged without the cut
- **GIVEN** `VERSION` holds `0.23.0` and `CHANGELOG.md` has no `[0.23.0]` section
- **WHEN** `make check-docs` runs
- **THEN** it fails, naming the missing `[0.23.0]` section and the release procedure

#### Scenario: a section with two Added headings
- **GIVEN** a version section that holds `### Added` twice
- **WHEN** `make check-docs` runs
- **THEN** it fails, naming the section and the heading

#### Scenario: a changelog cut at the release
- **GIVEN** the section of the version in `VERSION`, its release link, one heading of each kind and
  both foot links
- **WHEN** `make check-docs` runs
- **THEN** the changelog raises no failure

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

### Requirement: A module holds at most 300 lines

Every Python module of `rdf_persistence/`, `rdf_persistence_generation/` and the toolkit's
test-control distribution SHALL hold at most 300 lines, counted as the lines of its text. A module
under a `generated` package SHALL NOT be counted, since it is written by the generator. A module MAY
be exempt only when it holds one concern that cannot be split, with the reason written beside the
exemption. A module over the limit MAY be listed with a ceiling, the number of lines it may not
pass, until it is split; a listed module at or under the limit, or no longer present, SHALL be
dropped from the list. The unit tests SHALL check every rule of this requirement.

#### Scenario: a new module over the limit
- **WHEN** a module of 301 lines that is not listed is added to `rdf_persistence/`
- **THEN** the unit tests fail and name the module and its line count

#### Scenario: a module at the limit
- **WHEN** a module of `rdf_persistence_generation/` holds exactly 300 lines
- **THEN** the size check passes

#### Scenario: a module of the test-control distribution over the limit
- **WHEN** a module of 301 lines that is not listed is added to the test-control distribution's package
- **THEN** the unit tests fail and name the module and its line count

#### Scenario: a listed module grows past its ceiling
- **GIVEN** a module listed with a ceiling of 2188 lines
- **WHEN** it grows to 2189 lines
- **THEN** the unit tests fail and name the module, its lines and its ceiling

#### Scenario: a listed module that was split
- **GIVEN** a module listed with a ceiling
- **WHEN** it shrinks to 300 lines or fewer, or is removed
- **THEN** the unit tests fail and say to drop it from the list

#### Scenario: a generated module
- **WHEN** a module under a `generated` package holds 1,135 lines
- **THEN** the size check passes

#### Scenario: an exempt module
- **GIVEN** the package root's table of public names is exempt, with its reason
- **WHEN** it holds more than 300 lines
- **THEN** the size check passes

### Requirement: A change cannot be archived without the pages it owes

The repository SHALL hold a register, `docs/pages-owed.toml`, of the docs pages that OpenSpec
changes owe, each row naming the page's path, its gap id, its navigation section and its change.
`make check-docs` SHALL fail when a row names a change that is neither active nor archived, when a
row's change is archived and its page does not exist, and when a page that exists is listed in the
navigation outside the section its row names; each failure SHALL name the row or the page it
concerns, and a failure about a change SHALL name that change.

#### Scenario: a change archived without its page
- **GIVEN** a row owing `howto/typescript-client.adoc` to change `typed-ts-client`
- **AND** the change folder archived and the page absent
- **WHEN** `make check-docs` runs
- **THEN** it fails with `typed-ts-client is archived but owes howto/typescript-client.adoc`

#### Scenario: a row names no change
- **GIVEN** a row whose change is `b` and only the archive folder `2026-01-01-ab` exists
- **WHEN** `make check-docs` runs
- **THEN** it fails, naming the row's page and the change `b`

#### Scenario: a page in the wrong navigation section
- **GIVEN** a present page whose row names section `How-to: clients and surfaces`
- **AND** the navigation listing it under `Reference`
- **WHEN** `make check-docs` runs
- **THEN** it fails, naming the page, `Reference` and `How-to: clients and surfaces`

#### Scenario: a change still in delivery
- **GIVEN** a row whose change is active and whose page does not exist yet
- **WHEN** `make check-docs` runs
- **THEN** the row causes no failure

### Requirement: The client tutorial's example typechecks against its generated client

`make check-example` SHALL, for an example holding `web/package.json`, install the web project's
locked dependencies, type the API from the OpenAPI document dumped from the example's app and typecheck the web
project, after the example's code is generated, against the working tree and in the nightly run
against the pinned release; any failing step SHALL fail the run and name the step `web`.

#### Scenario: the client changes under the tutorial
- **GIVEN** the client tutorial's example and a toolkit change that renames the items field of a listing page
- **WHEN** `make check-example` runs
- **THEN** it fails at step `web`, with the typecheck error

#### Scenario: an example without a web project
- **GIVEN** an example with no `web/package.json`
- **WHEN** `make check-example` runs
- **THEN** no web step runs and the other steps decide the result

### Requirement: Every docs partial is included

`make check-docs` SHALL fail when a file under the docs module's `partials/` folder, of any suffix,
is named by no `include::partial$` line of a page or of a partial that is itself included, naming
the file.

#### Scenario: a partial nobody shows
- **GIVEN** `partials/model/rp_prefixes.mmd` exists and no page or used partial includes it
- **WHEN** `make check-docs` runs
- **THEN** it fails naming `model/rp_prefixes.mmd`

#### Scenario: a partial included through another partial
- **GIVEN** a page includes partial `a.adoc` and `a.adoc` includes partial `b.adoc`
- **WHEN** `make check-docs` runs
- **THEN** the partial check passes for both

### Requirement: The docs carry an index for agents

The repository root SHALL hold `llms.txt`, written by `docs/tools/reference.py` from `nav.adoc` and
each page's `:description:`: a title, a one-line summary, a line saying the links are relative to
the repository at the release read and where `partial$` and `example$` files live, a "Read first"
section opening with `for-agents.adoc`, then one section per nav section with each page's label,
relative path and description. The sections "Contribute" and "Archive" SHALL be left out. A nav page
without a `:description:` SHALL make the tool fail, naming the page.

#### Scenario: an archived page is not offered to agents
- **GIVEN** a page listed only under the nav section "Archive"
- **WHEN** `make docs-reference` writes `llms.txt`
- **THEN** the page does not appear in it

#### Scenario: a page without a description
- **GIVEN** a page in the "Reference" nav section without a `:description:` line
- **WHEN** `make docs-reference` runs
- **THEN** it fails naming the page

### Requirement: Every implementation of a port runs its conformance suite

The test suite SHALL fail when a class of the package has every public method of a port that has
a conformance suite, and no test runs that suite on it, unless the class is listed as refusing or
passing through.

#### Scenario: a new adapter without a suite run
- **WHEN** an adapter of a port is added and no test runs the port's suite on it
- **THEN** the coverage test fails and names the class

### Requirement: A tester profile explores the properties widely

The test configuration SHALL register a Hypothesis profile `tester` with 1000 examples, chosen by
`HYPOTHESIS_PROFILE`, and no gate SHALL select it.

#### Scenario: a wide run by hand
- **WHEN** a test runs with `HYPOTHESIS_PROFILE=tester`
- **THEN** each property draws up to 1000 examples

### Requirement: The full gate runs the tier's shared checks

`make check-all` SHALL run every check the tier of `quality-profile.toml` enforces, and `make
check-profile` SHALL fail when an enforced check is left out of it. The shared Semgrep gating rules
and the reason rule for suppressions SHALL fail on `rdf_persistence/`,
`rdf_persistence_generation/` and test control, and SHALL only report on `tests/`.

#### Scenario: the packages gate and the tests report
- **WHEN** the commands of `make check-semgrep` are listed
- **THEN** the gating and reason rules fail on the two packages and test control, and no command
  that scans `tests/` fails on a finding

#### Scenario: the full gate keeps the type checks
- **WHEN** the commands of `make check-all` are listed
- **THEN** they type-check the generated code, the generated TypeScript, that of the OpenAPI
  document, the typed client and the web project

#### Scenario: an enforced check removed from the gate
- **GIVEN** `check-records` is taken out of the Makefile's `CHECKS`
- **WHEN** `make check-profile` runs
- **THEN** it fails naming `check-records`

### Requirement: Architecture records are checked

`make check-records` SHALL fail when a record row of `architecture/` breaks its schema, names as
present something that does not exist, or when a planned or present record changed since a person
listed in `architecture/readers.txt` last read the page. `make check-all` SHALL run it.

#### Scenario: the full gate reads the records
- **WHEN** the commands of `make check-all` are listed
- **THEN** they check the record tables and the reading of the architecture page

### Requirement: The docs checks cover the architecture module

`make check-docs` SHALL apply to the pages of `architecture/` the checks it applies to the `ROOT`
module's pages: consumer terms, navigation, page quadrant and date, includes, and links with their
anchors, links between the two modules included. A `:page-aliases:` of a moved page SHALL count as
the page it had before.

#### Scenario: a broken anchor across modules
- **GIVEN** a `ROOT` page links to `xref:architecture:index.adoc#gone[...]`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page and the anchor

#### Scenario: a consumer term in the architecture module
- **GIVEN** a page of `architecture/` that names the first consumer
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page and the term

### Requirement: CI runs the record checks

The CI workflow SHALL run, on a pull request into `develop` that it runs for, a job `artefacts`
that runs `make check-artefacts`: the enforced checks the artefact registry cites.

#### Scenario: the artefacts job
- **WHEN** the CI workflow is read
- **THEN** its job `artefacts` runs `make check-artefacts` against the base branch, with the full
  history
