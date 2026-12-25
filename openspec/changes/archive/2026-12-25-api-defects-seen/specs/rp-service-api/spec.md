## ADDED Requirements

### Requirement: A consumer's own model keeps its schema in the document

When a consumer's own route uses a class with the name of a component the service publishes, and
the service does not publish that class itself, the OpenAPI document SHALL list the class under its
module-qualified name and the consumer's route SHALL refer to it so. The service's component, the
toolkit routes' references to it and those written by hand SHALL be unchanged. The service SHALL NOT
rename a generated class, a toolkit class or a registered refusal problem for its name.

#### Scenario: a model named like a toolkit component
- **GIVEN** a consumer's route that answers its own class `Problem` of the module `shop.routes`, with the field `mine`
- **WHEN** the OpenAPI document is built
- **THEN** the route refers to the component `shop__routes__Problem`, which has `mine`, and `Problem` is the toolkit's

#### Scenario: a route that answers a generated class
- **GIVEN** a consumer's route that answers the generated class `Book`
- **WHEN** the OpenAPI document is built
- **THEN** the route refers to the component `Book`, and no second component describes it

## MODIFIED Requirements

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
with a control character, or longer than 255 bytes in UTF-8, SHALL be `422`; so SHALL a media type
of the file with a control character or a character above U+00FF, which no header can carry. Spaces at the end of the media type SHALL be dropped. A body over `max_file_bytes` for the file (setting, default 33554432) SHALL be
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

#### Scenario: a media type no header can carry
- **WHEN** a caller posts a `file` part whose media type holds the character U+0100
- **THEN** the answer is 422 naming the media type, and nothing is stored

#### Scenario: a media type that ends in a space
- **WHEN** a caller posts a `file` part whose `Content-Type` is `text/plain` followed by a space
- **THEN** the file's media type is `text/plain`
