## ADDED Requirements

### Requirement: A compact IRI in an IRI slot is expanded on write

When a unit of work whose mapper was given the generated context's expansion commits, each
value of the form `prefix:local` in a slot that holds IRIs and is neither an enum nor an
identifier, on the root and its owned parts, SHALL be expanded to the full IRI the context gives,
before any write guard or validator reads it; a value no declared prefix expands SHALL be kept as
given. The service kit's mapper SHALL be given it. A mapper built without it SHALL keep every value
as given. The string arguments of the toolkit's own verbs SHALL NOT be expanded. Data stored before
SHALL NOT be changed.

#### Scenario: values written through the kit
- **GIVEN** a schema declaring the prefix `ex` for `https://example.org/`
- **WHEN** a book is written through the service kit with the reference value <value>
- **THEN** the stored object is <stored>

  | value | stored |
  |---|---|
  | `ex:b2` | `https://example.org/b2` |
  | `zz:b2` | `zz:b2` |
  | `https://example.org/b3` | `https://example.org/b3` |

#### Scenario: a mapper without the expansion
- **WHEN** a mapper built without the expansion writes `ex:b2`
- **THEN** the stored object is the IRI `ex:b2`, as before
