## ADDED Requirements

### Requirement: Every install instruction names the current release

`make check-docs` SHALL fail, naming the file, when `README.md` or `docs/antora.yml` names a toolkit
version other than that of `VERSION`, or none; and when an install instruction on a page under
`docs/modules/ROOT/pages/`, the upgrade notes aside, does not name the release tag through the site's
version attribute. The release configuration SHALL move the version in both files in the release pull
request.

#### Scenario: a version left behind
- **GIVEN** `VERSION` holds `0.46.0` and the README's install instruction names `v0.45.0`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming `README.md`, `0.45.0` and `0.46.0`

#### Scenario: a page that installs a branch
- **GIVEN** a page whose source table for `rdf-persistence` has `branch = "develop"`
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page

#### Scenario: a literal tag on a page
- **GIVEN** a page with `rdf-persistence@v0.45.0` in an install command
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page and the attribute to use

#### Scenario: every instruction in step
- **GIVEN** `VERSION`, `README.md` and `docs/antora.yml` hold `0.46.0`, and the pages use the attribute
- **WHEN** `make check-docs` runs
- **THEN** the install check passes

## MODIFIED Requirements

### Requirement: A test cannot hang the checks

Every pytest run, parallel or serial, SHALL stop a test after 120 s (300 s in the nightly feature
shards), fail it naming it, and run the next test. A test marked `slow` MAY carry its own
`pytest.mark.timeout`, set from its measured time and at most 600 s; no other test SHALL carry one,
except a test the tooling test names with its reason (a race whose own watchdog must report before
pytest stops it, or a test that traces every allocation). Every CI job SHALL stop after 30 minutes,
except the nightly's generator and version-set jobs (90) and its unit and feature jobs (60).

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

### Requirement: Shards are balanced on durations the nightly keeps fresh

Every sharded test job SHALL split by pytest-split's `least_duration` on the newest durations the
nightly saved, or on the committed `.test_durations` when none is saved; a version-set job SHALL
split on the committed file only and record nothing. The nightly SHALL record and save the durations
of its other unit, feature and generator jobs, also when tests failed. `make test-durations` SHALL
record those lanes, slow unit tests aside, into the committed file. Recording SHALL NOT change what
a lane selects or its coverage floor.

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

#### Scenario: a version-set shard
- **GIVEN** durations saved by an earlier nightly
- **WHEN** a version-set job of the nightly starts
- **THEN** it splits on the committed `.test_durations`, as every other shard of its set does
