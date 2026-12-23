## MODIFIED Requirements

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

## ADDED Requirements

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
