## ADDED Requirements

### Requirement: A slot named by a Python keyword keeps its schema name on the wire

A slot whose name is a Python keyword and that has no alias SHALL generate the field `<name>_` with
`alias="<name>"`. A model SHALL accept the slot by either name, SHALL dump it under the schema name,
and the mapper SHALL write and read it.

#### Scenario: A part's `class` slot is written and read

- **GIVEN** a part with an optional multivalued slot `class`
- **WHEN** the schema is generated
- **THEN** the part's field is `class_` with alias `class`
- **AND** a body that sets `class` validates, and the dump has the key `class`
- **AND** the mapper's graph of the part, read back, gives the same part

### Requirement: A consumer may keep a deliberate prefix binding

A target's `canonical-prefixes-exclude` SHALL name the prefixes whose non-canonical binding the
lint accepts; every other `canonical_prefixes` problem SHALL still fail generation.

#### Scenario: A legacy namespace bound on purpose

- **GIVEN** a schema binding `rml` to `http://semweb.mmlab.be/ns/rml#`
- **WHEN** it is generated without the key
- **THEN** the lint fails with `canonical_prefixes`
- **WHEN** the target sets `canonical-prefixes-exclude = ["rml"]`
- **THEN** the lint passes, unless another prefix is bound non-canonically

### Requirement: A Python package name holds no keyword

A `python_package`, in a UML prefixes file or as a schema annotation, SHALL be refused when a part
is no identifier or is a Python keyword.

#### Scenario: `app.class` is refused

- **GIVEN** `python_package: app.class`
- **WHEN** the UML converter reads the prefixes file, or `rp-generate` reads the schema
- **THEN** each refuses it as no dotted Python name
