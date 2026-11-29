## ADDED Requirements

### Requirement: A value maps to and from a graph

The `Mapper` SHALL write an object of a class with no identifier slot (a value) to a graph through
`value_to_graph(obj, root=None)`, rooted at a blank node or at the IRI the caller names, and SHALL
read it back through `value_from_graph(cls, graph, root=None)`. A slot that is owned, or whose
range class has no identifier slot, SHALL be written as a nested node and read back as an object;
an enum value SHALL be written as its meaning IRI when it has one; any other slot SHALL be written
as the aggregate path writes it. With no root named, the reader SHALL take the one node of the
graph typed with the class's IRI that no triple refers to, and SHALL refuse a graph holding none or
several. An absent multivalued slot SHALL be read as an empty list. A list SHALL NOT keep its
order: the reader SHALL return the same order on every read of the same triples. Both calls SHALL
refuse a class with an identifier slot and a class outside the mapper's schema. A value written so
and loaded as a graph of an aggregate SHALL read back, through the session's `loaded_graph`, as an
object equal to the one written.

#### Scenario: a value round-trips through a blank root
- **GIVEN** a loan check with the status `overdue` and the findings `a` and `b`
- **WHEN** it is written with no root named and read back with no root named
- **THEN** the graph holds one loan check, at a blank node, and the object read equals the check

#### Scenario: a value at a named root
- **GIVEN** a loan check written at the IRI `https://example.org/checks/1`
- **WHEN** it is read back naming that IRI
- **THEN** the object read equals the check

#### Scenario: an empty list comes back empty
- **GIVEN** a loan check with no findings, given as an empty list
- **WHEN** it is written and read back
- **THEN** its findings are an empty list

#### Scenario: a list comes back in one order
- **GIVEN** a loan check with the findings `b` and `a`
- **WHEN** it is written and read back twice
- **THEN** both reads hold the findings `a` and `b`, in that order

#### Scenario: the root is ambiguous
- **GIVEN** a graph holding two loan checks
- **WHEN** a loan check is read from it with no root named
- **THEN** the read is refused and says to name a root

#### Scenario: a class with an identifier
- **WHEN** a book is written or read as a value
- **THEN** the call is refused, naming the aggregate call to use

#### Scenario: what LinkML's dumper writes is read
- **GIVEN** a loan check written to a graph by LinkML's `RDFLibDumper`
- **WHEN** it is read back with no root named
- **THEN** the object read equals the check

#### Scenario: a value in a loaded graph
- **GIVEN** a loan check written to a graph, loaded for a book and committed with it
- **WHEN** a new session reads that loaded graph and the check is read from it
- **THEN** the object read equals the check
