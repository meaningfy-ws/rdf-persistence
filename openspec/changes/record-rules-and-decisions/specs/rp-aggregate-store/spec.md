## MODIFIED Requirements

### Requirement: One named graph per aggregate, at a derived IRI

The session SHALL store each aggregate (its root and owned parts) in one named graph whose IRI is
`graph_iri(root)`, derived from the root's IRI by one function, and SHALL never use the root's IRI
as a graph name. A tenant's root object SHALL live in the tenant's designated `meta` graph; the
session SHALL treat an IRI as its tenant root when its text equals the tenant IRI, whether either
is given as a string or as an rdflib `URIRef`.

#### Scenario: graph name
- **WHEN** a book with IRI `<b>` is committed
- **THEN** its triples are in the graph `graph_iri(<b>)` and no graph is named `<b>`

#### Scenario: URIRef tenant, string IRI
- **GIVEN** a session opened with the tenant IRI as a `URIRef`
- **WHEN** the tenant root is written and read with the IRI as a `str`
- **THEN** it is stored in the tenant's `meta` graph and the registry holds no `Aggregate` entry
  for it (and the same with the types swapped)

## REMOVED Requirements

### Requirement: The tenant root is recognised whatever the IRI's type

**Reason**: a detail of where the tenant root is stored, not a behaviour of its own
(record-rules-and-decisions DEC-12, F-P3-008).
**Migration**: its rule and its scenario "URIRef tenant, string IRI" move, unchanged, into
"One named graph per aggregate, at a derived IRI"; the scenario-map rows that name the old
requirement are re-keyed to it.
