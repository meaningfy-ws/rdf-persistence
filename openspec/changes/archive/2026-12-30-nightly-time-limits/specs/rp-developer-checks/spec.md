## MODIFIED Requirements

### Requirement: A test cannot hang the checks

Every pytest run, parallel (xdist) or serial, SHALL stop a test that runs longer than 120 s (300 s in
the nightly feature shards), fail it naming it, and run the next test (the worker survives). A test
marked `slow` MAY carry its own `pytest.mark.timeout`, set from its measured time and at most 600 s;
no other test SHALL carry one, except a test the tooling test names with its reason (a race whose own
watchdog must report before pytest stops it, or a test that traces every allocation). Every CI job
SHALL stop after 30 minutes, except the nightly generator job (45 minutes) and the nightly unit and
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
