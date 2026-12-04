## ADDED Requirements

### Requirement: The router serves an aggregate's thread

For every served aggregate root class, the router SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/comments`, answering `200` with a `ThreadPage` of the
comments `Collaboration.thread` returns for the aggregate, oldest first, paged by `limit` and
`offset`, to a caller who may read the aggregate; and
`POST /{tenant_segment}/{t}/{rp_path}/{id}/comments`, taking a JSON body `CommentRequest`
(`body_value` required; `comment_audience`, `comment_references`, `replies_to` optional), admitting
a caller the policy allows to `annotate` the aggregate before the body is read, then storing the
comment exactly as `Collaboration.comment` does, through a session checked for that caller, and
answering `201` with the stored comment. A refusal SHALL be the problem response the other generic
routes give for the same error: `403` without `annotate`, `404` when the caller sees nothing of the
aggregate or `replies_to` names no comment in its thread, `415` for a body that is not JSON, `422`
for a body that does not fit `CommentRequest`, empty text, an audience naming no defined role, or a
target written by the toolkit; nothing SHALL be stored on a refusal. A schema that does not import
the discussion module SHALL have neither route. The OpenAPI document SHALL describe both
operations.

#### Scenario: a reviewer comments on a book
- **GIVEN** a book b1 and a caller granted `reviewer`, which permits `annotate`
- **WHEN** it posts `{"body_value": "Check the dates"}` to b1's `comments`
- **THEN** the answer is 201 with the stored comment, and b1's thread lists it

#### Scenario: a reader may not comment
- **GIVEN** a book b1 and a caller granted only `reader`
- **WHEN** it posts a comment to b1's `comments`
- **THEN** the answer is 403 and nothing is stored

#### Scenario: an audience hides a comment from the thread
- **GIVEN** a comment on b1 with audience `librarian`
- **WHEN** a caller granted only `reader` reads b1's `comments`
- **THEN** the comment is not in the page, and a caller granted `librarian` sees it

### Requirement: The router serves the assignees of an aggregate under an assignable workflow

For every served aggregate root class whose workflow is assignable, the router SHALL serve
`PUT /{tenant_segment}/{t}/{rp_path}/{id}/assignees`, taking a JSON body `AssigneesRequest`
(`assigned_to`, principal IRIs, possibly empty) and a required `If-Match`, admitting a caller who
may read the aggregate, then replacing the assignees exactly as `Collaboration.assign` does, with
its refusals, and answering `200` with the aggregate's document as a read represents it and its new
`ETag`. For every served class under a workflow, it SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/assignments`, answering a page of the aggregate's
`Assignment` activities, oldest first. A refusal SHALL be: `403` when the caller may not change the
set, `404` when it sees nothing of the aggregate, `409` for a stale version, `422` for a principal
that is not an absolute IRI or an added principal who may not read the aggregate, `428` without
`If-Match`. A class under no workflow SHALL have neither route; a class under a workflow that is
not assignable SHALL have no `PUT …/assignees`. The OpenAPI document SHALL describe each operation
and SHALL say that the library decides who may change the set.

#### Scenario: a librarian assigns a reviewer
- **GIVEN** a book b1 under an assignable workflow and a caller granted `librarian`
- **WHEN** it puts `{"assigned_to": ["<reviewer>"]}` to b1's `assignees` with b1's `ETag` in `If-Match`
- **THEN** the answer is 200 with a new `ETag`, and b1's `assignments` lists one assignment naming the reviewer

#### Scenario: a stale version is refused
- **GIVEN** a book b1 changed since the caller read it
- **WHEN** the caller puts its assignees with the old `ETag`
- **THEN** the answer is 409 and the assignees are unchanged

### Requirement: The router serves a file's content

For every served aggregate root class with the `StoredFile` mixin, the router SHALL serve:
`POST /{tenant_segment}/{t}/{rp_path}`, a `multipart/form-data` body with exactly one `file` part
and one `document` part (the JSON body of the class's other slots), admitted as the generic create
admits; the service SHALL set `file_name`, `media_type`, `byte_size`, `sha256`, `uploaded`,
`uploaded_by` and `file_key` itself, check the aggregate's shapes and form as the generic create does, put the bytes in the tenant's
bucket, then create the aggregate in a session checked for the caller, its aggregate validators
applied, answering `201` with `Location` and `ETag`;
`GET …/{id}/content`, answering the stored bytes with the stored media type,
`X-Content-Type-Options: nosniff`, a `Content-Disposition` of type `attachment` naming the file as
RFC 6266 does (an ASCII `filename` and a UTF-8 `filename*`) and the aggregate's `ETag`, to a caller
who may read it;
`PUT …/{id}/content`, the same multipart body and a required `If-Match`, replacing the bytes and
the aggregate; and `DELETE …/{id}` with a required `If-Match`, removing the aggregate and the blobs
only it names. Each of the three member routes SHALL answer `404`, reading and changing nothing,
when what is stored at the IRI is not of the route's class or a class derived from it. A file name
with a control character, or longer than 255 bytes in UTF-8, SHALL be `422`. A body over `max_file_bytes` for the file (setting, default 104857600) SHALL be
`413` with nothing stored; a `document` part naming a slot the service sets SHALL be `422` naming
it; a body that is not `multipart/form-data` SHALL be `415`. When the aggregate's write is refused,
the bytes put for it SHALL be deleted, or left for the sweep when the delete fails. Content whose
blob is missing SHALL be `404`.

#### Scenario: a scan is uploaded and read back
- **GIVEN** the file class `Scan` and a caller who may create in the tenant
- **WHEN** it posts a `file` part of 120 kB of `application/pdf` and a `document` part naming the book it scans
- **THEN** the answer is 201, the scan's `byte_size` is 122880 and its `sha256` is the bytes' digest, and its `content` answers the same bytes as `application/pdf` with `X-Content-Type-Options: nosniff`

#### Scenario: a file route on an aggregate of another class
- **GIVEN** a book b1
- **WHEN** a caller who may delete b1 sends `DELETE` to the scans route with b1's id
- **THEN** the answer is 404 and b1 is unchanged

#### Scenario: a file over the limit is refused
- **GIVEN** `max_file_bytes` of 1000
- **WHEN** a caller posts a `file` part of 1001 bytes
- **THEN** the answer is 413, and neither an aggregate nor a blob is stored

#### Scenario: the client may not set the digest
- **WHEN** a caller posts a `document` part holding `sha256`
- **THEN** the answer is 422 naming `sha256`, and nothing is stored

### Requirement: The router dumps and restores a tenant

The router SHALL serve `GET /{tenant_segment}/{t}/dump` to a caller the policy allows to
`administer` the tenant, answering `200` with the archive `ServiceKit.dump_tenant` writes, as
`application/gzip` with a `Content-Disposition` naming the tenant; and
`POST /{tenant_segment}/restore`, an `application/gzip` body of at most `max_restore_bytes`, to a
caller whose global roles meet the setting `tenant_restorer_roles` (absent: nobody; `*`: every
verified caller), checked before the body is read, restoring it as
`ServiceKit.restore_tenant` does with the caller as creator and answering `201` with the new
tenant's summary and `Location`. An optional `store` query parameter SHALL name the wired store of
the new tenant; a name that is not wired SHALL be `422`, without listing the wired names. A refused
restore SHALL leave no tenant.

#### Scenario: an administrator moves a tenant's content into a new tenant
- **GIVEN** a tenant t1 with books and a stored file, `tenant_restorer_roles` naming `restorer`, and a caller who administers t1 and holds the global role `restorer`
- **WHEN** it gets t1's `dump` and posts the bytes to `restore`
- **THEN** the answers are 200 and 201, and the new tenant holds the same aggregates and the same file content under new IRIs

#### Scenario: a caller without the restorer role may not restore
- **GIVEN** `tenant_restorer_roles` naming `restorer`, and a caller who may create tenants but holds no global role `restorer`
- **WHEN** it posts a dump to `restore`
- **THEN** the answer is 403, the body is not read, and no tenant is created

#### Scenario: restore is closed by default
- **GIVEN** a service whose settings name no `tenant_restorer_roles`
- **WHEN** any verified caller posts a dump to `restore`
- **THEN** the answer is 403 and no tenant is created

#### Scenario: a modifier may not dump
- **GIVEN** a caller who may modify t1 but not administer it
- **WHEN** it gets t1's `dump`
- **THEN** the answer is 403

### Requirement: A tenant created over HTTP may name a wired store

`POST /{tenant_segment}` SHALL accept an optional `store` in `TenantCreate`; the tenant's database
SHALL be created on that wired store, on `default` when none is named. A name that is not a wired
store SHALL be refused with `422`, without listing the wired names, and nothing SHALL be created.

#### Scenario: a tenant on a second store
- **GIVEN** a service wiring the stores `default` and `second`
- **WHEN** a caller who may create tenants posts a tenant with `"store": "second"`
- **THEN** the answer is 201 and the tenant's database is on `second`

#### Scenario: an unknown store
- **WHEN** a caller posts a tenant with `"store": "nowhere"`
- **THEN** the answer is 422 and no tenant is created

### Requirement: A consumer may decline a family of toolkit routes

`install_service` SHALL take `declined_routes`, a collection of family names among `comments`,
`assignees`, `files` and `tenant-dump`. A declined family SHALL have no route and no operation in
the OpenAPI document; a declined `files` SHALL leave a file class with no write route, as before
this family existed. A name outside the four SHALL stop `install_service` with a `ValueError`
naming it. A consumer route that repeats the method and path of a toolkit route it did not decline
SHALL stop the service at start-up, naming both.

#### Scenario: a consumer keeps its own file routes
- **GIVEN** `install_service(..., declined_routes={"files"})`
- **WHEN** a caller posts a multipart body to a file class's collection
- **THEN** no toolkit route answers it, and the OpenAPI document holds no file content operation

#### Scenario: a misspelt family
- **WHEN** `install_service` is called with `declined_routes={"comment"}`
- **THEN** it raises `ValueError` naming `comment`
