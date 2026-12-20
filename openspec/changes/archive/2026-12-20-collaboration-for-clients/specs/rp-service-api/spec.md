## ADDED Requirements

### Requirement: The router serves taking and dropping an aggregate

For every served aggregate root class whose workflow is assignable, the router SHALL serve
`POST /{tenant_segment}/{t}/{rp_path}/{id}/assignees/self` and
`DELETE /{tenant_segment}/{t}/{rp_path}/{id}/assignees/self`, with no body, admitting a caller who
may read the aggregate, adding (`POST`) or removing (`DELETE`) the caller as `rp-workflow`'s
caller-relative assignment does, and answering as `PUT …/assignees` answers: `200` with the
aggregate's document negotiated on `Accept` and its `ETag`. `If-Match` SHALL NOT be read. A
refusal SHALL be the `PUT`'s: `403`, `404`, `406`, and `409` after a second lost race. Declining
the `assignees` family SHALL decline both routes. The OpenAPI document SHALL describe both
operations.

#### Scenario: a reviewer takes a book in one request
- **GIVEN** a book b1 in `in_review` assigned to p2, and a caller granted `reviewer` on an edge leaving `in_review`
- **WHEN** it posts to b1's `assignees/self` without `If-Match`
- **THEN** the answer is 200 with b1's document and a new `ETag`, and b1's assignees are p2 and the caller

#### Scenario: taking twice keeps the version
- **GIVEN** the caller already assigned to b1 at version v8
- **WHEN** it posts to b1's `assignees/self` again
- **THEN** the answer is 200 with `ETag` v8, and b1's `assignments` gained no record

#### Scenario: declined with its family
- **GIVEN** `install_service(..., declined_routes={"assignees"})`
- **WHEN** a caller posts to a book's `assignees/self`
- **THEN** no toolkit route answers it, and the OpenAPI document holds no `assignees/self` operation

### Requirement: The router serves the principals a tenant may assign

When at least one served class follows an assignable workflow, the router SHALL serve
`GET /{tenant_segment}/{t}/rp-assignable` to a caller who may read the tenant, answering `200`
with an `AssignablePage` (`principals`, `total`, `limit`, `offset`) of the list `rp-workflow`
defines, paged by `limit` and `offset`; each item SHALL carry `principal`, `tenant_roles` and, when
known, `display_name`, and no other key. A query key other than `limit` and `offset`, or one out of
range, SHALL be `400`. Declining the `assignees` family SHALL decline the route.

#### Scenario: a screen lists who it may assign
- **GIVEN** a tenant granting p1 `reviewer` and p2 `librarian`, and an identity port naming p1 "Ada"
- **WHEN** a reader of the tenant gets `rp-assignable`
- **THEN** the answer is 200, p1 with `display_name` "Ada" and `tenant_roles` `reviewer`, then p2 with `tenant_roles` `librarian`, and no item has an `email`

#### Scenario: a kit without an identity
- **GIVEN** a kit built without an identity
- **WHEN** a reader of the tenant gets `rp-assignable`
- **THEN** the answer is 200 and no item has a `display_name`

### Requirement: The router serves a thread by its target's IRI

When the thread routes are served, the router SHALL serve
`GET /{tenant_segment}/{t}/rp-comments?target=<iri>` and
`POST /{tenant_segment}/{t}/rp-comments?target=<iri>`, checking `read` (`GET`) or `annotate`
(`POST`, before the body is read) on the target, then answering exactly as the thread routes of
the target's own path answer, with the page fields `rp-discussion` defines; a `POST` SHALL answer
`201` with `Location` set to the target's own `comments` path. A missing or repeated `target` SHALL
be `400`; a `target` refused as `rp-discussion` says SHALL be `404` with one problem body for every
cause. Declining the `comments` family SHALL decline both routes.

#### Scenario: post by IRI, read on the path
- **GIVEN** a book b1 and a caller granted `reviewer`, which permits `annotate`
- **WHEN** it posts `{"body_value": "Check the dates"}` to `rp-comments?target=<b1's IRI>`
- **THEN** the answer is 201 with `Location` b1's `comments` path, and b1's own thread lists the comment

#### Scenario: no annotate, no body read
- **GIVEN** a caller granted only `reader` on b1
- **WHEN** it posts a body over `max_body_bytes` to `rp-comments?target=<b1's IRI>`
- **THEN** the answer is 403 and nothing is stored

#### Scenario: a target outside the tenant
- **WHEN** a caller reads `rp-comments?target=<an IRI of another tenant>`
- **THEN** the answer is 404 with the same body as for an IRI of the tenant that names nothing

### Requirement: The thread page names its authors and roles over HTTP

`ThreadPage` SHALL carry `authors` (items of `PersonName`: `principal`, optional `display_name`),
`audience_roles` and `caller_roles`, set as `rp-discussion` defines, on every thread route. The
OpenAPI document SHALL describe them.

#### Scenario: the page over HTTP
- **GIVEN** a comment on b1 by p1, whom the identity port names "Ada", and a caller granted `reviewer`
- **WHEN** the caller gets b1's `comments`
- **THEN** the page's `authors` is p1 named "Ada", and its `caller_roles` is `reviewer`
