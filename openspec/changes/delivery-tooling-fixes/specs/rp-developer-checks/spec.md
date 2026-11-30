## ADDED Requirements

### Requirement: The scenario map names only collected tests

`make check-map` SHALL collect the test suite and SHALL fail when a row of
`tests/audit/scenario-map.csv` names a test the collection does not hold, listing each such row.
It SHALL NOT write the map. When the collection fails, it SHALL fail saying so, distinct from a
stale row, and SHALL NOT judge the map. `make check-all` SHALL run it.

#### Scenario: a test renamed inside its file
- **GIVEN** a map row naming `test_x` of a test file, and `test_x` renamed to `test_y` in that file
- **WHEN** `make check-map` runs
- **THEN** it fails, naming the row of `test_x`, and the map is unchanged

#### Scenario: a map in step with the suite
- **GIVEN** a map whose every row names a collected test
- **WHEN** `make check-map` runs
- **THEN** it passes and the map is unchanged

#### Scenario: the collection fails
- **GIVEN** a test module that cannot be imported
- **WHEN** `make check-map` runs
- **THEN** it fails saying the collection failed, lists no stale row, and the map is unchanged

### Requirement: Refreshing the map reports the unmapped tests of the change

`make refresh-map` SHALL list, and exit non-zero on, the collected tests with no row whose test
file changed against `BASE` or is untracked, and SHALL report the other collected tests with no
row as one count. Asked for all, it SHALL list every collected test with no row. Run on a branch
whose map is in step with the suite, it SHALL change no row.

#### Scenario: a new test file with no rows
- **GIVEN** a branch that adds a test file of two tests with no row
- **WHEN** `make refresh-map` runs
- **THEN** it lists the two tests, reports the other unmapped tests as a count, and exits non-zero

#### Scenario: no change of the branch is unmapped
- **GIVEN** a branch whose changed test files are all mapped, and older tests with no row
- **WHEN** `make refresh-map` runs
- **THEN** it reports the older tests as a count, lists none, exits zero and changes no row

### Requirement: Relative links in the living specs resolve

`make check-docs` SHALL fail when a Markdown link in `openspec/specs/` names, by a relative path,
a file that does not exist, naming the spec and the link. A URL, an anchor within the page and a
link inside code SHALL NOT be checked.

#### Scenario: a link the archive left one level too deep
- **GIVEN** a spec in `openspec/specs/` linking to `../../changes/x/design.md`, which does not exist
- **WHEN** `make check-docs` runs
- **THEN** it fails, naming the spec and the link

#### Scenario: links that are not checked
- **GIVEN** a spec holding a URL, a link to an anchor of the page and a link inside a code block
- **WHEN** `make check-docs` runs
- **THEN** none of them fails the check
