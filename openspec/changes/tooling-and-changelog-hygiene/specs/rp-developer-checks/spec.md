## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: CI runs the static checks and the tests in parallel jobs, without containers

The CI workflow SHALL run on pull requests into `develop`, one job per make group, in parallel:
`check-style`, `check-types`, `check-architecture`, `check-spec-docs` with `check-generation` and
`check-map`, and `test-feature`; each group SHALL be a make target that runs alone. It SHALL NOT
run the unit lane or `test-generator`. A nightly workflow SHALL run on a schedule and by hand, on
`develop`: the unit lane in shards whose combined coverage SHALL fail under 80 % of
`rdf_persistence`, and `test-generator`, which SHALL fail under 80 % coverage of
`rdf_persistence_generation`. `test-feature` SHALL fail under 50 %; `test-unit` and `test-feature`
SHALL NOT collect `tests/generator/`. `test-generator` SHALL run the generator's unit, feature and
integration tests. Neither workflow SHALL run container, e2e or Fuseki work; `make test-containers`
runs locally.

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

#### Scenario: a PR that leaves the scenario map behind
- **GIVEN** a PR that renames a test and leaves its map row
- **WHEN** CI runs
- **THEN** the spec, docs and generated code job fails, naming the stale row

### Requirement: The scenario map is in step with the suite and the specs

`make check-map` SHALL collect the test suite and SHALL fail when `tests/audit/scenario-map.csv`
holds a row whose test the collection does not hold, lacks a row for a collected test, names a
capability, requirement or scenario that neither the living specs nor an open change's delta specs
hold, names a scenario that is not one of the row's requirement, or holds a row whose level, named
columns and confidence disagree, or a row of level `none` whose evidence does not start with one of
the reasons `tooling`, `design decision <id>`, `test helper` or `no requirement yet`. It SHALL list each such row under what
is wrong with it, SHALL NOT write the map, and SHALL print one line when the map is sound. When the
collection fails it SHALL fail saying so, distinct from a bad row, and SHALL NOT judge the map. A
malformed map, or an option that applies only to the other mode, SHALL be refused before the suite
is collected. `make check-all` SHALL run it.

#### Scenario: a test renamed inside its file
- **GIVEN** a map row naming `test_x` of a test file, and `test_x` renamed to `test_y` in that file
- **WHEN** `make check-map` runs
- **THEN** it fails, naming the row of `test_x` as stale and `test_y` as unmapped, and the map is
  unchanged

#### Scenario: a row names a requirement the specs do not hold
- **GIVEN** a row whose requirement is in no spec of its capability
- **WHEN** `make check-map` runs
- **THEN** it fails, naming the row

#### Scenario: a row names a scenario of another requirement
- **GIVEN** a row naming requirement A and a scenario that the spec holds under requirement B only
- **WHEN** `make check-map` runs
- **THEN** it fails, naming the row

#### Scenario: a none row without a reason
- **GIVEN** a row of level `none` whose evidence is `none`
- **WHEN** `make check-map` runs
- **THEN** it fails, naming the row as inconsistent

#### Scenario: an option of the other mode
- **GIVEN** `--allow-unmapped` without `--check`, or `--moved` with `--check`
- **WHEN** the map tool runs
- **THEN** it refuses the option, naming it, before collecting the suite

#### Scenario: a map in step with the suite
- **GIVEN** a map with one sound row for every collected test and no other row
- **WHEN** `make check-map` runs
- **THEN** it passes, prints one line saying so, and the map is unchanged

#### Scenario: the collection fails
- **GIVEN** a test module that cannot be imported
- **WHEN** `make check-map` runs
- **THEN** it fails saying the collection failed, lists no row, and the map is unchanged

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
