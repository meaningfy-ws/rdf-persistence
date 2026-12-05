## MODIFIED Requirements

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
