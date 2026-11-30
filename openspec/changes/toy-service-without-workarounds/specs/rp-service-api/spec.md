## ADDED Requirements

### Requirement: The router moves an aggregate along its workflow

For every served aggregate root whose class follows a workflow, service-written roots included,
the router SHALL serve `POST /{tenant_segment}/{t}/{rp_path}/{id}/transitions`, taking a JSON body
`TransitionRequest` (`target_state`, the name of a state, required; `comment`, optional) and a
required `If-Match`. It SHALL admit a caller who may read the aggregate, and SHALL then make the
move exactly as `Collaboration.transition` does, with its refusals, and with no write transformer
and no aggregate validator. A move SHALL answer `200` with the aggregate's document, as a read
represents it, and its `ETag`. A refusal SHALL be the problem response the other generic routes
give for the same error: `403` for a missing role of the edge or a Prohibition, `404` when the
caller sees nothing of the aggregate or the IRI holds another class, `409` for a stale version or
no such edge or state, `415` for a body that is not JSON, `422` for a body that does not fit
`TransitionRequest` or a required comment missing, `428` without `If-Match`; nothing SHALL change
on a refusal. A class under no workflow SHALL have no such route. The OpenAPI document SHALL
describe the operation.

#### Scenario: a librarian sends a book to review
- **GIVEN** a book in `draft` and a caller granted `librarian`
- **WHEN** it posts `{"target_state": "in_review"}` to the book's `transitions` with the book's `ETag` in `If-Match`
- **THEN** the answer is 200 with the book in `in_review` and a new `ETag`

#### Scenario: a reviewer who may not edit accepts the book
- **GIVEN** a book in `in_review`, an edge from `in_review` to `accepted` for `reviewer`, and a
  caller granted only `reviewer`, which may read but not modify
- **WHEN** it posts `{"target_state": "accepted"}` with the book's `ETag`
- **THEN** the answer is 200 with the book in `accepted`
- **AND** the same caller's `PUT` of the book answers 403

#### Scenario: a role not on the edge
- **GIVEN** a book in `in_review`, the edge to `accepted` for `reviewer` only, and a caller
  granted only `librarian`
- **WHEN** it posts `{"target_state": "accepted"}` with the book's `ETag`
- **THEN** the answer is 403 and the book stays in `in_review`

#### Scenario: a stale version
- **GIVEN** a book moved since the caller read its `ETag`
- **WHEN** the caller posts a move with the `ETag` it read
- **THEN** the answer is 409 and the book's state is unchanged

#### Scenario: no If-Match
- **WHEN** a caller posts a move with no `If-Match`
- **THEN** the answer is 428 and nothing changes

#### Scenario: a required comment missing
- **GIVEN** a book in `in_review`, and the edge back to `draft` requires a comment
- **WHEN** a caller holding the edge's role posts `{"target_state": "draft"}` with the book's `ETag`
- **THEN** the answer is 422 and the book stays in `in_review`

#### Scenario: a class under no workflow
- **GIVEN** a served root whose class follows no workflow
- **WHEN** a caller posts a move to one of its aggregates
- **THEN** the answer is 404 and the OpenAPI document describes no move for that class
