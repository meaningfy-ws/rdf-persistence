## ADDED Requirements

### Requirement: A value maps to and from a graph

The `Mapper` SHALL write an object of a class with no identifier slot (a value) to a graph through
`value_to_graph(obj, root)`, rooted at the IRI `root` the caller names, and SHALL read it back
through `value_from_graph(cls, graph, root)` from that IRI. The root SHALL be required and SHALL be
an IRI: a blank node or no root SHALL be refused, and the reader SHALL NOT search the graph for a
root. A slot that is owned, or whose range class has no identifier slot, SHALL be written as a
nested node and read back as an object; an enum value SHALL be written as its meaning IRI when it
has one; any other slot SHALL be written as the aggregate path writes it. An absent multivalued
slot SHALL be read as an empty list. A list SHALL NOT keep its order: the reader SHALL return the
same order on every read of the same triples. Both calls SHALL refuse a class with an identifier
slot and a class outside the mapper's schema. `value_to_graph` SHALL be the only supported producer
of a graph `value_from_graph` reads. A value written so and loaded as a graph of an aggregate SHALL
read back, through the session's `loaded_graph`, as an object equal to the one written.

#### Scenario: a value round-trips at its named root
- **GIVEN** a loan check with the status `overdue` and the findings `a` and `b`
- **WHEN** it is written at the IRI `https://example.org/checks/1` and read back from that IRI
- **THEN** the object read equals the check

#### Scenario: two values in one graph
- **GIVEN** one graph holding two loan checks, each written at its own IRI
- **WHEN** each is read back from its IRI
- **THEN** each object read equals the check written at that IRI

#### Scenario: an empty list comes back empty
- **GIVEN** a loan check with no findings, given as an empty list
- **WHEN** it is written and read back
- **THEN** its findings are an empty list

#### Scenario: a list comes back in one order
- **GIVEN** a loan check with the findings `b` and `a`
- **WHEN** it is written and read back twice
- **THEN** both reads hold the findings `a` and `b`, in that order

#### Scenario: a root that is not an IRI
- **WHEN** a loan check is written or read with a blank node, or no root, as its root
- **THEN** the call is refused, saying the root must be an IRI

#### Scenario: a root the graph does not hold
- **WHEN** a loan check is read from a graph at an IRI the graph says nothing about
- **THEN** the read is refused, naming the IRI

#### Scenario: a class with an identifier
- **WHEN** a book is written or read as a value
- **THEN** the call is refused, naming the aggregate call to use

#### Scenario: a value in a loaded graph
- **GIVEN** a loan check written to a graph at a named IRI, loaded for a book and committed with it
- **WHEN** a new session reads that loaded graph and the check is read from it at that IRI
- **THEN** the object read equals the check
