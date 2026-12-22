## ADDED Requirements

### Requirement: An oversized service module lives in parts behind its face

A module that `oversized-modules` split SHALL keep its face at its old path, each public member
keeping its name and signature, and each concern it held SHALL live in a part of at most 300 lines.
A face SHALL compose its parts and no part SHALL import its face outside `TYPE_CHECKING`. A moved
name SHALL be imported from its part, never re-exported. The face SHALL hold at most 300 lines, but
a face the owner chose to keep longer SHALL be listed in the size guard, measured, with the reason.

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
- **THEN** `problems.py`, `kit_wiring.py`, `service.py`, `documents.py` and `aggregates.py` and `session.py` are not listed with a ceiling, and `kit.py` is the only entry left, at its measured count with the reason beside it
