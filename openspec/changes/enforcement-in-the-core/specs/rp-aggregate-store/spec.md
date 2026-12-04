## MODIFIED Requirements

### Requirement: find filters through references

`Session.find` SHALL accept a keyword whose name is a path, `<reference>.<slot>`, with the same
meaning and refusals as a listing's path filter. On a session opened with no caller it SHALL
ignore prohibitions as it does for every filter; on a session opened for a caller it SHALL leave
out, before it pages, every aggregate a Prohibition of `read` hides from the caller.

#### Scenario: a dotted keyword
- **GIVEN** a book written by an author labelled "Frank Herbert"
- **WHEN** a service calls `find(Book, **{"written_by.label": "Frank Herbert"})`
- **THEN** the book's IRI is returned

#### Scenario: a hidden book through a caller's session
- **GIVEN** two books written by "Frank Herbert", one under a Prohibition of `read` for the caller
- **WHEN** a session opened for the caller calls `find(Book, **{"written_by.label": "Frank Herbert"})`
- **THEN** only the other book's IRI is returned
