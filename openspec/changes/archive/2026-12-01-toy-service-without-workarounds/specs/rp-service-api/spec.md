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
on a refusal. A class under no workflow SHALL have no such route. On a parent's route, a stored
aggregate of a subclass SHALL move by the workflow its stored class follows. The OpenAPI document
SHALL describe the operation.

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

#### Scenario: a subclass moved on its parent's route
- **GIVEN** a served root under a workflow, and an aggregate of a subclass of it stored through the parent's route
- **WHEN** a caller holding the edge's role posts a move to the parent's route with the aggregate's `ETag`
- **THEN** the answer is 200 with the aggregate, still of the subclass, in the target state
- **AND** the move follows the workflow the subclass follows, its own when it names one

#### Scenario: a class under no workflow
- **GIVEN** a served root whose class follows no workflow
- **WHEN** a caller posts a move to one of its aggregates, or reads its moves
- **THEN** each answer is 404 and the OpenAPI document describes neither operation for that class

### Requirement: The router serves an aggregate's moves

For every served aggregate root whose class follows a workflow, service-written roots included,
the router SHALL serve `GET /{tenant_segment}/{t}/{rp_path}/{id}/transitions`, answering a
`TransitionPage`: one page (`limit`, `offset`, as a listing pages) of the `Transition` records that
`Collaboration.transitions` lists for the aggregate, oldest first, each as the toolkit stores it,
and `total`, the number of records before the page is cut. It SHALL admit a caller who may read the
aggregate, and SHALL refuse as the referrers route does: `400` for a query that holds anything but
`limit` and `offset` in range, `403` when the caller sees the aggregate but may not read it, `404`
when the caller sees nothing of it, or nothing of the route's class is stored at the IRI. The answer
SHALL be JSON. The OpenAPI document SHALL describe the operation.

#### Scenario: the moves of a book
- **GIVEN** a book moved from `draft` to `in_review` by p1, then to `accepted` by p2
- **WHEN** a caller who may read the book gets its `transitions`
- **THEN** the answer is 200 with two records in that order, naming p1 and p2 and the states, and `total` 2

#### Scenario: a page of the moves
- **GIVEN** the same book
- **WHEN** the caller gets its `transitions` with `limit=1&offset=1`
- **THEN** the answer holds the move to `accepted` only, and `total` 2

#### Scenario: a book never moved
- **GIVEN** a book stored in `draft` and never moved
- **WHEN** a caller who may read it gets its `transitions`
- **THEN** the answer is 200 with no record and `total` 0

#### Scenario: a sort is refused
- **WHEN** a caller gets a book's `transitions` with `sort=id`
- **THEN** the answer is 400

#### Scenario: a deleted book
- **GIVEN** a book with two moves, then deleted
- **WHEN** a caller gets its `transitions`
- **THEN** the answer is 404
