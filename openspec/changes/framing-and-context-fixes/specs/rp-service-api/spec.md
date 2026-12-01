## ADDED Requirements

### Requirement: Concurrent requests never fail on the JSON-LD processor

The service SHALL call its JSON-LD processor (pyld) through one module of the library, which SHALL
run one processor call at a time in the process, so that requests served at the same time never
share the processor's caches while one of them updates them. This SHALL hold for every JSON and
JSON-LD representation, every JSON-LD request body, every JSON-LD file loaded into a graph, and
the expansion of listing filter values. No other module of the library SHALL import the
processor; the import contract `pyld-only-through-the-jsonld-module` SHALL enforce it.

#### Scenario: parallel pages of a listing all answer
- **GIVEN** a tenant holding 40 books, and a processor whose caches keep two entries
- **WHEN** a reader asks for 8 pages of 5 books at once, as plain JSON or as JSON-LD
- **THEN** every page answers 200, and the 8 pages together hold the 40 books once each

#### Scenario: parallel reads of one book all answer
- **GIVEN** the same tenant and processor
- **WHEN** a reader reads one book 16 times at once as JSON-LD
- **THEN** every read answers 200 with the same book

#### Scenario: parallel JSON-LD writes all succeed
- **GIVEN** the same tenant and processor
- **WHEN** a writer creates 8 books at once, each body written as JSON-LD
- **THEN** every create answers 201 and the tenant holds 48 books

#### Scenario: a module that imports the processor itself
- **GIVEN** a module of the library other than the JSON-LD module that imports pyld
- **WHEN** the architecture check runs
- **THEN** it fails naming the contract `pyld-only-through-the-jsonld-module`
