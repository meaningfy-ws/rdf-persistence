## ADDED Requirements

### Requirement: A session's concerns live in their own modules behind one face

`rdf_persistence/persistence/services/session.py` SHALL hold the session's face only: `Session`
and `open_session`. Each concern of a session (the triples a graph stores, the request a commit
sends, the shared scope, the write-guard port, the reads of aggregates, the relay outbox, the
loaded graphs, the transaction, its ledger, its request and its refusals) SHALL live in a module of
its own of at most 300 lines, and no such module SHALL import the face but for a type hint under
`TYPE_CHECKING`. The public members of `Session` and `Transaction` and the parameters of
`open_session` SHALL keep their names and signatures through the split, but for the added optional
`catalogue` keyword; `Session` and `open_session` SHALL stay root names of `rdf_persistence`.

#### Scenario: the face keeps its members
- **GIVEN** the names and signatures of the public members of `Session` and `Transaction` and of `open_session`, recorded before the split
- **WHEN** the face test runs after any stage of the split
- **THEN** every recorded member is there with its recorded signature, and `Session.__init__` and `open_session` have one more optional keyword, `catalogue`

#### Scenario: a part imports the face
- **WHEN** a module of the session's parts imports `rdf_persistence.persistence.services.session` outside `TYPE_CHECKING`
- **THEN** the developer checks fail and name the module and line: `make check-architecture` for a part whose edge is not one of the four named type-hint exceptions, and the session scope test for any part, those four included

#### Scenario: the root names do not move
- **WHEN** a consumer imports `Session` and `open_session` from `rdf_persistence`
- **THEN** it gets the objects defined in `rdf_persistence.persistence.services.session`, with no warning
