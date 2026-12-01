## ADDED Requirements

### Requirement: An aggregate's slots map to and from its graph

The `Mapper` SHALL write an aggregate to its graph (`to_graph`) and read it back (`from_graph`)
slot by slot: a string slot SHALL be written as a plain literal and read back as its text, a date
slot as an `xsd:date` literal read back as a date, an integer or a boolean slot read back as a
Python `int` or `bool`, an enum slot read back as the value written, and a slot that refers to
another aggregate SHALL be read back as the IRI it holds, unchanged. A multivalued slot of literal
or IRI values SHALL NOT keep the order its values were written or added in: the reader SHALL
return them in the code-point order of their text, then of their language tag, so the same triples
read in the same order on every read. This requirement does not state the order of nested values. A graph holds a statement once, so equal values of a multivalued slot SHALL come back
as one value.

#### Scenario: each slot kind round-trips
- **GIVEN** a book with the ISBN `978-0`, published on 1965-08-01, of the genre fiction, with
  chapters numbered 1 and 2, and a shelf that nests
- **WHEN** each is written to a graph and read back
- **THEN** the ISBN is the text `978-0`, the date is 1965-08-01, the genre is the fiction value,
  the chapter numbers are the integers 1 and 2 and the shelf's `nests` is `True`
- **AND** the graph holds the ISBN as a plain literal and the date as an `xsd:date` literal

#### Scenario: a reference comes back as the IRI it holds
- **GIVEN** a book that references a shelf and a prequel, and a scan that references a book
- **WHEN** each is written and read back
- **THEN** each reference is the IRI it held

#### Scenario: a list comes back in one order
- **GIVEN** two graphs of one book, each holding the titles `"Dune"@en` and `"Dune"@fr`, added in
  opposite orders
- **WHEN** the book is read from each graph
- **THEN** both reads hold the `en` title first, then the `fr` title

#### Scenario: equal values of a list come back as one
- **GIVEN** a book whose authors are given as `Ann` and `Ann`
- **WHEN** it is written and read back
- **THEN** its authors are `Ann`, once
