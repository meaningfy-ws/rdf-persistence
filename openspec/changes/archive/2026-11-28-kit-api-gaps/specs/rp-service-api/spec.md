## ADDED Requirements

### Requirement: A consumer authorises a further aggregate by IRI

`kit.authorise(checked, iri, action)` SHALL answer an `Authorised` for the same principal, global
roles and tenant access as `checked`, whose `checked_target` is `iri`, when the access `checked`
holds lets the caller take `action` on `iri`. It SHALL refuse as `require_aggregate` does, with no
route path or aggregate id: `NotFound` when `iri` is not the tenant or one of its aggregates, or the
caller can see nothing of it; `Forbidden` when a Prohibition forbids `action` or the caller may see
but not take it. It SHALL read no store: the access is the one `checked` holds. It SHALL raise
`ValueError` for an `Authorised` that `require_application` answered.

#### Scenario: authorise a member of a batch
- **GIVEN** an `Authorised` for a member on a batch aggregate of tenant T, and the IRI of another aggregate of T the member may read
- **WHEN** the consumer authorises READ on that IRI
- **THEN** it gets an `Authorised` whose `checked_target` is that IRI and whose principal is the member

#### Scenario: a prohibited member is refused
- **GIVEN** an `Authorised` for a member on tenant T, and an aggregate of T on which a Prohibition forbids the member READ
- **WHEN** the consumer authorises READ on that aggregate's IRI
- **THEN** it raises `Forbidden`

#### Scenario: an aggregate of another tenant
- **GIVEN** an `Authorised` for a member on tenant T
- **WHEN** the consumer authorises READ on an aggregate IRI of tenant U
- **THEN** it raises `NotFound`

#### Scenario: an application authorisation
- **GIVEN** an `Authorised` answered by `require_application`
- **WHEN** the consumer authorises any action on any IRI with it
- **THEN** it raises `ValueError` naming `require_application`
