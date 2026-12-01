## ADDED Requirements

### Requirement: The metamodel declares the annotation tags the toolkit reads

The metamodel's enum `RpAnnotation` SHALL declare, each with a description, the annotation tags
the library reads from a schema and the tags the UML converter writes into one, `rp_loaded_graph`
among them, so that the generated `RpAnnotation` holds them.

#### Scenario: the loaded-graph tag
- **WHEN** the metamodel's `RpAnnotation` is read
- **THEN** it holds `rp_loaded_graph` with a description, and the generated
  `RpAnnotation.RP_LOADED_GRAPH` is `rp_loaded_graph`

### Requirement: The toolkit's own predicates keep fixed IRIs

The IRIs the toolkit uses that no schema slot declares SHALL each be a fixed IRI in the
metamodel's default namespace, `https://meaningfy.ws/ns/rdf-persistence#`: the relay's marks on an
activity (`pendingSince`, `relayedAt`, `publicationFailed`), which stored activities hold, and the
marker of an absent value in a unique key (`absentKeyValue`), which the key-duplicates report shows.

#### Scenario: a plumbing predicate
- **WHEN** the toolkit's IRI for the relay's pending mark is read
- **THEN** it is `https://meaningfy.ws/ns/rdf-persistence#pendingSince`, in the metamodel's
  default namespace, and likewise `relayedAt`, `publicationFailed` and `absentKeyValue`
