## MODIFIED Requirements

### Requirement: Adapters are tested against real containers

The toolkit SHALL ship container fixtures (Fuseki, GraphDB, Garage, Zitadel) in
`rdf_persistence.testkit`, behind the extra `rdf-persistence[testkit]`, and run each adapter's
integration tests against them; the integration tests on the shared store fixture SHALL run on
Fuseki and on GraphDB, and one end-to-end test that serves the toy library over the API SHALL run
on both.

#### Scenario: the end-to-end proof
- **WHEN** the end-to-end suite runs
- **THEN** a librarian creates, reads, replaces and deletes a book over the API, a reader is
  refused the write, and an outsider gets 404

#### Scenario: the GraphDB container answers
- **WHEN** a test asks for the `graphdb` fixture
- **THEN** a GraphDB container is started on a free local port, and an authenticated request to
  list its repositories succeeds while an anonymous one is refused
