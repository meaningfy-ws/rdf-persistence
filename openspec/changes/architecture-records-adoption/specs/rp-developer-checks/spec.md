## ADDED Requirements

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
