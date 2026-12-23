## ADDED Requirements

### Requirement: An oversized service module lives in parts behind its face

A module that `oversized-modules` split SHALL keep its face at its old path, each public member
keeping its name and signature, and each concern it held SHALL live in a part of at most 300 lines.
A face SHALL compose its parts and no part SHALL import its face outside `TYPE_CHECKING`. A moved
name SHALL be imported from its part, never re-exported. The face SHALL hold at most 300 lines; a
face kept longer SHALL be listed in the size guard at its measured count, with the reason.

#### Scenario: a face keeps its members
- **GIVEN** the names, kinds and parameters of the public members of a face, recorded before its split
- **WHEN** its face test runs after the split
- **THEN** every recorded member is there with its recorded parameters

#### Scenario: a moved name is not re-exported
- **GIVEN** `open_session` moved from `session.py` to `session_open.py`
- **WHEN** a test imports `open_session` from `rdf_persistence.persistence.services.session`
- **THEN** the import fails, and the root name `rdf_persistence.open_session` is the same object as before

#### Scenario: the outbox is read through its part
- **GIVEN** a `Session` after stage 3
- **WHEN** a caller reads `session.outbox.pending_activities()`
- **THEN** it answers as `Session.pending_activities()` did, and `Session` has no `pending_activities` attribute

#### Scenario: a part imports its face
- **WHEN** a part imports its face's module outside `TYPE_CHECKING`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: a problem answer keeps its bytes
- **GIVEN** the slug, title and status of each of the 19 problem kinds, recorded before the split
- **WHEN** the face test runs after `problem_kinds` is split from `problems`
- **THEN** every kind answers with the recorded slug, title and status

#### Scenario: the size guard after the last stage
- **WHEN** the size check runs after the last stage of `oversized-modules`
- **THEN** `problems.py`, `kit_wiring.py`, `documents.py`, and `aggregates.py` are not listed with a ceiling, and `session.py` and `kit.py` are each listed at their measured count with the reason beside it

## MODIFIED Requirements

### Requirement: A session's concerns live in their own modules behind one face

`rdf_persistence/persistence/services/session.py` SHALL hold the session's face only: `Session`.
`open_session` SHALL live in `session_open.py`, which sits above the face and builds a `Session`.
Each concern of a session (the triples a graph stores, the request a commit sends, the shared
scope, the write-guard port, the reads of aggregates, the relay outbox, the loaded graphs, the
transaction, its ledger, its request and its refusals) SHALL live in a module of its own of at most
300 lines, and no such module SHALL import the face but for a type hint under `TYPE_CHECKING`. The
public members of `Session` and `Transaction` and the parameters of `open_session` SHALL be those of
the recorded face; the outbox is read through `Session.outbox`. `Session` and `open_session` SHALL
stay root names of `rdf_persistence`.

#### Scenario: the face keeps its members
- **GIVEN** the recorded names and signatures of the public members of `Session` and `Transaction` and of `open_session`
- **WHEN** the face test runs
- **THEN** every recorded member is there with its recorded signature, and there is no public member beside them

#### Scenario: a part imports the face
- **WHEN** a module of the session's parts imports `rdf_persistence.persistence.services.session` outside `TYPE_CHECKING`
- **THEN** the developer checks fail and name the module and line: `make check-architecture` for a part whose edge is not one of the named type-hint exceptions, and the session scope test for any part, those included

#### Scenario: the root names do not move
- **WHEN** a consumer imports `Session` and `open_session` from `rdf_persistence`
- **THEN** it gets the objects defined in `session.py` and `session_open.py`, with no warning
