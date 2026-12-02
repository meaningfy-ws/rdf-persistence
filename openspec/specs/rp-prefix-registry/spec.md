# rp-prefix-registry Specification

## Purpose
A tenant's prefix declarations: each binds a prefix to a namespace IRI, stored as a toolkit-written
aggregate of the tenant's database when the schema imports `rp_prefixes`; the rules of form and the
one-prefix-per-tenant key, who may read and write them, the mapping a service or a job reads, and the
testkit helper that sets them. The toolkit never expands or compacts a name with them. Created by
`tenant-prefix-registry` (archived 2026-12-02); its routes are in `rp-service-api`.

## Requirements

### Requirement: A tenant holds prefix declarations

A schema that imports the toolkit module `rp_prefixes` SHALL let each tenant hold prefix
declarations, each a prefix and a namespace IRI, stored as an aggregate of the tenant's database that
only the toolkit writes, its IRI minted by the tenant's IRI policy under the path `rp-prefixes`. A
declaration of one tenant SHALL never be read in another. Several prefixes MAY share one namespace;
each SHALL be kept as its own declaration.

#### Scenario: a declaration stays in its tenant
- **GIVEN** a tenant t1 that declares `epo` for `http://data.europa.eu/a4g/ontology#`, and a tenant t2 that declares nothing
- **WHEN** a reader of each tenant reads its prefix mapping
- **THEN** t1's mapping holds `epo` and t2's mapping is empty

#### Scenario: aliases are both kept
- **GIVEN** a tenant that declares `cv` and `cpov`, both for `http://data.europa.eu/m8g/`
- **WHEN** a reader reads the tenant's declarations
- **THEN** both are listed, each with its own id and version

### Requirement: A declaration is checked on write

A write of a declaration SHALL be refused, naming the field, when the prefix is not a non-empty
Turtle `PN_PREFIX` within the Basic Multilingual Plane, when the namespace is not an absolute IRI
ending in `#` or `/`, or when another declaration of the tenant holds the same prefix. Prefixes SHALL
be compared as sent, case included. The prefix check SHALL hold when two writes of one prefix run at
once: one SHALL be stored and the other refused.

#### Scenario: a prefix of the wrong form
- **GIVEN** a member allowed to modify the tenant
- **WHEN** the member declares the prefix `a.` for `http://example.org/`
- **THEN** the write is refused naming the field `prefix_name`, and nothing is stored

#### Scenario: a namespace without its separator
- **GIVEN** a member allowed to modify the tenant
- **WHEN** the member declares `ex` for `http://example.org/a`
- **THEN** the write is refused naming the field `namespace_iri`

#### Scenario: a prefix the tenant already holds
- **GIVEN** a tenant that declares `epo`
- **WHEN** a member declares `epo` again, or renames another declaration to `epo`
- **THEN** the write is refused as taken, naming the field `prefix_name`

### Requirement: Readers read the declarations and modifiers write them

Reading a tenant's declarations SHALL need `read` on the tenant; creating, replacing and deleting one
SHALL need `modify` on the tenant. No consumer rule SHALL be needed, and no grant on one declaration
SHALL be consulted.

#### Scenario: a reader without modify
- **GIVEN** a principal holding only `read` on the tenant
- **WHEN** it lists the declarations, then declares a prefix
- **THEN** the list is answered and the declaration is refused as forbidden

### Requirement: A collaboration reads the tenant's prefix mapping

A collaboration SHALL offer `prefixes`, whose `mapping()` answers the tenant's declarations as prefix
to namespace in one call, whose `entries()` answers each with its id and version sorted by prefix,
and whose `declare`, `replace` and `remove` write as the routes do, each checking the caller's
permission on the tenant. It SHALL answer the same for a collaboration opened for a principal by
trusted code without a token. Without the module imported, `prefixes` SHALL raise an error naming
the module.

#### Scenario: a job reads the mapping
- **GIVEN** a tenant that declares `epo`, and a member of it
- **WHEN** trusted code opens a collaboration for that member without a token and reads the mapping
- **THEN** it gets `epo` with its namespace

#### Scenario: the module is not imported
- **GIVEN** a schema that does not import `rp_prefixes`
- **WHEN** a service reads `prefixes` on a collaboration
- **THEN** an error names the module `rdf_persistence/model/rp_prefixes`

### Requirement: Tests set a tenant's prefixes without a store

The testkit SHALL offer `declare_prefixes`, which stores a mapping of prefixes on any session, the
in-memory one included, through the same checks as the service.

#### Scenario: prefixes set on the in-memory store
- **GIVEN** a session on the in-memory store
- **WHEN** a test declares `epo` and `dct` with `declare_prefixes`
- **THEN** the collaboration's mapping on that tenant holds both
