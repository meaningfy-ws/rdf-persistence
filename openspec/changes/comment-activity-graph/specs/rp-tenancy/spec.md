## ADDED Requirements

### Requirement: A tenant's dump, restore and move carry its comment activity graph

A tenant's dump SHALL hold its comment activity graph (`rp-messages`). A restore SHALL accept, as a
comment activity graph, only the one derived from the restored tenant's provenance graph
(`rp-iri-policy`), and SHALL refuse another with `InvalidBody`, naming it and creating nothing. A
tenant move SHALL rewrite the graph's IRI and the tenant's IRIs in it to the new tenant id. A
restore SHALL drop the relay marks of both graphs.

#### Scenario: a dump and a restore
- **GIVEN** a library tenant with a book and comment activities on the book
- **WHEN** it is dumped and the dump is restored
- **THEN** the new tenant's comment activity graph holds the same records under the new tenant id,
  with no relay mark

#### Scenario: a comment activity graph of another tenant
- **GIVEN** a dump that holds a comment activity graph derived from another tenant's provenance graph
- **WHEN** it is restored
- **THEN** it is refused with `InvalidBody` naming the graph, and nothing is created

#### Scenario: the suffix under another graph
- **GIVEN** a dump that holds a graph whose IRI is the registry graph's IRI followed by `/comments`
- **WHEN** it is restored
- **THEN** it is refused with `InvalidBody` naming the graph, and nothing is created

#### Scenario: a tenant is deleted
- **GIVEN** a tenant with comment activities
- **WHEN** the tenant is deleted
- **THEN** its comment activity graph is removed with its database

#### Scenario: a tenant move
- **GIVEN** a tenant with comment activities
- **WHEN** the tenant is moved to a new tenant id
- **THEN** the comment activity graph and the IRIs in it carry the new tenant id
