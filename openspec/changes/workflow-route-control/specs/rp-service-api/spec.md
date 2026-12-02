## MODIFIED Requirements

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

A class the consumer names in `install_service`'s `declined_moves` SHALL have no such route and no
such operation in the OpenAPI document; its `GET …/transitions` SHALL stay. A name that is not a
served root class under a workflow SHALL stop `install_service` with a `ValueError` naming it.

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

#### Scenario: a declined move is not served
- **GIVEN** a service that names a class under a workflow in `declined_moves`
- **WHEN** a caller posts a move to one of its aggregates
- **THEN** the answer is 405 and the aggregate's state is unchanged
- **AND** the OpenAPI document describes no move for that class and still describes its moves' history
- **AND** a move of another class under the workflow still answers 200

#### Scenario: the consumer's own move on a declined path
- **GIVEN** a class in `declined_moves` and a consumer route `POST …/transitions` for it added after `install_service`
- **WHEN** a caller posts to it
- **THEN** the consumer's route answers

#### Scenario: a declined name that cannot be declined
- **WHEN** `declined_moves` names a class the schema does not serve, or a served class under no workflow
- **THEN** `install_service` raises `ValueError` naming it

## ADDED Requirements

### Requirement: A route that repeats a toolkit route stops the start

When the service starts, a route registered after `install_service` whose method and path (its
parameter names aside) equal those of a route the toolkit mounted SHALL stop the start with a
`ValueError` naming the method and the path, before any database is created or migrated. Routes
registered before `install_service`, routes with another method, and mounted applications SHALL
not stop it.

#### Scenario: a later route repeats the move
- **GIVEN** a service that declines no move, and a consumer route `POST …/transitions` of a class under a workflow, added after `install_service` with other parameter names
- **WHEN** the service starts
- **THEN** it raises `ValueError` naming `POST`, the path and `declined_moves`
- **AND** no database was created

#### Scenario: a later included router repeats the move
- **GIVEN** a consumer router holding `POST …/transitions` of a class under a workflow, included after `install_service`
- **WHEN** the service starts
- **THEN** it raises `ValueError` naming `POST` and the path

#### Scenario: a later route repeats another generic route
- **GIVEN** a consumer route `PUT` on an aggregate's member path, added after `install_service`
- **WHEN** the service starts
- **THEN** it raises `ValueError` naming `PUT` and the path

#### Scenario: routes that do not clash
- **GIVEN** a later `PATCH` on an aggregate's member path, a later `GET` on a path the toolkit does not serve, and a mounted application
- **WHEN** the service starts
- **THEN** it starts

#### Scenario: an earlier route keeps overriding
- **GIVEN** a consumer route `POST …/transitions` registered before `install_service`
- **WHEN** the service starts and a caller posts to it
- **THEN** it starts and the consumer's route answers

#### Scenario: a prefix
- **GIVEN** a service installed with `prefix="/api"` and a later clashing route under `/api`
- **WHEN** the service starts
- **THEN** it raises `ValueError` naming the full path
