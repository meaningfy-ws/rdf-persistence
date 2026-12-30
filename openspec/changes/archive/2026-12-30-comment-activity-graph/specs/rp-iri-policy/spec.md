## ADDED Requirements

### Requirement: The comment activity graph is named from the provenance graph

The IRI of a tenant's comment activity graph (`rp-messages`) SHALL be the IRI of the tenant's
provenance graph followed by `/comments`, a fixed suffix with no policy field or setting. Building
`Iris` SHALL refuse with `InvalidIri`, naming the two that meet, a policy under which that IRI
meets another graph of the tenant, the tenant IRI or an IRI the policy mints for the tenant's data.
It SHALL likewise refuse, naming the template, a provenance template ending in `/comments`.

#### Scenario: the default policy
- **GIVEN** settings without `iri_policy`
- **WHEN** the comment activity graph of tenant T is named
- **THEN** its IRI is T followed by `/provenance/comments`, and it is no aggregate, aggregate graph
  or loaded graph of T

#### Scenario: a custom provenance template
- **GIVEN** a policy with its own provenance template
- **WHEN** the comment activity graph of a tenant is named
- **THEN** its IRI is that tenant's provenance graph followed by `/comments`

#### Scenario: a name that meets another graph
- **GIVEN** a meta template `{tenant}/provenance/comments`
- **WHEN** `Iris` is built
- **THEN** it fails with `InvalidIri` naming the meta graph and the comment activity graph, and a
  service with that policy refuses to start

#### Scenario: a provenance template ending in the suffix
- **GIVEN** a provenance template `{tenant}/comments`
- **WHEN** the service starts
- **THEN** it refuses to start with `InvalidIri` naming the provenance template

#### Scenario: what the name is checked against
- **GIVEN** a policy under which the comment activity graph's IRI of a tenant equals <other>
- **WHEN** `Iris` is built
- **THEN** it fails with `InvalidIri`

  Examples:
    | other                                                           |
    | the access, meta, registry, provenance or schema-stamps graph   |
    | the tenant IRI                                                  |
    | an aggregate, an aggregate graph or a loaded graph of the tenant |
