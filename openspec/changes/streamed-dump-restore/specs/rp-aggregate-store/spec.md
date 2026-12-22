## MODIFIED Requirements

### Requirement: A store exports and imports a whole database as N-Quads

The `Store` port SHALL export every named graph of a database as a stream of N-Quads chunks from
one request, and SHALL import a stream of N-Quads chunks into an existing database in one request,
adding the quads to their named graphs; a chunk may end anywhere, and a blank-node label names one
node across the whole stream. Both SHALL raise `DatabaseGone` for a database that does not exist.
The store conformance suite SHALL prove both on every adapter and on the fake.

#### Scenario: a round trip between two databases
- **GIVEN** a database with triples in two named graphs, one object a literal with a language tag and one a typed literal
- **WHEN** it is exported and the N-Quads are imported into an empty database
- **THEN** both graphs in the second database hold exactly the same triples

#### Scenario: a database that does not exist
- **WHEN** a dropped database is exported
- **THEN** the store raises `DatabaseGone`

#### Scenario: a blank node split across chunks
- **GIVEN** N-Quads with two triples on one blank node, cut into chunks inside a line
- **WHEN** they are imported into an empty database
- **THEN** the database holds one blank node with both triples
