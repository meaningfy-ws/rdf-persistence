## ADDED Requirements

<!-- Derived 2026-12-05 from DEC-2 and DEC-3 of docs-client-side (proposal.md), decided by the
     developer on 2026-12-05 (B17-Q2 and B17-Q3 as recommended). -->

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
