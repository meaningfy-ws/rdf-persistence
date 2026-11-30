## ADDED Requirements

### Requirement: The scenario map is in step with the suite and the specs

`make check-map` SHALL collect the test suite and SHALL fail when `tests/audit/scenario-map.csv`
holds a row whose test the collection does not hold, lacks a row for a collected test, names a
capability, requirement or scenario that neither the living specs nor an open change's delta specs
hold, or holds a row whose level, named columns and confidence disagree. It SHALL list each such
row under what is wrong with it, and SHALL NOT write the map. When the collection fails it SHALL
fail saying so, distinct from a bad row, and SHALL NOT judge the map. `make check-all` SHALL run
it.

#### Scenario: a test renamed inside its file
- **GIVEN** a map row naming `test_x` of a test file, and `test_x` renamed to `test_y` in that file
- **WHEN** `make check-map` runs
- **THEN** it fails, naming the row of `test_x` as stale and `test_y` as unmapped, and the map is
  unchanged

#### Scenario: a row names a requirement the specs do not hold
- **GIVEN** a row whose requirement is in no spec of its capability
- **WHEN** `make check-map` runs
- **THEN** it fails, naming the row

#### Scenario: a map in step with the suite
- **GIVEN** a map with one sound row for every collected test and no other row
- **WHEN** `make check-map` runs
- **THEN** it passes and the map is unchanged

#### Scenario: the collection fails
- **GIVEN** a test module that cannot be imported
- **WHEN** `make check-map` runs
- **THEN** it fails saying the collection failed, lists no row, and the map is unchanged

### Requirement: Every test is mapped to what it serves

Every test function SHALL have one row in the scenario map, at the most specific level it serves
(scenario, requirement, capability), or at level `none` with one of the reasons `tooling`,
`design decision <id>`, `test helper` or `no requirement yet`. On a branch whose map is in step,
`make refresh-map` SHALL change no row and SHALL exit zero.

#### Scenario: a test that serves no requirement
- **GIVEN** a test of the repository's own tooling that no spec requirement names
- **WHEN** it is mapped
- **THEN** its row has level `none`, confidence `none` and the reason `tooling`

#### Scenario: refreshing a map in step
- **GIVEN** a branch whose `make check-map` passes
- **WHEN** `make refresh-map` runs
- **THEN** it exits zero and changes no row

### Requirement: Relative links in the living specs resolve

`make check-docs` SHALL fail when a Markdown link in `openspec/specs/` names, by a relative path,
a file that does not exist, naming the spec and the link. A URL, an anchor within the page and a
link inside code SHALL NOT be checked. `make fix-spec-links` SHALL rewrite a broken relative link
whose path, without its leading `../` segments, names exactly one existing file, to the relative
path of that file, SHALL leave and report every other broken link, and SHALL leave every
resolving link as it is.

#### Scenario: a link the archive left one level too deep
- **GIVEN** a spec in `openspec/specs/` whose relative link to an existing docs page has one `../`
  too many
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
