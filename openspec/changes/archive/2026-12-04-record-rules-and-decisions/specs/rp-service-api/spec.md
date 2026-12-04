## ADDED Requirements

### Requirement: A caller lists the tenants it may read

The tenant listing route SHALL answer one page, ordered by tenant IRI, of the tenants the caller
may `read` under the access rules, with `total` counting every tenant the caller may read, taken
before the page is cut. A tenant the caller may not read, or a tenant being deleted, SHALL NOT
appear and SHALL NOT be counted. The route SHALL take only `limit` and `offset`: a filter, a sort
key or a `limit` or `offset` out of range SHALL be refused with a 400 `bad-query` problem.

#### Scenario: a page of the tenants, by IRI
- **GIVEN** three tenants the caller may read
- **WHEN** it lists them with `limit` 2 and `offset` 1
- **THEN** the page holds the second and third tenants by IRI, and `total` is 3

#### Scenario: an outsider sees nothing
- **GIVEN** a tenant in which the caller holds no grant, and no global role
- **WHEN** it lists the tenants
- **THEN** the page is empty and `total` is 0

#### Scenario: a global role sees every tenant
- **GIVEN** a tenant and a caller with a global role that permits `read`
- **WHEN** it lists the tenants
- **THEN** the tenant is listed

#### Scenario: a tenant being deleted is not listed
- **GIVEN** a tenant whose deletion has started
- **WHEN** its librarian lists the tenants
- **THEN** that tenant is not listed and not counted

#### Scenario: a filter or a sort is refused
- **WHEN** a caller lists the tenants with `sort=label`, `label=Ghent` or `label~=x`
- **THEN** the answer is a 400 `bad-query` problem

### Requirement: The JSON-LD context link is built from the service's base

The context URL that the `Link` header (`rel="http://www.w3.org/ns/json-ld#context"`) of a JSON
answer names SHALL be the service's configured base (`base` of its settings), then the mount path
when the service is mounted, then the context file's name. It SHALL NOT follow the request's
`Host` header.

#### Scenario: the link is the base and the context file
- **WHEN** a caller reads an aggregate as plain JSON
- **THEN** the `Link` header names `<base>context.jsonld`

#### Scenario: a mounted service
- **GIVEN** a service mounted at `/v1`
- **WHEN** a caller reads an aggregate it made there
- **THEN** the `Link` header names `<base>v1/context.jsonld`, and that URL serves the context

#### Scenario: a forged Host header
- **WHEN** a caller lists a tenant's aggregates with `Host: evil.example`
- **THEN** the `Link` header does not name `evil.example`
