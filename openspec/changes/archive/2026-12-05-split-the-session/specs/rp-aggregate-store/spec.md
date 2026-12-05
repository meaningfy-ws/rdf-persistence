## ADDED Requirements

### Requirement: A session reaches its store through one scope

Every query, update and graph upload a session makes, from any of its parts or its transaction,
SHALL go through the session's one `SessionScope`, and only the scope SHALL build the session's
catalogue. A session module that calls the store or builds a catalogue another way SHALL fail the
developer checks, naming the module and the line.

#### Scenario: a part calls the store directly
- **GIVEN** a module of the session's parts that calls `query` on a store it holds
- **WHEN** the developer checks run
- **THEN** they fail, naming that module and line

#### Scenario: a part calls the store through the scope
- **GIVEN** a module of the session's parts that calls `query` on the session's scope
- **WHEN** the developer checks run
- **THEN** they pass

### Requirement: A session reads listings through the catalogue it is given

`open_session` and `Session` SHALL take an optional `catalogue`, a `Catalogue`; `find`,
`find_graphs` and `page` SHALL read through it, and `Session.catalogue` SHALL return it. Without
one, the session SHALL read through a `SparqlCatalogue` over its own store, database and registry,
built once per session, with the results it gave before this change.

#### Scenario: a session given a catalogue
- **GIVEN** a session opened with a catalogue that records each plan it is given
- **WHEN** `find` is called for books labelled "Dune", and `page` for a plan
- **THEN** the catalogue received one walk plan for `find` and the page plan for `page`, and the session returned what the catalogue answered

#### Scenario: a session given no catalogue
- **GIVEN** a session opened without a catalogue
- **WHEN** its `catalogue` is read twice
- **THEN** both reads give the same `SparqlCatalogue`, over the session's store, database and registry
