## ADDED Requirements

### Requirement: The router serves a tenant's prefix declarations

When the schema imports `rp_prefixes`, the router SHALL serve `GET` and `POST
/{tenant_segment}/{t}/rp-prefixes` and `PUT` and `DELETE /{tenant_segment}/{t}/rp-prefixes/{id}`;
when it does not, none of these routes SHALL exist. `GET` SHALL need `read` on the tenant and answer
every declaration with its id, prefix, namespace and version, sorted by prefix, unpaged. `POST`,
`PUT` and `DELETE` SHALL need `modify` on the tenant. `POST` SHALL answer 201 with the entry and its
`ETag`; `PUT` and `DELETE` SHALL need `If-Match`, answering 428 without it and 409 when it names
another version. A rule of form SHALL answer `422 invalid-prefix-declaration` and a held prefix
`409 prefix-taken`, each a problem whose JSON key `field` names the field, with a detail naming the
value sent. A body of another media type than JSON SHALL answer 415; a JSON body that does not
parse, lacks a field or has another SHALL answer `422 invalid-body`; an `id` that
is not a declaration of the tenant SHALL answer 404. Each listed entry SHALL carry the `id` its
`PUT` and `DELETE` paths take. The OpenAPI document and the served TypeScript SHALL carry the body, the entry,
the list and the problem.

#### Scenario: create then list
- **GIVEN** a member allowed to modify the tenant
- **WHEN** the member creates `epo` for `http://data.europa.eu/a4g/ontology#` and lists the declarations
- **THEN** the create answers 201 with a version, and the list holds `epo` with that version

#### Scenario: a refused field
- **GIVEN** a member allowed to modify the tenant
- **WHEN** the member creates `ex` for `example.org/`
- **THEN** the answer is 422 `invalid-prefix-declaration` with `field` `namespace_iri`

#### Scenario: replace and delete need the current version
- **GIVEN** a declaration at version v1 that was replaced since, now at v2
- **WHEN** a member deletes it without `If-Match`, then with v1, then with v2
- **THEN** the answers are 428, 409 and 204

#### Scenario: no module, no route
- **GIVEN** a schema that does not import `rp_prefixes`
- **WHEN** a reader lists the tenant's prefix declarations
- **THEN** the answer is 404 and the OpenAPI document has no prefix operation
