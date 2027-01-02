# rp-generation Specification

## Purpose
How every model artefact is generated from the LinkML schemas by `rp-generate`: the checks that stop a bad schema, where each artefact goes, reproducible and fresh output, and the separation of technical models from domain models.

## Requirements

### Requirement: Generation fails on missing IRIs, labels or definitions

`rp-generate` SHALL fail, naming each offending element, when an element of the application schema
has no IRI (no declared `default_prefix` and no explicit `class_uri`/`slot_uri`), when a class, slot,
enum or permissible value has no `title` or no `description`, or when a permissible value has no
`meaning`.

#### Scenario: a slot without a description
- **WHEN** the toy schema declares a slot `isbn` without a `description`
- **THEN** `rp-generate` exits with an error naming `isbn`, and no output file changes

### Requirement: Generation fails on boundary violations

`rp-generate` SHALL fail when a class is reachable through a non-owned slot without being an
aggregate root, when a class is owned by nothing, or when a module annotated `module_kind: domain`
imports one annotated `technical` or `access`.

#### Scenario: a domain module imports the access module
- **WHEN** a domain module of the toy schema imports the toy access module
- **THEN** `rp-generate` fails and names both modules

### Requirement: Each artefact goes to its declared place

`rp-generate` SHALL write Python classes, shapes and the JSON-LD context to the backend path,
TypeScript types to the frontend path, one Mermaid class diagram per schema module to the diagrams
path, and one AsciiDoc reference fragment per schema module to the docs path, as declared in the
application's `[tool.rp-generate]` table; command-line flags SHALL override the table. A failed run
SHALL leave every previous output unchanged.

#### Scenario: placement from the table
- **WHEN** the toy application's table declares `typescript = "web/src/domain/generated"`
- **THEN** the TypeScript types are written there and nowhere else

#### Scenario: the reference fragments from the table
- **GIVEN** the toy application's table declares `docs = "domain/generated/docs"`
- **WHEN** the toy is generated
- **THEN** one `<module>.adoc` per module that defines a class or an enum is written there and nowhere else

#### Scenario: the docs flag
- **GIVEN** a project with one `[tool.rp-generate]` entry
- **WHEN** `rp-generate --docs-out reference` runs
- **THEN** the fragments are written to `reference`

### Requirement: Generated output is reproducible

Running `rp-generate` twice on the same schema with the same pinned `linkml` version SHALL produce
byte-identical output.

#### Scenario: regeneration in CI
- **WHEN** CI regenerates the toy library
- **THEN** the result equals the committed output

### Requirement: LinkML is the single source of every model artefact

Every model artefact SHALL be generated from the LinkML schema: domain classes, shapes, the JSON-LD
context and frames, TypeScript types, OpenAPI component schemas, diagrams and reference fragments.
No such artefact SHALL be written or edited by hand. A gap in a stock generator SHALL be closed by
a toolkit extension with its own test, and a rule the schema declares SHALL be enforced by the
generated classes as well as by the shapes.

#### Scenario: a hand-written domain class
- **WHEN** a module of `rdf_persistence.<theme>.domain` outside `generated/` defines a pydantic class
- **THEN** the model guard fails and names the class

#### Scenario: a consumer's class derived from the public base
- **GIVEN** a consumer module with `from rdf_persistence import RpModel` and `class Book(RpModel)` outside `generated/`
- **WHEN** the model guard runs on the consumer
- **THEN** it fails and names `Book`

#### Scenario: classes and shapes agree on a declared rule
- **WHEN** a `Grant` instance has both a role and an action, which `exactly_one_of` forbids
- **THEN** both the generated class and the generated shape refuse it

### Requirement: Stale or edited generated output is detected

`rp-generate --check` SHALL fail, naming the files, when an input of the last generation (the
schema closure, a template or an extension) has changed since, or when a generated file differs
from what was generated. The check SHALL run in `make check-quality`, at the start of every test
session and in CI. Its message SHALL end with a hint naming the command that regenerates: the
`regenerate-command` of each stale `[tool.rp-generate]` entry, or `rp-generate` for an entry that
sets none. `--check` SHALL also fail, naming it, on a file in a generated folder that the generator
did not write (a stray file); the test-session guard SHALL NOT stop on one.

#### Scenario: a schema changed without regenerating
- **WHEN** a slot is added to the toy schema and `rp-generate` is not run
- **THEN** the test session stops before any test runs, naming the schema and the regenerating command

#### Scenario: a generated file edited by hand
- **WHEN** a line of a generated class file is changed by hand
- **THEN** `make check-quality` fails and names that file

#### Scenario: a file added by hand to a generated folder
- **WHEN** a file is added by hand beside the generated layer files
- **THEN** `rp-generate --check` fails and names it, and the test session still starts

#### Scenario: a model change is acknowledged
- **WHEN** a slot is added to the toy schema and the code is regenerated
- **THEN** the model-shape snapshot test fails until `make refresh-snapshot` is run

#### Scenario: an application that sets no command
- **GIVEN** a `[tool.rp-generate]` entry without `regenerate-command`
- **WHEN** its generated code is stale and the check runs through the CLI or the pytest plugin
- **THEN** the hint reads "run `rp-generate` to regenerate, then commit the result"

#### Scenario: an application that names its own command
- **GIVEN** a `[tool.rp-generate]` entry with `regenerate-command = "make generate-models"`
- **WHEN** its generated code is stale and the check runs through the CLI or the pytest plugin
- **THEN** the hint reads "run `make generate-models` to regenerate, then commit the result"

#### Scenario: a configuration error
- **GIVEN** a `[tool.rp-generate]` entry with an unknown key
- **WHEN** the pytest plugin runs
- **THEN** the session stops naming the key, and no regenerating command is suggested

### Requirement: A technical module may hold shapes that are never stored

The ownership rule SHALL NOT apply to classes of a module annotated `module_kind: technical`; they
SHALL be generated in Python and TypeScript. A class of a domain or access module that is neither a
root nor owned SHALL still be refused, except a class that descends from `Activity`, which is a
command or a record of the provenance graph and SHALL be exempt.

#### Scenario: an API shape in a technical module
- **GIVEN** a technical module with a class that is neither a root nor owned
- **WHEN** `rp-generate` runs
- **THEN** it succeeds and generates the class in Python and TypeScript

#### Scenario: the same class in a domain module
- **GIVEN** a domain module with a class that is neither a root nor owned
- **WHEN** `rp-generate` runs
- **THEN** it fails with an ownership problem naming the class

#### Scenario: a command in a domain module
- **GIVEN** a domain module with `ShelveBooks`, a class that descends from `Activity` and is neither a root nor owned
- **WHEN** `rp-generate` runs
- **THEN** it succeeds and reports no ownership problem for `ShelveBooks`

### Requirement: TypeScript targets get the service's types

When a target sets `typescript`, `rp-generate` SHALL also write the classes of the schemas the HTTP
API serves, among them the service's wire types, which are in
`rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`, as one module `rp_service.ts`,
exported from `index.ts`; in a project with several TypeScript targets, only the owner of the
toolkit's TypeScript writes it, and the others import its types from the owner's folder. For such a
target, the module name `rp_service`, the names of the served schemas' modules and the names of
their classes and enums SHALL be reserved, and every served schema SHALL be an input of the
target's manifest. A technical class that is not served SHALL add nothing to `rp_service.ts`.

#### Scenario: a consumer with a web app
- **GIVEN** a consumer with `typescript` set in `[tool.rp-generate]`
- **WHEN** `rp-generate` runs
- **THEN** its TypeScript folder holds `AccountSummary`, `TenantSummary`, `Page`, `Problem` and
  `GrantSet`, all in `rp_service.ts`, and `tsc --strict` accepts them

#### Scenario: a consumer class named like a service type
- **GIVEN** a consumer with `typescript` set and a class named `Page`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a problem naming `Page` as reserved by `rp_service.ts`

#### Scenario: the service schema changes
- **GIVEN** a consumer with `typescript` set and a fresh manifest
- **WHEN** the toolkit's `rp_api_entrypoints.yaml` or another served schema changes
- **THEN** the freshness check reports that schema as a stale input

### Requirement: The freshness check runs once per parallel session

Under `pytest-xdist`, the freshness plugin SHALL check the generated code once, in the controller,
before any worker starts, and SHALL NOT check again in the workers. A stale tree SHALL stop the
session once, with one message.

#### Scenario: a fresh tree on several workers
- **GIVEN** fresh generated code
- **WHEN** pytest runs with `-n 2`
- **THEN** the check runs in the controller only

#### Scenario: a stale tree on several workers
- **GIVEN** a stale generated target
- **WHEN** pytest runs with `-n 2`
- **THEN** the session stops before any test runs, with one message naming the target and the
  regenerating command

### Requirement: The REFERENCE problem names its fixes

The problem `rp-generate` reports SHALL, when a non-owned slot ranges over a class that is
neither an aggregate root nor a reference class, name the slot, its class and its range, and SHALL
name two fixes: annotating the slot `owned: true`, or making the range an aggregate root or pointing the slot at a root, `Principal` or `Activity`.

#### Scenario: a nested response class without owned
- **GIVEN** a technical module with class `Terms` whose slot `items` ranges over `Term`, not owned
- **WHEN** `rp-generate` runs
- **THEN** it fails with a REFERENCE problem whose text contains `owned: true` and names `Term`

#### Scenario: with owned
- **GIVEN** the same module with `annotations: {owned: true}` on `items`
- **WHEN** `rp-generate` runs
- **THEN** it reports no REFERENCE problem

### Requirement: A unique key across aggregates is declared with its scope

A `unique_keys` entry annotated `rp_unique_scope` SHALL be a key across aggregates; any other
`unique_keys` entry SHALL keep its in-aggregate meaning and its generated validators and shapes.
`rp-generate` SHALL fail, naming the class and the key, when a scoped key: has a scope other than
`tenant`; is declared on a class that is neither a tenant-database aggregate root nor an ancestor
of one; names a slot that is not a slot of every such root, or is multivalued, an identifier,
bookkeeping, or holds an owned part; or sets `consider_nulls_inequal: false` with a scope other
than `tenant`, the problem then naming `rp_unique_scope: tenant`. A scoped key with
`rp_unique_scope: tenant` and `consider_nulls_inequal: false` SHALL be accepted. It SHALL also fail
when a `unique_keys` entry on a tenant-database aggregate root has no `rp_unique_scope`. No
validator or shape SHALL be generated for a scoped key.

#### Scenario: a key on an owned part's slot
- **WHEN** the toy schema declares on `Book` a key `isbn_key` with `rp_unique_scope: tenant` over
  the slot `chapters`
- **THEN** `rp-generate` exits with an error naming `Book`, `isbn_key` and `chapters`, and no
  output file changes

#### Scenario: a key slot that is not a slot of the root
- **WHEN** the toy schema declares on `Book` a scoped key over a slot `binding` that `Book` lacks
- **THEN** `rp-generate` exits with an error naming `Book` and `binding`

#### Scenario: a root key without a scope
- **WHEN** the toy schema declares on `Book` a `unique_keys` entry without `rp_unique_scope`
- **THEN** `rp-generate` exits with an error naming `Book` and the key

#### Scenario: absent values counted at tenant scope
- **GIVEN** a scoped key with `rp_unique_scope: tenant` and `consider_nulls_inequal: false`
- **WHEN** `rp-generate` runs
- **THEN** it reports no problem for that key

#### Scenario: an unsupported scope
- **GIVEN** the option on a key whose scope is not `tenant`
- **WHEN** `rp-generate` runs
- **THEN** the hard check refuses it, naming the supported scope

#### Scenario: in-aggregate keys are unchanged
- **WHEN** the toolkit's own schemas are generated after this change
- **THEN** the validator and the shape of `Grant`'s key are as before

### Requirement: A stored class does not point at a consumer activity

A slot of a stored class SHALL NOT range over a consumer activity class that is not an aggregate
root; `rp-generate` SHALL refuse it with an `activity_direction` problem naming the class and the
slot. A slot MAY range over a toolkit activity class such as `Activity` or `Transition`, and an
activity class MAY point at stored classes.

#### Scenario: a book that points at a command
- **GIVEN** `Book`, a stored class, with a slot whose range is `ShelveBooks`
- **WHEN** `rp-generate` runs
- **THEN** it fails with an `activity_direction` problem naming `Book` and the slot

#### Scenario: a command that points at a book
- **GIVEN** `ShelveBooks` with the slot `used_resource` over `Book`
- **WHEN** `rp-generate` runs
- **THEN** it succeeds and reports no `activity_direction` problem

### Requirement: A consumer does not redefine what the toolkit fills

A consumer class SHALL NOT redefine a toolkit-filled slot by `slot_usage`, `ifabsent` or an
attribute, SHALL NOT declare a slot whose expanded `slot_uri` is that of a toolkit-filled slot, and
SHALL NOT make a slot annotated `payload` required; `rp-generate` SHALL refuse each with a
`toolkit_filled` problem naming the class.

#### Scenario: a command that sets the start time
- **GIVEN** `ShelveBooks` with a `slot_usage` on `started_at_time`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a `toolkit_filled` problem naming `ShelveBooks`

#### Scenario: a slot that aliases a toolkit-filled slot
- **GIVEN** `ShelveBooks` with a slot of its own whose `slot_uri` is that of `to_state`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a `toolkit_filled` problem naming `ShelveBooks`

#### Scenario: a required payload slot
- **GIVEN** `ShelveBooks` with a `payload` slot that is required
- **WHEN** `rp-generate` runs
- **THEN** it fails with a `toolkit_filled` problem naming `ShelveBooks`

#### Scenario: the toy as it is
- **GIVEN** `ShelveBooks` with `used_resource` and its own `shelf_note`, and `Book`
- **WHEN** `rp-generate` runs
- **THEN** it succeeds and reports no `toolkit_filled` problem

### Requirement: Technical models are generated apart from domain models

Each technical schema of the toolkit SHALL live under `rdf_persistence/model/technical/<theme>/`
as `rp_<theme>_<layer>.yaml` (settings, wire records, template variables, request and response
bodies), or as `rp_<theme>_<group>.yaml` for a group generated into a sub-package of its own
(`settings`, `templates`, `rows`, `callers`), or under `rdf_persistence/model/technical/testkit/`
for the testkit records, annotated `module_kind: technical`, and SHALL be generated into the
`generated/` package of the highest layer that every user of its classes may import, in the
lowest theme that uses them (`<theme>/<layer>/generated/`, `<layer>` being `services`, `adapters`
or `entrypoints`, and `adapters` when an adapter and a service or an entrypoint use them; a group
into `<theme>/<layer>/generated/<group>/`; a testkit record into `testkit`),
apart from the domain models, which SHALL sit only in a `<theme>/domain/generated/` package. No
module of a domain layer, generated or hand-written, SHALL import a technical model; a technical
model MAY import a domain model. The domain schemas SHALL stay at their paths.

#### Scenario: a domain model imports a technical one
- **GIVEN** a copy of the toolkit where a generated domain module imports a technical model
- **WHEN** `make check-architecture` runs
- **THEN** it fails and names both modules

#### Scenario: a hand-written domain module imports a technical one
- **GIVEN** a copy of the toolkit where the IRI layout module of the `iris` theme's domain layer imports the service settings
- **WHEN** `make check-architecture` runs
- **THEN** it fails and names both modules

#### Scenario: the schemas a consumer imports
- **WHEN** a consumer schema imports `rdf_persistence/model/rp_core`
- **THEN** it resolves as before
- **AND** a consumer schema that imports a technical module by its path under `model/` (`rdf_persistence/model/technical/<theme>/<module>`) resolves too
- **AND** a path under `rdf_persistence/model/migrations/` does not resolve: that folder holds migrations, not schemas

#### Scenario: a setting used by an adapter and by the service kit
- **GIVEN** the HTTP settings, read by the HTTP adapter base and composed into the toolkit settings the kit takes
- **WHEN** the toolkit is generated
- **THEN** their class is in `rdf_persistence.core.adapters.generated`, and an entrypoint imports from an adapters package only its generated technical models and the telemetry module

#### Scenario: a wire record
- **GIVEN** the record of an identity provider's answer, used only by the identity adapter
- **WHEN** the toolkit is generated
- **THEN** its class is in `rdf_persistence.access.adapters.generated` and in no `domain` package

#### Scenario: a served group used by an adapter
- **GIVEN** the verified caller, returned by the token verifier adapter and read by services and entrypoints
- **WHEN** the toolkit is generated
- **THEN** its class is in `rdf_persistence.access.adapters.generated.callers`, and the served OpenAPI document holds the same component as before

### Requirement: A target's kind is derived from its modules

`rp-generate` SHALL derive a target's kind from the modules it generates (the modules of its import
closure in its root schema's folder): `technical` when every one is annotated
`module_kind: technical`, `domain` when none is; a target whose modules are some technical and some
not SHALL fail, naming the target and its technical modules, separated by `, `. A `[tool.rp-generate]` entry SHALL NOT declare `kind`;
an entry that does SHALL be refused, naming the key. Every target, the toolkit's and a consumer's,
SHALL generate into a package with a `generated` segment, whose segment before `generated` is
`domain` for a domain target, and `services`, `adapters` or `entrypoints` for a technical one; in the
toolkit's own run the segment before that SHALL be a theme of the library (the package is
`rdf_persistence.<theme>.<layer>.generated`). The packages `rdf_persistence.testkit` and
`rdf_persistence_generation`, and those inside them, SHALL be exempt. `rp-generate` SHALL fail,
naming the target, the package and the derived kind, otherwise, and write nothing; when the derived
kind is `domain` and the layer is a technical one, the message SHALL name the `module_kind: technical`
annotation as a fix.

#### Scenario: a domain module in a technical target
- **GIVEN** a target, the toolkit's or a consumer's, whose package ends in `.services.generated` and whose root schema generates a module annotated `module_kind: domain`
- **WHEN** `rp-generate` runs
- **THEN** it fails naming the target, its package and the derived kind `domain`, and no output file changes

#### Scenario: a target without a kind
- **GIVEN** the toy library's table, which declares no `kind` and generates into a `domain` package
- **WHEN** `rp-generate` runs
- **THEN** the kind `domain` is derived from its modules and it writes the same files as before

#### Scenario: a technical target pointed at a domain folder
- **GIVEN** a toolkit target of technical modules with a package ending in `.domain.generated`
- **WHEN** `rp-generate` runs on the toolkit
- **THEN** it fails, naming the target and its package, and writes nothing

#### Scenario: an entry that still declares its kind
- **GIVEN** a consumer entry with `kind = "domain"`
- **WHEN** `rp-generate` runs
- **THEN** it fails naming the unknown key `kind`

#### Scenario: a technical target under no theme
- **GIVEN** a toolkit target of technical modules with `package = "rdf_persistence.services.generated"`
- **WHEN** `rp-generate` runs on the toolkit
- **THEN** it fails naming the target, the package, which has no theme before its layer, and the derived kind `technical`

#### Scenario: a domain target in an adapters folder
- **GIVEN** a toolkit target of domain modules with `package = "rdf_persistence.files.adapters.generated"`
- **WHEN** `rp-generate` runs on the toolkit
- **THEN** it fails naming the target and the package

#### Scenario: a consumer's own layout
- **GIVEN** a consumer target of domain modules with `package = "app.generated"`
- **WHEN** `rp-generate` runs on the consumer
- **THEN** it fails naming the target and the package, which has no layer before `generated`

#### Scenario: a consumer's own themes
- **GIVEN** a consumer target of domain modules with `package = "app.catalogue.domain.generated"`
- **WHEN** `rp-generate` runs on the consumer
- **THEN** no folder problem is reported

#### Scenario: a target of both kinds
- **GIVEN** a target whose root schema generates one module annotated `module_kind: technical` and one not
- **WHEN** `rp-generate` runs
- **THEN** it fails naming the target and the technical module

#### Scenario: a target of both kinds with two technical modules
- **GIVEN** a target whose root schema generates two modules `m1` and `m2` annotated `module_kind: technical` and one not
- **WHEN** `rp-generate` runs
- **THEN** it fails naming the target and `m1, m2`

#### Scenario: a package with no layer at all
- **GIVEN** a consumer target with `package = "generated"`
- **WHEN** `rp-generate` runs on the consumer
- **THEN** it fails naming the target and the package, which has no layer before `generated`

#### Scenario: a consumer's settings without the annotation
- **GIVEN** a consumer target of settings modules not annotated `module_kind: technical`, with `package = "app.services.generated"`
- **WHEN** `rp-generate` runs on the consumer
- **THEN** it fails with the derived kind `domain`, and the message names the `module_kind: technical` annotation

### Requirement: A generated field can hold a toolkit type

The generator SHALL generate a LinkML type whose `repr` names a Python class, annotated
`python_import` with that class's module, as a field of that class, with its import. A SPARQL term field
SHALL accept only text that `term()` produced.

#### Scenario: a raw string in a SPARQL term field
- **GIVEN** a generated term model whose fields range over `sparql_term`
- **WHEN** it is built with a plain string
- **THEN** it is refused before any query text is made

### Requirement: A slot can default to an instance of its class

A slot annotated `default_instance: true` SHALL be generated so that, when no value is given, it
holds a new instance of its range class, a distinct instance for each object built. `rp-generate`
SHALL refuse the annotation, naming the slot and writing nothing, when the slot's range is not a
class, when the range class has a required slot without `ifabsent`, when the slot is multivalued,
or when the range class is declared after the class that holds the slot in the same module. A
multivalued slot whose `ifabsent` is `string(a, b, ...)` SHALL default to the list of those
values; any other `ifabsent` on a multivalued slot SHALL be refused, naming the slot.

#### Scenario: a group defaults to its own defaults
- **GIVEN** a class whose slot ranges over a class whose every slot has a default, annotated `default_instance`
- **WHEN** two objects of the class are built with no value for the slot
- **THEN** each holds an instance of the range class with its defaults, and the two instances are distinct

#### Scenario: a slot that cannot default to an instance
- **GIVEN** a slot annotated `default_instance` whose range is a type, or a class with a required slot without a default, or a class declared after its holder, or a multivalued slot
- **WHEN** `rp-generate` runs
- **THEN** it fails naming the slot, and no output file changes

#### Scenario: a list default
- **GIVEN** a multivalued slot whose `ifabsent` is `string(RS256, ES256)`
- **WHEN** an object is built with no value for the slot
- **THEN** the slot holds the list `RS256`, `ES256`, a distinct list for each object

#### Scenario: a list default in another form
- **GIVEN** a multivalued slot whose `ifabsent` is `int(3)`
- **WHEN** `rp-generate` runs
- **THEN** it fails naming the slot

### Requirement: The generator is a sibling package installed with the library

The generator SHALL be the top-level package `rdf_persistence_generation`, shipped in the
`rdf-persistence` distribution beside `rdf_persistence`. The `rp-generate` command, the
`[tool.rp-generate]` table and its keys SHALL stay as they are. LinkML's generators SHALL be
installed only with the `generate` extra; without it, `rp-generate --check` SHALL still compare the
manifests, and `rp-generate` SHALL exit 2 naming the extra.

#### Scenario: generating with the extra
- **GIVEN** `rdf-persistence[generate]` installed and a `[tool.rp-generate]` entry
- **WHEN** `rp-generate` runs
- **THEN** the artefacts are written as before the move, byte for byte

#### Scenario: checking without the extra
- **GIVEN** `rdf-persistence` installed without the `generate` extra
- **WHEN** `rp-generate --check` runs on a fresh tree
- **THEN** it exits 0 after comparing the manifests

#### Scenario: generating without the extra
- **GIVEN** `rdf-persistence` installed without the `generate` extra
- **WHEN** `rp-generate` runs
- **THEN** it exits 2 and names `rdf-persistence[generate]`

### Requirement: The metamodel declares where its generated classes are imported from

Each metamodel module SHALL carry the annotation `python_package`, the package its classes are
generated into, and the root metamodel schema SHALL carry `public_package`, the package a
consumer's generated code imports metamodel classes from. The generator SHALL read both from the
metamodel. On the toolkit's own run, a module without `python_package`, or whose `python_package`
differs from the `python_package` of the root schema of the target that generates it, SHALL fail the
hard check, naming the module, the root and both packages. A module beside the root that names
another package is generated by another target; the toolkit's run checks it against the packages of
the toolkit's targets (a module of another target is imported, not generated again).

#### Scenario: a consumer's generated class
- **GIVEN** a consumer schema that imports `rp_core`
- **WHEN** it is generated
- **THEN** its classes import the metamodel classes from the `public_package`

#### Scenario: a module moved to another package
- **GIVEN** `rp_core.yaml` annotated with another `python_package` and the toolkit entry changed to match
- **WHEN** the toolkit's other targets are generated
- **THEN** they import `rp_core`'s classes from that package

#### Scenario: an annotation that disagrees
- **GIVEN** the `python_package` of a root schema (`rp.yaml`) differs from the `package` of the toolkit entry that generates it
- **WHEN** the toolkit's `rp-generate` runs
- **THEN** it fails naming the root and both packages, and writes nothing

#### Scenario: a module beside the root that names another package
- **GIVEN** a module beside the root of a target, whose `python_package` is the package of another toolkit target
- **WHEN** the toolkit's `rp-generate` runs
- **THEN** the target imports its classes and the check passes; were the package no toolkit target's, it would fail with `<module> names python_package <package>, which no toolkit target generates`

### Requirement: The generator has its own test pyramid

The generator's tests SHALL live in `tests/generator/{unit,feature,integration,e2e}`, apart from
the library's, each tier stamped by its folder. The feature tests SHALL generate the toy library;
the integration tests SHALL check freshly generated shapes with pySHACL, the context and frames
with PyLD, and the TypeScript with `tsc --strict`; the end-to-end test SHALL serve a freshly
generated toy library through the service kit on Fuseki.

#### Scenario: freshly generated code is served
- **GIVEN** the toy library generated into a new package in a temporary folder
- **WHEN** it is served through the service kit on Fuseki
- **THEN** a librarian creates, reads, replaces and deletes a book over the API, a reader is
  refused the write, and an outsider gets 404

#### Scenario: fresh shapes judge the conformance cases
- **GIVEN** the toy library freshly generated
- **WHEN** pySHACL validates each conformance case of the toy's classes against the fresh shapes
- **THEN** every valid case conforms, and every invalid case does not conform and its report names
  the constraint of the case's kind, except a `closed` case, which the reader of the fresh
  documents refuses before the shapes see it

### Requirement: A module of another target is imported, not generated again

When a schema imports a module that declares `python_package`, and that package is not the
`python_package` of the target's root schema, `rp-generate` SHALL import that module's classes from
that package in the generated code, SHALL NOT generate them again, and SHALL record the imported
module's file as an input of the target, whether or not the module sits beside the root schema. In
the toolkit's run, such a module SHALL name the package of one of the toolkit's targets, or the hard
check SHALL fail with `PYTHON_PACKAGE_MISMATCH`, `<module> names python_package <package>, which no
toolkit target generates`; and that target SHALL generate the module (the module is among the
modules that target writes Python for, read from its own root schema), or the hard check SHALL fail
with `PYTHON_PACKAGE_MISMATCH`, `<module> names python_package <package>, whose target <root
schema> does not generate it`. A module beside the root schema without
`python_package`, or beside a root that declares none, SHALL be generated into the target; a
consumer's import of the metamodel SHALL still go through the metamodel's public package.

#### Scenario: one theme's technical schema uses another's
- **GIVEN** a target whose schema imports a module declaring `python_package: pkg.access.services.generated`
- **WHEN** `rp-generate` runs
- **THEN** the generated code imports that module's classes from `pkg.access.services.generated` and defines none of them

#### Scenario: a module beside the root of another target
- **GIVEN** the toolkit target rooted at `rdf_persistence/model/rp_tenancy.yaml`, which imports `rp_core.yaml` beside it, declaring `python_package: rdf_persistence.core.domain.generated`
- **WHEN** `rp-generate` runs
- **THEN** its classes import `rp_core`'s from `rdf_persistence.core.domain.generated`, and the target writes no file for `rp_core`

#### Scenario: a package no target generates
- **GIVEN** a toolkit module beside the root whose `python_package` is the package of none of the toolkit's targets
- **WHEN** the toolkit's `rp-generate` runs
- **THEN** the hard check fails with `PYTHON_PACKAGE_MISMATCH`, naming the module and the package: `<module> names python_package <package>, which no toolkit target generates`

#### Scenario: a consumer's module beside its root
- **GIVEN** a consumer schema with no `python_package`, importing a module beside it
- **WHEN** `rp-generate` runs
- **THEN** that module is generated into the consumer's target, as before

#### Scenario: a package whose target does not generate the module
- **GIVEN** the toolkit module `rp_access` beside the root of a target, naming the `python_package` of the toolkit target rooted at `rp_files.yaml`, whose closure does not hold `rp_access`
- **WHEN** the toolkit's `rp-generate` runs
- **THEN** the hard check fails with `PYTHON_PACKAGE_MISMATCH`, naming `rp_access`, that package and the root `rp_files.yaml`, and writes nothing

#### Scenario: a package whose target generates the module
- **GIVEN** a toolkit module beside the root naming the package of a toolkit target whose root schema is that module
- **WHEN** the toolkit's `rp-generate` runs
- **THEN** the hard check reports nothing for that module

### Requirement: Generated consumer code imports the toolkit from its public package

The Python classes `rp-generate` writes for an application SHALL import every toolkit name,
`RpModel` included, from `rdf_persistence` and from no deeper module.

#### Scenario: the toy library
- **WHEN** the toy library is generated
- **THEN** each generated module imports `RpModel` from `rdf_persistence`, and `testkit.assert_public_imports` finds no deep import in it

### Requirement: Each domain module is generated in its theme

Each domain module SHALL be generated into its theme's `domain/generated/` package: `rp_core`,
`rp_annotations` in `core`; `rp_access`, `rp_tenancy` in `access`; `rp_provenance`, `rp_files`,
`rp_discussion`, `rp_workflow`, `rp_prefixes` in the theme of their name; `rp_collections` in
`reference_collections`. The combined shapes, context, frames and migrations lock SHALL be generated
in `core`, and no root module SHALL import every theme.

#### Scenario: the access concepts
- **WHEN** the toolkit is generated
- **THEN** `Grant`, `Policy`, `RoleDefinition` and `TenantAccess` are defined in `rdf_persistence.access.domain.generated`, and no module of `rdf_persistence.core` defines or imports them

#### Scenario: the combined shapes
- **WHEN** the toolkit is generated
- **THEN** `rdf_persistence/core/domain/generated/` holds one `shapes.ttl`, one `context.jsonld` and the frames, built from every domain module, with the same set of frames as before the split, the migrations lock sits beside the metamodel, and the committed files equal a regeneration

#### Scenario: a feature's domain module
- **WHEN** the toolkit is generated
- **THEN** `rdf_persistence.workflow.domain.generated` holds the classes of `rp_workflow`, and
  `rdf_persistence/collaboration/` has no `domain/` folder

### Requirement: LinkML may be generated from a UML class model

The LinkML a project generates from MAY itself be written by `rp-uml2linkml` from an Enterprise
Architect model instead of by hand. `rp-generate` SHALL treat that LinkML as any other schema: the
same checks, the same targets and the same freshness rules, with no step that knows where the
LinkML came from. The UML model is then the source the modellers edit, and the LinkML is
regenerated whole from it.

#### Scenario: a converted schema is generated like a hand-written one
- **GIVEN** a project whose LinkML was written by `rp-uml2linkml`
- **WHEN** `rp-generate` runs
- **THEN** it applies its lint, boundary, hard and rules steps and writes its targets exactly as for
  a hand-written schema

### Requirement: The identifier slot is never a property

The identifier slot of a class (`identifier: true`) SHALL be the node's IRI and never a statement:
no generated shape SHALL hold a property shape for it, and no slot SHALL be resolved from a
predicate to it. A slot of the application on the identifier's `slot_uri` SHALL keep its own range.

#### Scenario: a business identifier on the identifier's property
- **GIVEN** a class with the toolkit's `id` and a slot `identifier` on `dcterms:identifier`, range `string`
- **WHEN** a body gives `identifier` the value `tpl-1`
- **THEN** the shapes accept the literal, and the stored object reads back with its IRI and `tpl-1`

#### Scenario: the node of an identified class
- **WHEN** the shapes are generated
- **THEN** each identified class's shape requires an IRI node and has no property shape that asks `dcterms:identifier` for an IRI

### Requirement: A slot name resolves to the application's slot over an internal toolkit slot

Where a slot of the application has the name of a toolkit slot under another `slot_uri`, and no
toolkit class carries that toolkit slot, every reader of the schema (the runtime, the shapes, the
JSON-LD context, the component schemas) SHALL resolve the name to the application's slot, whatever
the order of the imports. The toolkit's own metamodel SHALL keep its slot.

#### Scenario: a module's own version
- **GIVEN** a module that defines `version` on `dcat:version` and imports the toolkit
- **WHEN** the root imports the module before the toolkit, or after it
- **THEN** the view and the merged schema both resolve `version` to `dcat:version`, and a value given to it is stored and read back

### Requirement: An application slot does not take the name of a carried toolkit slot

`rp-generate` SHALL refuse a slot of the application that takes the name of a toolkit slot that a
toolkit class carries, under another `slot_uri` (rule `toolkit_slot_name`). The problem SHALL name
both slots, their IRIs and the carrying toolkit classes.

#### Scenario: an application slot named graph
- **GIVEN** an application module that defines `graph` on `lib:graph`, while the toolkit's registry entry carries `graph`
- **WHEN** the developer regenerates
- **THEN** generation fails with `[toolkit_slot_name] graph:` naming both definitions

### Requirement: A value module generates never-stored domain values

A module annotated `module_kind: value` SHALL be generated into the domain layer (a package ending
in `domain.generated[.<group>]`). Its classes SHALL be exempt from the ownership, owned-class and
aggregate-root rules, and SHALL NOT be aggregate roots or tenant roots: a value is never stored as
an aggregate, though the mapper MAY write one into a graph, such as a graph loaded for an aggregate
(rp-aggregate-store "A value maps to and from a graph"). A value module SHALL import
only domain, value and toolkit modules. A stored class SHALL NOT hold a class of a value module; it
MAY use an enum of one. A module of another target that imports a value module declaring
`python_package` SHALL import its classes from that package and not generate them again.

#### Scenario: a value module in the domain layer
- **GIVEN** a `module_kind: value` module with an enum and two classes that are neither roots nor owned
- **WHEN** `rp-generate` runs on a target whose package is `library.domain.generated.values`
- **THEN** the boundary and hard checks report no problem and the Python classes are generated

#### Scenario: a technical module reuses the value classes
- **GIVEN** a technical module that imports the value module
- **WHEN** both targets are generated
- **THEN** the technical module's Python imports the value classes from the value package, so both hold the same class

#### Scenario: a value module imports a technical module
- **WHEN** the boundary check runs
- **THEN** it refuses the value module with a `module_kind` problem and a hint to move the class

#### Scenario: a value class declared as a root
- **GIVEN** a value class that mixes in `AggregateRoot`
- **WHEN** the boundary check runs
- **THEN** it refuses the class: a value is never stored

### Requirement: A slot over an abstract aggregate root is a reference

A slot whose range has `AggregateRoot` among its ancestors and is not owned SHALL be generated as a
reference whether its range is abstract or concrete: `str` (or `list[str]`) in Python, `string` in
TypeScript, `sh:nodeKind sh:IRI` in the shapes.

#### Scenario: a loan lends an item
- **GIVEN** an abstract `Item` mixing in `AggregateRoot`, concrete roots below it, and a root `Loan` with `lends: {range: Item, required: true}`
- **WHEN** `rp-generate` runs
- **THEN** `Loan.lends` is `str` in Python and `string` in TypeScript, and an instance naming a book by its IRI validates and round-trips

### Requirement: Modules of one target that import each other generate Python that loads

When modules that one target generates import each other, directly or through others,
`rp-generate` SHALL write Python that imports in any order: every module of the cycle, the root
module and the package import without error, whichever is imported first, and their classes
validate nested data typed by a class of another module of the cycle. A class of another module of
the same cycle that a module names only in annotations SHALL be imported for the type checker
only, and the package's `__init__.py` SHALL complete those classes once every module of the cycle
is loaded. A module in no cycle, and the `__init__.py` of a target with no cycle, SHALL be written
exactly as they were before this requirement. When the modules of a cycle need each other's
classes while they load (as an `is_a` parent or mixin, a `default_instance` default or a member of
a `union_of`), `rp-generate` SHALL fail at its `python` step, naming the modules and the classes,
and SHALL leave the target's generated files as they were.

#### Scenario: two domain modules that refer to each other
- **GIVEN** a target whose root imports `app_books` and `app_shelves`, each importing the other,
  `Book` referring to a `Shelf` and `Shelf` owning a part declared in `app_books`
- **WHEN** `rp-generate` runs, then `rp-generate --check`
- **THEN** both exit 0, and importing `app_shelves` first, or `app_books` first, gives classes that
  build a `Shelf` with its part from nested data

#### Scenario: a target with no cycle is written as before
- **GIVEN** the toolkit's own targets and the test library, none of whose modules import each other
- **WHEN** they are generated
- **THEN** every generated file, `__init__.py` included, is byte-identical to the one written
  before this requirement

#### Scenario: a cycle that Python cannot load
- **GIVEN** `app_a` and `app_b` importing each other, a class of `app_a` with its `is_a` parent in
  `app_b` and a class of `app_b` with its `is_a` parent in `app_a`
- **WHEN** `rp-generate` runs
- **THEN** it exits 1 with a `python` problem naming `app_a`, `app_b` and the two parents, and
  the target's generated files are left as they were

### Requirement: Two slots do not share one IRI

`rp-generate` SHALL refuse a target whose import closure, toolkit included, has two slots or class
attributes with different names on one expanded IRI, one of them declared in the target's own
modules (rule `slot_iri`). A slot or attribute with `identifier: true` SHALL be left out of the
comparison. The problem SHALL name every slot on that IRI with its module, and the IRI.

#### Scenario: an application slot on the toolkit's membership predicate
- **GIVEN** an application module that defines `parts` on `dcterms:hasPart`, while the toolkit's `has_part` is on `dcterms:hasPart`
- **WHEN** the developer regenerates
- **THEN** generation fails with `[slot_iri]` naming `parts`, `has_part` and `http://purl.org/dc/terms/hasPart`, and nothing is written

#### Scenario: a business identifier beside the identifier slot
- **GIVEN** a class with the toolkit's `id` (`identifier: true`) and a slot `identifier`, both on `dcterms:identifier`
- **WHEN** the developer regenerates
- **THEN** generation succeeds as before

#### Scenario: a default IRI and an attribute on another slot's IRI
- **GIVEN** a slot with no `slot_uri` whose default IRI (the module's default prefix and its name) is another slot's `slot_uri`, or a class attribute on another slot's `slot_uri`
- **WHEN** the developer regenerates
- **THEN** generation fails with `[slot_iri]` naming both

### Requirement: A module another target writes as TypeScript is imported, not copied

When a target writes TypeScript and its schema's import closure holds a module whose
`python_package` is the package of another target of the same project, and that target sets
`typescript`, `rp-generate` SHALL NOT write that module into the importing target's folder. The
importing target's modules SHALL import its types from the owner's folder by a relative path, and
the importing target's `index.ts` SHALL NOT export it. When the owner is not a target of the
project, or sets no `typescript`, the module SHALL be written into the importing target's folder,
as before, unless it is one of the toolkit's shared modules and the project names an owner of the
toolkit's TypeScript.

#### Scenario: the owner writes TypeScript
- **GIVEN** a technical target with `typescript = "web/src/services/generated"` whose schema imports a value module of a target with `typescript = "web/src/domain/generated/values"`
- **WHEN** the developer regenerates
- **THEN** `web/src/services/generated/` holds no file for the value module, its module imports the value types `from "../../domain/generated/values/<module>"`, its `index.ts` does not export the value module, and `tsc --strict` compiles both folders

#### Scenario: the owner's folder is under the importer's
- **GIVEN** an importing target with `typescript = "web/src/domain/generated"` and an owner with `typescript = "web/src/domain/generated/values"`
- **WHEN** the developer regenerates
- **THEN** the importer imports the owner's types `from "./values/<module>"`

#### Scenario: the owner writes no TypeScript
- **GIVEN** a technical target with `typescript` set whose schema imports a value module of a target without `typescript`
- **WHEN** the developer regenerates
- **THEN** the technical target's folder holds the value module's file and its `index.ts` exports it, as before

#### Scenario: the old copy is removed
- **GIVEN** a project whose importing target wrote a copy of the owner's module on an earlier run
- **WHEN** the owner sets `typescript` and the developer regenerates
- **THEN** the copy is removed from the importing target's folder as a stale output

### Requirement: A subclass that narrows an inherited slot generates code that type-checks

When a class redeclares an inherited slot, through `slot_usage` or `attributes`, so that the
generated field's type is not a subtype of an ancestor's field type (multivalued where an ancestor
is single-valued or the reverse, optional where an ancestor is required, or a range that is neither
the ancestor's range nor under it), `rp-generate` SHALL mark that field's line with
`# type: ignore[assignment]` and keep the field's own type. A field whose type is a subtype of
every ancestor's SHALL carry no mark. A unique-key check a class inherits SHALL accept the slot
it checks holding a list, a mapping of values by identifier, one value or none, and SHALL check
the values of a mapping. The generated package SHALL pass mypy with `mypy-generated.ini`.

#### Scenario: an inherited list narrowed to one value
- **GIVEN** an abstract class with an optional multivalued slot `p`, and a subclass whose `slot_usage` sets `p` to `required: true`, `multivalued: false` and a narrower range
- **WHEN** the developer generates and runs mypy with `mypy-generated.ini` over the package
- **THEN** the subclass's field `p` is a single required value, its line ends with `# type: ignore[assignment]`, and mypy reports no error

#### Scenario: an inherited unique key over a list narrowed to one value
- **GIVEN** a class with a multivalued inlined slot whose range declares a unique key, and a subclass that narrows that slot to one required value
- **WHEN** the developer generates and builds an instance of the subclass with one value
- **THEN** the instance validates, a parent instance with two values repeating the key is still refused, and mypy reports no error

#### Scenario: a compatible override carries no mark
- **GIVEN** a subclass that narrows an inherited single-valued slot to a range under the inherited range, keeping its multiplicity and requiredness
- **WHEN** the developer generates
- **THEN** the subclass's field line carries no `# type: ignore`, and mypy reports no error

#### Scenario: a unique key over a slot rendered as a mapping
- **GIVEN** a class with a multivalued slot, `inlined: true` and no `inlined_as_list`, over a class with an identifier that declares a unique key
- **WHEN** the developer generates and builds instances with an empty mapping, with two values of different keys, and with two values repeating the key
- **THEN** the first two validate, the third is refused naming the unique key, and mypy reports no error

### Requirement: The toolkit's TypeScript has one owner in a project

When two or more entries of a project's `[tool.rp-generate]` set `typescript`, exactly one of them
SHALL set `toolkit-typescript = true`. That entry, the owner, SHALL write the TypeScript of the
toolkit's shared modules: every module of the metamodel's closure that has classes or enums, and
the served types as `rp_service.ts` with the modules it imports. Every other entry that sets
`typescript` SHALL write none of those modules: its modules SHALL import their types from the
owner's folder by a relative path, and its `index.ts` SHALL NOT export them. A toolkit module
outside the shared set SHALL be written by each entry whose schema imports it, as before. When one
entry sets `typescript`, the key SHALL change nothing in the files written. An entry that sets both
`typescript` and `toolkit-typescript = true` SHALL list the metamodel's schema files among its
freshness inputs, since it writes their modules. `rp-generate` SHALL refuse the configuration
before any step runs, naming the entries and the key, when several entries set `typescript` and
none or more than one sets `toolkit-typescript = true`, or when an entry sets
`toolkit-typescript = true` without `typescript`, or when two entries set the same `typescript`
folder.

#### Scenario: two TypeScript targets and an owner
- **GIVEN** a project whose entry with `typescript = "web/src/domain/generated"` sets `toolkit-typescript = true` and whose entry with `typescript = "web/src/services/generated"` does not
- **WHEN** the developer regenerates
- **THEN** `web/src/domain/generated/` holds `rp_core.ts` and `rp_service.ts`, `web/src/services/generated/` holds neither, its modules import the toolkit types `from "../../domain/generated/<module>"`, its `index.ts` exports no toolkit module, and `tsc --strict` compiles both folders

#### Scenario: the old copies are removed
- **GIVEN** a project whose second TypeScript target wrote copies of the toolkit modules on an earlier run
- **WHEN** an owner is named and the developer regenerates
- **THEN** the copies are removed from the second target's folder as stale outputs

#### Scenario: one TypeScript target
- **GIVEN** a project with one entry that sets `typescript`, with or without `toolkit-typescript`
- **WHEN** the developer regenerates
- **THEN** its TypeScript folder holds the same files as before this change

#### Scenario: several TypeScript targets and no owner
- **GIVEN** a project with two entries that set `typescript` and none that sets `toolkit-typescript = true`
- **WHEN** the developer runs `rp-generate`
- **THEN** it fails before writing anything, naming both entries and telling the developer to set `toolkit-typescript = true` on the one whose folder holds the toolkit's types

#### Scenario: the key on an entry without TypeScript
- **GIVEN** a project with an entry that sets `toolkit-typescript = true` and no `typescript`
- **WHEN** the developer runs `rp-generate`
- **THEN** it fails before writing anything, naming that entry and saying the key needs `typescript` on the same entry

#### Scenario: two entries share a TypeScript folder
- **GIVEN** a project with two entries that set the same `typescript` folder
- **WHEN** the developer runs `rp-generate`
- **THEN** it fails before writing anything, naming both entries and the folder

#### Scenario: two owners
- **GIVEN** a project with two entries that set `typescript` and `toolkit-typescript = true`
- **WHEN** the developer runs `rp-generate`
- **THEN** it fails before writing anything, naming both entries and saying only one may set the key

#### Scenario: the owner's freshness inputs
- **GIVEN** an entry that sets `typescript` and `toolkit-typescript = true`
- **WHEN** a metamodel schema file changes, one that entry's own schema does not import
- **THEN** `rp-generate --check` reports that entry as stale

#### Scenario: a toolkit module outside the shared set
- **GIVEN** a project with an owner and an importer whose schema imports a toolkit module that is not a metamodel module nor a served one
- **WHEN** the developer regenerates
- **THEN** the importer's folder holds that module's file and its `index.ts` exports it

### Requirement: A dependent class points at its whole with a single slot

`rp-generate` SHALL fail, naming the class and the slot, when a class annotated `rp_dependent_on`
is neither a served aggregate root nor an abstract class whose concrete subclasses are all served
roots; when a subclass of a dependent class annotates another slot; or when, for any concrete
dependent class, the named slot as induced for that class is missing or multivalued, or does not
range over a served root or over an abstract class whose concrete subclasses are all served roots,
or ranges over the tenant root or a root the toolkit writes. The induced slot MAY be optional. It
SHALL fail when the dependence between concrete classes, ranges expanded to their concrete
subclasses, forms a cycle, a class depending on itself included, naming the classes of the cycle
in order.

#### Scenario: an optional pointer
- **GIVEN** `AuditResult` annotated `rp_dependent_on: of_audit` and `of_audit` not required
- **WHEN** `rp-generate` runs
- **THEN** it succeeds

#### Scenario: a multivalued pointer
- **GIVEN** `of_audit` multivalued
- **WHEN** `rp-generate` runs
- **THEN** it fails naming `AuditResult` and `of_audit`

#### Scenario: a pointer over a class that is no root
- **GIVEN** `of_audit` ranging over an owned class
- **WHEN** `rp-generate` runs
- **THEN** it fails naming `AuditResult` and `of_audit`

#### Scenario: a cycle of dependence
- **GIVEN** `AuditResult` dependent on `AuditFinding` and `AuditFinding` dependent on `AuditResult`
- **WHEN** `rp-generate` runs
- **THEN** it fails naming both classes

#### Scenario: the annotation on an abstract base
- **GIVEN** an abstract `AuditResult` annotated `rp_dependent_on: of_audit` whose concrete
  subclasses are served roots
- **WHEN** `rp-generate` runs
- **THEN** it succeeds

#### Scenario: a chain of two levels
- **GIVEN** `AuditFinding` dependent on `AuditResult`, itself dependent on `Audit`
- **WHEN** `rp-generate` runs
- **THEN** it succeeds

### Requirement: A consumer schema imports the toolkit's technical modules

A consumer schema SHALL be able to import each schema module under
`rdf_persistence/model/technical/` by the path `rdf_persistence/model/technical/<theme>/<module>`,
as it imports a metamodel module by `rdf_persistence/model/<module>`. The imports a consumer could
write before SHALL resolve as before.

#### Scenario: the problem module
- **GIVEN** a consumer technical schema whose `imports` hold `rdf_persistence/model/technical/api/rp_api_entrypoints`
- **WHEN** `rp-generate` runs
- **THEN** the import resolves to the installed package's module, and no file is looked up under the consumer's folder

### Requirement: A consumer class extends a toolkit technical class the package exports

A generated Python class whose consumer class is `is_a` a toolkit technical class SHALL inherit
it, imported from the face that exports it (`rdf_persistence.api` for a module under
`rdf_persistence/api/`, else `rdf_persistence`); its TypeScript interface SHALL hold every field
of the toolkit class. When neither face exports the toolkit class, or an enum a consumer slot is
ranged to, generation SHALL fail, naming the consumer class and the class or enum.

#### Scenario: a consumer problem
- **GIVEN** a consumer technical module that imports the problem module and declares `HeldKeyProblem` with `is_a: Problem` and one extra slot
- **WHEN** `rp-generate` runs
- **THEN** the generated Pydantic class inherits `Problem` imported from `rdf_persistence.api`, and `tsc --strict` accepts assigning a `HeldKeyProblem` to a `Problem`

#### Scenario: a class the package does not export
- **GIVEN** a consumer class `is_a` a technical class that neither face exports
- **WHEN** `rp-generate` runs
- **THEN** it fails, naming both classes, and writes nothing

#### Scenario: an enum the package does not export (S6)
- **GIVEN** a consumer class with a slot ranged to a technical enum that neither face exports
- **WHEN** `rp-generate` runs
- **THEN** it fails, naming the consumer class and the enum, and writes nothing

### Requirement: A slot can hold language-tagged strings

The toolkit metamodel SHALL offer a language-string range, `lang_string`. A slot with that range
SHALL generate a Python field holding rdflib `Literal`s that each carry a language tag, kept as
given (a list of them when the slot is multivalued); a SHACL property with
`sh:datatype rdf:langString`; a JSON-LD term that carries no `@type`; and a TypeScript type of JSON-LD
value objects `{ "@value": string; "@language": string }`. The field SHALL accept a tagged `Literal`
or a value object and SHALL refuse, naming the field, a value with no language tag or a malformed
one. A slot ranged `string` SHALL keep generating as it does today.

#### Scenario: the generated targets of a language-string slot
- **GIVEN** a model whose class `Book` has a multivalued slot `titles` with the language-string range
- **WHEN** the model is generated
- **THEN** the SHACL shape of `Book` says `sh:datatype rdf:langString` for `titles`, its JSON-LD
  term has no `@type`, the Python field holds `Literal("Dune", lang="en")`, and the TypeScript
  field holds `{"@value": "Dune", "@language": "en"}`

#### Scenario: a value object becomes a tagged literal
- **GIVEN** the generated `Book`
- **WHEN** it is built with `titles` `[{"@value": "Dune", "@language": "EN"}]` and dumped as JSON
- **THEN** the field holds `Literal("Dune", lang="EN")` and the JSON is the same value object

#### Scenario: an untagged value in a language-string field
- **GIVEN** the generated `Book`
- **WHEN** it is built with `titles` `["Dune"]`, `[Literal("Dune")]`,
  `[{"@value": "Dune", "@language": "not a tag!"}]` or `[{"@value": "Dune", "@language": "en\n"}]`
- **THEN** it is refused naming `titles`

### Requirement: A language-string slot keeps one range and stays out of unique keys

`rp-generate` SHALL refuse, naming the class and the slot, a `slot_usage` or an attribute that
changes a slot's range to or from `lang_string`, and a `lang_string` slot among a class's unique-key
slots.

#### Scenario: a range narrowed to a language string
- **GIVEN** a model whose class `Book` narrows the inherited `label`, ranged `string`, to
  `lang_string` in its `slot_usage`
- **WHEN** it is generated
- **THEN** `rp-generate` refuses it naming `Book` and `label`

#### Scenario: a language string in a unique key
- **GIVEN** a model whose class `Book` declares a unique key over `titles`, ranged `lang_string`
- **WHEN** it is generated
- **THEN** `rp-generate` refuses it naming `Book` and `titles`

### Requirement: A decimal number has one form in JSON and TypeScript

A slot ranged `decimal` or `float` SHALL be read as a JSON string holding its lexical form, and its
TypeScript and OpenAPI types SHALL say string; a slot ranged `double` SHALL be read as a JSON number
under its own JSON name, and its TypeScript and OpenAPI types SHALL say number. A write SHALL keep
each slot's datatype whether the client sends a number or a string. A slot ranged over a type
derived from `decimal` or `float` SHALL be typed as they are, and an OpenAPI property rewritten to
string SHALL keep its description (and its title, where the generated schema gives one).

#### Scenario: reading the three ranges
- **GIVEN** a stored aggregate with `dec` `"1.5"^^xsd:decimal`, `flt` `"1.5"^^xsd:float` and `dbl`
  `"1.5"^^xsd:double`
- **WHEN** it is read as plain JSON and as JSON-LD
- **THEN** both show `"dec": "1.5"`, `"flt": "1.5"` and `"dbl": 1.5`, and the generated TypeScript
  says `dec: string`, `flt: string`, `dbl: number`

#### Scenario: a number or a string written to a double slot
- **GIVEN** a plain-JSON write with `"dbl"` set to `3`, `3.0` or `"3"`, or a JSON-LD write with
  `"dbl"` set to `3` or `"3"`
- **WHEN** it is stored
- **THEN** the store holds `dbl` as an `xsd:double`, and the SHACL datatype check passes

#### Scenario: a boolean written to a double slot
- **GIVEN** a plain-JSON or JSON-LD write with `"dbl": true`
- **WHEN** it is written
- **THEN** it is refused as an invalid body naming `dbl`

#### Scenario: a type derived from decimal, and the property's text
- **GIVEN** a slot ranged over a type whose `typeof` is `decimal`, with a description
- **WHEN** the model is generated
- **THEN** its TypeScript type is `string`, and its OpenAPI property is `{"type": "string"}` with the
  slot's description

### Requirement: A module's class reference is generated as an includable AsciiDoc fragment

When a target sets `docs`, `rp-generate` SHALL write, for each module of the target that defines a
class or an enum, one file `<module>.adoc` with no document title, in which each class and each
enum is a level-1 section with the anchor `<default_prefix>_<Name>`. A class section SHALL state the
class's description, IRI, parent, mixins, aggregate role (one of mixin, abstract root, abstract,
not stored, tenant root, dependent root, root, part, none, read from the same schema structure the
other outputs use), its unique keys with their scope, its workflow, and a table of the slots it
declares or narrows, except internal ones, with each slot's name, IRI, range, cardinality and
description, the range marked owned or loaded graph where it is. A range defined in the target's
modules SHALL link to its section; any other range SHALL be shown as text. An enum section SHALL
state each value with its meaning and description. A `|` in a table cell and an attribute
reference `{name}` SHALL be escaped. Two runs on the same inputs SHALL write byte-identical files,
which name no date, version or absolute path.

#### Scenario: the toy library's reference is the golden file
- **GIVEN** the toy library with `docs` set
- **WHEN** it is generated
- **THEN** the fragments equal the committed ones, byte for byte

#### Scenario: an aggregate root and its part
- **WHEN** the toy library's books fragment is generated
- **THEN** `Book` is a root with the path `books` and the key `isbn_key` across the tenant
- **AND** `Chapter` is a part of `Book` through `chapters`, and `Book`'s `chapters` row links to `Chapter` and says owned

#### Scenario: a dependent aggregate
- **WHEN** the toy library's audits fragment is generated
- **THEN** each class that names a pointer with `rp_dependent_on` is a dependent root naming its whole and its pointer

#### Scenario: a description that would break the table
- **GIVEN** a slot whose description is "one | two, see {type}"
- **WHEN** the fragment is generated
- **THEN** its cell holds `one \| two, see \{type}` and the table keeps five columns

#### Scenario: a target without docs
- **GIVEN** a target that does not set `docs`
- **WHEN** it is generated
- **THEN** no `.adoc` file is written and its manifest's inputs hold no workflow or roles file

### Requirement: The freshness check is skipped when nothing it reads changed

The freshness plugin SHALL record, after a clean check, the size and modification time of every
file the check reads, and SHALL skip the check in a later session when every one of them is
unchanged and no file was added to or removed from the inputs. Any difference SHALL run the full
check; a failed check SHALL record nothing. `rp-generate --check` and `make check-freshness`
SHALL always run the full check.

#### Scenario: nothing changed
- **GIVEN** a clean freshness check recorded
- **WHEN** a pytest session starts and no input, manifest or output changed
- **THEN** the check is skipped

#### Scenario: an input changed
- **GIVEN** a clean freshness check recorded
- **WHEN** a schema input is edited, or a template file is added, or a generated output is deleted
- **THEN** the full check runs and a stale target stops the session as before

### Requirement: The type check's cache stays bounded

The type check of `rp-generate --check` SHALL keep mypy's cache in the user's cache folder, one
folder per git repository (keyed on its common git folder, so every worktree of a repository shares
it), and SHALL use, for a project in no git repository, a cache removed when the check ends.

#### Scenario: a project in no git repository
- **GIVEN** a project folder outside any git repository, such as a temporary folder
- **WHEN** the type check runs on it
- **THEN** no folder is left in the user's cache folder after the check

#### Scenario: two worktrees of one repository
- **GIVEN** a repository and a second worktree of it
- **WHEN** the type check runs on each
- **THEN** both use the same cache folder

### Requirement: The TypeScript names the family of a served class

For each served aggregate root that has concrete descendants, `rp-generate` SHALL write, in the
TypeScript module that declares the root, `export type <Root>Family = <Root> | <Descendant> …;`, the
root first and its concrete descendants by name, a class that takes the root or a descendant as a
mixin included, importing a descendant from another module as a type. It SHALL write none for a
class without descendants. It SHALL fail, naming both, when the schema declares a class or an enum
with the name of such a type.

#### Scenario: a served class with a subclass
- **GIVEN** the toy's `Magazine`, served at `magazines`, and `SpecialIssue`, a kind of magazine with no path of its own
- **WHEN** the developer regenerates
- **THEN** `books.ts` holds `export type MagazineFamily = Magazine | SpecialIssue;` and no family type for `Book`

#### Scenario: a declared name equal to a family type
- **GIVEN** a schema that declares a class `MagazineFamily` beside a served `Magazine` with a subclass
- **WHEN** the developer regenerates
- **THEN** it fails naming `MagazineFamily` and `Magazine`

#### Scenario: a class that takes the served class as a mixin
- **GIVEN** a served class and a concrete class that takes it as a mixin
- **WHEN** the developer regenerates
- **THEN** the served class's family type lists the mixin user too

### Requirement: A generation run parses each schema file once and never serves a stale parse

Within one generation run, `rp-generate` SHALL parse a schema file at most once while the file is
unchanged, however many schema views the run builds. A file whose size or modification time changed
during the run SHALL be parsed again, and every run SHALL start with nothing parsed, so an edit
made between two runs is seen by the next run even when it keeps the file's size and modification
time. Each view SHALL hold its own copy of the schemas it reads: a change made to the schemas of one
view SHALL NOT show in another. Outside a generation run, LinkML SHALL load schemas as it does
without the toolkit. Whether a parse was reused SHALL NOT change the output (Requirement: Generated
output is reproducible).

#### Scenario: a second view of an unchanged import
- **GIVEN** a root schema that imports a leaf schema
- **WHEN** a generation run builds two views of the root
- **THEN** the root and the leaf are each parsed once

#### Scenario: an import edited during the run
- **GIVEN** a run that has built a view of the root
- **WHEN** the leaf is rewritten with a longer description and a second view is built
- **THEN** the leaf is parsed again and the second view holds the new description

#### Scenario: an edit between two runs
- **GIVEN** a run that parsed the leaf and has ended
- **WHEN** the leaf is rewritten to the same size and given back its modification time, and the
  next run builds a view
- **THEN** that view holds the new description

#### Scenario: two views of one import
- **GIVEN** two views of the root built in one run
- **WHEN** the leaf's class description is changed through the first view
- **THEN** the second view still holds the description of the file

#### Scenario: outside a run
- **WHEN** a generation run ends
- **THEN** LinkML's own schema loading is back in place, and a view built afterwards loads the root

### Requirement: An annotation the toolkit reads takes only its allowed values

`rp-generate` SHALL refuse, naming the element, the annotation and the value, an annotation the
toolkit reads whose value is not one the annotation allows. A flag annotation, `rp_loaded_graph`
among them, SHALL take `true` or `false` only.

#### Scenario: a loaded-graph flag that is not a boolean
- **GIVEN** a class whose slot `graphs` carries the annotation `rp_loaded_graph: maybe`
- **WHEN** the schema is checked
- **THEN** a problem names `graphs`, `rp_loaded_graph` and `maybe`
- **AND** the same slot with `rp_loaded_graph: true` or `rp_loaded_graph: false` raises no
  annotation problem

### Requirement: The identifier keeps its JSON-LD term

In a generated JSON-LD context, the term of a slot marked `identifier: true` SHALL map to `@id`,
whatever the order of the slots and of the imports. A slot that is not an identifier and whose
term (its alias, or its name under `field_name: slot`) equals an identifier's term SHALL take its
slot name as its term instead, also in a class-scoped term; its JSON field name and its generated
Python field SHALL stay as they are. When that slot's name is itself the identifier's term,
`rp-generate` SHALL fail with an error naming the slot and the term. A schema with no identifier
slot SHALL keep the alias as the term.

#### Scenario: a field named id beside the identifier
- **GIVEN** a schema whose identifier slot `id` has the term `id`, and a slot `result_id` with
  `alias: id`, declared before or after the identifier
- **WHEN** the context is generated
- **THEN** `id` maps to `@id`, and `result_id` maps to the slot's IRI

#### Scenario: the new term in a class that makes it a list
- **GIVEN** the same schema, where one class makes `result_id` multivalued
- **WHEN** the context is generated
- **THEN** `id` maps to `@id`, and that class's scoped context holds `result_id` as a set

#### Scenario: a class that narrows the field keeps the identifier's term
- **GIVEN** the same schema, where one class narrows `result_id` in its `slot_usage`
- **WHEN** the context is generated
- **THEN** `id` maps to `@id`, `result_id` maps to the slot's IRI, and the narrowed copy adds no
  term of its own

#### Scenario: a field named like the identifier is refused
- **GIVEN** a schema whose identifier slot `iri` has `alias: id`, and a slot named `id` that is not
  an identifier
- **WHEN** the context is generated
- **THEN** generation fails naming the slot `id` and the term `id`

#### Scenario: a model with no identifier keeps its id field
- **GIVEN** a schema with no identifier slot and a slot `sse_id` with `alias: id`
- **WHEN** the context is generated
- **THEN** `id` maps to the IRI of `sse_id`

#### Scenario: the toolkit's API context
- **WHEN** the toolkit's API schema, which imports the core, or a schema that imports the API
  schema, is generated
- **THEN** its context maps `id` to `@id`, `operation_id` to `operationId` and `result_id` to
  `resultId`

### Requirement: One IRI names one element across a project's targets

After every target of a run has passed its steps and before any file is written, in a run and in
`--check`, `rp-generate` SHALL index the classes, enums, slots and class attributes (those with
`identifier: true` left out) and permissible values' `meaning` of every module in the targets'
import closures whose `module_kind` is not `technical`, each defining module counted once however
many targets import it, and SHALL fail the run with rule `project_iri` for each expanded IRI that
names: two classes or enums; a class or an enum and a slot or a permissible value; a slot and a
permissible value; or slots of two different ranges, a slot without a range taking its module's
`default_range`. Slots of one range with different names, and several permissible values, on one
IRI SHALL pass, as SHALL an IRI in LinkML's own namespace. The rule SHALL hold the same within one
module, within one target, and in a run of one target. The problem SHALL name the IRI and every
element on it with its kind and its module's file (relative to the project when it lies in it,
else the module's `id`), and no generated file SHALL be written, except a migration a target's
lock step already drafted in that run.

#### Scenario: two classes on one IRI inside one target
- **GIVEN** one target whose modules declare classes `Item` and `Entry`, both on `ex:Item`
- **WHEN** `rp-generate` runs
- **THEN** it fails with `[project_iri]`, naming both classes

#### Scenario: one class IRI in two value targets
- **GIVEN** two targets whose value modules each declare a class `PlanItem` on `ex:PlanItem`
- **WHEN** `rp-generate` runs
- **THEN** it fails with `[project_iri]`, naming the IRI and both classes with their module files, and writes nothing

#### Scenario: a module shared by two targets
- **GIVEN** two targets that both import one module declaring `PlanItem` on `ex:PlanItem`
- **WHEN** `rp-generate` runs
- **THEN** it reports no `project_iri` problem

#### Scenario: a slot in one target and an enum value in another
- **GIVEN** one target with a slot on `ex:status` and another with an enum value whose meaning is `ex:status`
- **WHEN** `rp-generate --check` runs
- **THEN** it fails with `[project_iri]`, naming the slot and the enum value

#### Scenario: one property under two names
- **GIVEN** two targets with slots `release_tag` and `tag`, both strings, on one IRI
- **WHEN** `rp-generate` runs
- **THEN** it reports no `project_iri` problem

#### Scenario: one property with two ranges
- **GIVEN** two targets with slots on one IRI, one ranging over strings, the other over integers
- **WHEN** `rp-generate` runs
- **THEN** it fails with `[project_iri]`, naming both slots

#### Scenario: technical modules
- **GIVEN** two technical targets whose modules give one IRI to a slot and an enum value
- **WHEN** `rp-generate` runs
- **THEN** it reports no `project_iri` problem

### Requirement: A class names the slots its writes derive

A class MAY carry the annotation `rp_derived`, whose value is one or more slot names separated by
one space: the slots a write transformer fills on the generic writes. A subclass SHALL carry its
`is_a` ancestors' derived slots; a mixin's SHALL NOT be carried. The hard check SHALL fail
generation, naming the class, when the value is not of that form, names a slot the class does not
have, names the identifier or an `internal` or bookkeeping slot, or is on a class that is neither a
client-written aggregate root, nor a file class ("A file class names the slots its fill hook
fills"), nor an `is_a` ancestor of one. For every concrete class of the family
of a client-written served root, and every class those hold through an owned or inlined slot, when it
is a class of the target's own schemas (a toolkit class keeps its own form), `rp-generate` SHALL write a component `<Class>Write` and, for a TypeScript target, an interface
`<Class>Write` in the class's module: the slots of the class's component or interface less the
`toolkit_filled` slots, with the identifier and the derived slots not required, and an owned or inlined class range given as its
write form; the `<Root>Family` type of a client-written served root SHALL get `<Root>WriteFamily`,
the union of its kinds' write forms, and no other family SHALL. The class's own component,
interface, Python model and shapes SHALL NOT change. A schema class, or a type the served schemas
reserve (as `PlannedWrite`), named like a write form or a write family SHALL fail generation,
naming both.

#### Scenario: a derived label
- **GIVEN** a schema whose `Book` carries `rp_derived: label`
- **WHEN** `rp-generate` runs with a TypeScript target
- **THEN** `BookWrite` in the components and in the TypeScript has `label` and `id` optional, a body with neither is valid against the `BookWrite` component, `Book` keeps both required, and the SHACL shape of `Book` still requires `label`

#### Scenario: a part's identifier
- **WHEN** `rp-generate` runs on the toy library
- **THEN** `BookWrite.chapters` holds `ChapterWrite` items, whose `id` is optional, and `tsc --strict` accepts the TypeScript

#### Scenario: a subclass carries its parent's derived slots
- **GIVEN** an abstract root `Item` carrying `rp_derived: label` and its served subclass `Gadget`
- **WHEN** `rp-generate` runs
- **THEN** `GadgetWrite` has `label` optional

#### Scenario: a derived slot that is no slot of the class
- **GIVEN** a schema whose `Book` carries `rp_derived: lable`, or `rp_derived: id`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a problem naming `Book` and the value

#### Scenario: on a service-written root
- **GIVEN** a schema whose service-written root, no file class, carries `rp_derived: label`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a problem naming the class

#### Scenario: a class named like a write form
- **GIVEN** a schema with a served root `Book` and a class `BookWrite`, or a client-written served root `Planned`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a problem naming `BookWrite` as the write form of `Book`, or `PlannedWrite` as a served type

#### Scenario: from a UML class tagged value
- **GIVEN** a UML class with the tagged value `rp_derived` = `label`
- **WHEN** it is converted
- **THEN** the class carries `annotations: {rp_derived: label}`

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

### Requirement: A slot over a class family is typed as its concrete classes

A generated slot that holds its class inline (an owned part or a nested value, never a reference)
and whose range is a class with at least one concrete descendant in the generated schema (all its
modules) SHALL be typed, in the generated Python, in the generated TypeScript and
in the OpenAPI components, as the union of the range's concrete family: the range first when it is
concrete, then its concrete descendants by name; an abstract or mixin class SHALL NOT be a member.
The range is the slot's induced range, so a `slot_usage` that narrows it narrows the union. A slot
whose range has no concrete descendant SHALL keep the type it has today. A dump of a member
(`model_dump`, `model_dump_json`, with or without `exclude_none`) SHALL carry its own slots and its
class name under `type`, and SHALL validate back as the same member. A part's JSON-LD frame SHALL
nest the members' own owned parts and keep their own references as IRIs.

#### Scenario: the union in Python, TypeScript and OpenAPI
- **GIVEN** the toy's `Book.formats`, ranging over the abstract `Format` with the concrete
  `PrintFormat` and `DigitalFormat`
- **WHEN** the models are generated
- **THEN** the Python field is a list of `PrintFormat | DigitalFormat`, the TypeScript field an
  array of `PrintFormat | DigitalFormat`, and the OpenAPI items `anyOf` the two

#### Scenario: a concrete range keeps its place first
- **GIVEN** the toy's `Chapter.notes`, ranging over the concrete `Note` with the subclass `MarginNote`
- **WHEN** the models are generated
- **THEN** the field is a list of `Note | MarginNote`

#### Scenario: a member declared in an importing module
- **GIVEN** a schema whose range class is declared in one module and a concrete subclass in a
  module that imports it
- **WHEN** the models are generated
- **THEN** the union holds the subclass, and the generated package imports without error

#### Scenario: a dump validates back as the same member
- **GIVEN** a book holding a print format with no `pages` and a digital format of 4 MB
- **WHEN** the book is dumped with `exclude_none` and validated back
- **THEN** it holds a `PrintFormat` with no pages and a `DigitalFormat` of 4 MB, and each dumped
  format carries its `type`

#### Scenario: a reference stays an IRI
- **GIVEN** the toy's `Loan.lends`, a reference over the abstract `LendingItem`, whose kinds are concrete
- **WHEN** the models are generated
- **THEN** the field is typed as today, an IRI string

#### Scenario: a range with no concrete descendant is unchanged
- **GIVEN** the toolkit's own schema, where no inlined slot ranges over a class with a concrete descendant
- **WHEN** the models are generated
- **THEN** the generated toolkit code does not change

### Requirement: The manifest records the library's reading interface

A target's manifest SHALL record as inputs, besides its schemas and the generator's files, exactly
the library modules of the generator's reading interface (`library_interface.READING`), so that a
change to any of them reports the target as stale, and a change to a library module outside it does
not.

#### Scenario: a module of the interface changes
- **GIVEN** a generated copy of the toy library
- **WHEN** `rdf_persistence/schema/services/vocabulary.py` changes and `rp-generate --check` runs
- **THEN** the check fails naming `rdf_persistence/schema/services/vocabulary.py` as a stale input

#### Scenario: a library-only schema helper changes
- **GIVEN** a generated copy of the toy library
- **WHEN** `rdf_persistence/schema/services/served_structure.py` changes and `rp-generate --check`
  runs
- **THEN** the check passes

### Requirement: Roles and workflows are generated from the model

The root schema of a target MAY carry the annotation `rp_policy`, whose value is one policy
document (roles, agents), and the annotation `rp_workflows`, whose value is a list of workflow
documents, each in the explicit `tag`/`value` form. `rp-generate` SHALL validate them with the
toolkit's generated models, SHALL write `<root name>.roles.yaml` (the policy file's mapping form)
and `workflows/<workflow name>.workflow.yaml` into the target's Python folder, and SHALL load the
written files with the toolkit's policy and workflow loaders and check the workflows against the
schema and the roles, as the service does at start; a refusal SHALL fail the run naming the
annotation and the element, and nothing SHALL be written. The written files SHALL be outputs of the
manifest. Each annotation SHALL be read from the root schema, or, when the root schema does not
carry it, from the one module of the target's own schemas that does; with two schemas carrying one
annotation, with a value of the wrong form, with two workflows of one name, or with an annotation
and a hand-written file of the same kind beside the root schema (a file the target's own manifest
records as an output is not hand-written), the run SHALL fail naming them. A hand-written roles or
workflow file SHALL NOT be read; without the annotation of its kind it SHALL be ignored.
A target whose schemas carry neither annotation SHALL write neither file.

#### Scenario: a schema with roles and a workflow
- **GIVEN** the toy library's root schema with `rp_policy` defining `librarian` and `reviewer`, and
  `rp_workflows` defining `review`
- **WHEN** it is generated
- **THEN** the Python folder holds `library.roles.yaml`, which the policy loader reads with the two
  roles, and `workflows/review.workflow.yaml`, which the workflow loader reads with its three
  transitions

#### Scenario: a wrapper root imports the converted root
- **GIVEN** a root schema that carries neither annotation and imports `rdf_persistence/model/rp_prefixes`
  and a converted root carrying `rp_policy` and `rp_workflows`
- **WHEN** it is generated
- **THEN** the run succeeds and writes the roles file and the workflow files from the converted
  root's annotations

#### Scenario: two schemas carry one annotation
- **GIVEN** a root schema and a module it imports, both carrying `rp_policy`
- **WHEN** it is generated
- **THEN** the run fails naming `rp_policy` and both schemas

#### Scenario: a transition with an undefined role
- **GIVEN** a workflow in `rp_workflows` whose transition names `archivist`, a role `rp_policy`
  does not define
- **WHEN** it is generated
- **THEN** the run fails naming `rp_workflows` and `archivist`, no message names a staging path,
  and no output file changes

#### Scenario: an annotation and a hand-written file
- **GIVEN** a root schema with `rp_policy` and a `library.roles.yaml` beside it
- **WHEN** it is generated
- **THEN** the run fails naming the annotation and the file

#### Scenario: a generated policy file edited by hand
- **GIVEN** a generated copy of the toy library
- **WHEN** a role is added to the generated `library.roles.yaml` and `rp-generate --check` runs
- **THEN** the check fails naming the file as edited by hand

### Requirement: The reference shows a class's workflow and the roles from the model

For a target that sets `docs`, `rp-generate` SHALL show, for each class that follows a workflow,
the workflow's IRI, its states with the initial one marked, whether it is assignable, and its
transitions with their roles, whether a comment is required and whether they clear the assignees;
and SHALL add a `Roles` section with the anchor `<default_prefix>_roles` to the fragment of the
target's first module, by name, annotated `module_kind: access`, or to the root schema's module
when no module of the target is (that module getting a fragment even if it defines no class),
listing each role in order with its level, its actions in order, and each transition that names
the role, or none. Both SHALL be read from the `rp_workflows` and `rp_policy` the requirement
"Roles and workflows are generated from the model" reads. A class whose workflow none defines
SHALL show the workflow's name only; with no policy there SHALL be no roles section. For each
workflow the diagrams step SHALL write `workflows/<workflow name>.mmd`, a state diagram with the
initial state and every transition labelled by its roles.

#### Scenario: a class under a workflow
- **GIVEN** the toy's `Book` follows `review`, defined in the root schema's `rp_workflows`
- **WHEN** the books fragment is generated
- **THEN** it shows the states `draft` (initial), `in_review` and `accepted`, and the three
  transitions with their roles, the one from `in_review` to `draft` requiring a comment

#### Scenario: the roles of the toy library
- **GIVEN** the toy library's `rp_policy` and its `review` workflow
- **WHEN** the toy is generated with `docs` set
- **THEN** the access fragment ends with a roles section listing the roles in order, each with the
  `review` transitions that name it, and no other fragment has a roles section

#### Scenario: hand-written files of an older schema
- **GIVEN** a root schema with neither annotation, a `library.roles.yaml` beside it and
  `workflows/review.workflow.yaml` under it
- **WHEN** it is generated with `docs` set
- **THEN** the run succeeds with no warning, and no fragment shows their roles or workflow

#### Scenario: the state diagram
- **GIVEN** the toy library's `review` workflow
- **WHEN** it is generated
- **THEN** `workflows/review.mmd` is a state diagram starting at `draft` with one labelled line per
  transition, the one from `in_review` to `draft` marked as needing a comment

#### Scenario: a workflow with no definition
- **GIVEN** a class annotated `workflow: intake` and no workflow named `intake`
- **WHEN** the fragment is generated
- **THEN** the class shows the workflow `intake` by name, and the run succeeds

### Requirement: The shapes carry form hints

`rp-generate` SHALL add to the shapes, for a slot in a LinkML slot group (`slot_group` naming a
slot with `is_grouping_slot: true`), `sh:group` naming one `sh:PropertyGroup` per grouping slot,
labelled with the grouping slot's title (or name) and ordered by its `rank` when it has one; for a
slot the toolkit fills (annotated `toolkit_filled: true`), derives (`rp_derived` on the class or
an `is_a` ancestor) or keeps for bookkeeping (annotated `bookkeeping: true`: `created`,
`modified`, `creator`, `contributor`), a read-only hint; and for a slot annotated `rp_editor` or `rp_viewer`, the
named editor or viewer. The terms SHALL be the SHACL 1.2 UI draft's where it defines one, else the
toolkit's, fixed in one table the reference page shows. An editor or viewer name outside the table
SHALL fail the run naming the slot and the allowed names, and so SHALL a slot group name that is
not a URL segment (the group's IRI ends with it). The hints SHALL NOT change what a body conforms
to.

#### Scenario: a slot group
- **GIVEN** `Book`'s `title` and `isbn` in the slot group `identity`, titled `Identity`, rank 1
- **WHEN** the shapes are generated
- **THEN** both property shapes name the same group, labelled `Identity` with order 1

#### Scenario: a derived slot
- **GIVEN** a served class whose `rp_derived` names `display_name`
- **WHEN** the shapes are generated
- **THEN** the `display_name` property carries the read-only hint

#### Scenario: a bookkeeping slot
- **GIVEN** a slot annotated `bookkeeping: true`
- **WHEN** the shapes are generated
- **THEN** its property shape carries `shui:readOnly true`

#### Scenario: an editor and a viewer
- **GIVEN** a slot annotated `rp_editor: textArea` and `rp_viewer: html`
- **WHEN** the shapes are generated
- **THEN** its property shape carries `shui:editor shui:TextAreaEditor` and
  `shui:viewer shui:HTMLViewer`

#### Scenario: a group name
- **GIVEN** a slot whose `slot_group` is named `two words`, not a URL segment
- **WHEN** it is generated
- **THEN** the run fails naming the slot and the group name

#### Scenario: an unknown editor
- **GIVEN** a slot annotated `rp_editor: slider`, a name not in the table
- **WHEN** it is generated
- **THEN** the run fails naming the slot, `slider` and the allowed names

#### Scenario: validation unchanged
- **GIVEN** a body valid and one invalid against the toy library's shapes before the hints
- **WHEN** both are validated against the shapes with the hints
- **THEN** each conforms or fails as before

### Requirement: A TypeScript target may hold the client runtime

An entry that sets `typescript-client = true` SHALL get `rp_client.ts`, the client runtime, and
`rp_client_fake.ts`, its test fake, in its TypeScript folder; an entry that sets `typescript-client`
to a relative folder path SHALL get them in that folder instead. The key SHALL be refused, before any step runs, where it
cannot be honoured (the scenarios name the cases). Without the key nothing a target writes SHALL
change. The module names `rp_client` and `rp_client_fake` SHALL be reserved.

#### Scenario: the toy asks for the runtime
- **GIVEN** the toy's domain entry with `typescript-client = true`
- **WHEN** `rp-generate` runs twice
- **THEN** its folder holds the same `rp_client.ts` and `rp_client_fake.ts` both times, beside
  `rp_service.ts`, and `index.ts` names neither

#### Scenario: the key on the wrong entry
- **GIVEN** two TypeScript entries, the first owning the toolkit's TypeScript
- **WHEN** the second sets `typescript-client = true` and `rp-generate` runs
- **THEN** it fails before writing anything, naming the second entry and `toolkit-typescript`

#### Scenario: the key where it cannot be honoured
- **GIVEN** an entry without `typescript` that sets `typescript-client`, or `typescript-client` set
  on more than one entry
- **WHEN** `rp-generate` runs
- **THEN** it fails before any step runs, naming the entry and `typescript-client`

#### Scenario: the files are the same and unexported
- **GIVEN** an entry with `typescript-client` set
- **WHEN** `rp-generate` runs on every run
- **THEN** `rp_client.ts` and `rp_client_fake.ts` are written the same each time and `index.ts`
  exports neither

#### Scenario: no key, no change
- **GIVEN** a consumer that does not set `typescript-client`
- **WHEN** `rp-generate` runs
- **THEN** it writes the same files as before this change

#### Scenario: the runtime in a folder of its own
- **GIVEN** an entry with `typescript = "web/src/domain/generated"` and
  `typescript-client = "web/src/adapters/api/generated"`, a path relative to the folder of the
  `pyproject.toml` with the form of `typescript`
- **WHEN** `rp-generate` runs
- **THEN** `rp_client.ts` and `rp_client_fake.ts` are in `web/src/adapters/api/generated`, the
  TypeScript folder holds neither, and the entry's manifest lists both at their new place

#### Scenario: the runtime moved from the TypeScript folder
- **GIVEN** a project generated with `typescript-client = true`
- **WHEN** the key becomes a folder path and `rp-generate` runs again
- **THEN** the files are written in the new folder and the copies the previous run wrote in the
  TypeScript folder are deleted

#### Scenario: a folder that is not a relative path
- **GIVEN** an entry with `typescript-client` set to `/abs/folder`, `../outside` or `""`
- **WHEN** `rp-generate` runs
- **THEN** it fails before writing anything, naming the entry and `typescript-client`

### Requirement: The components follow the LinkML types

The OpenAPI components and the TypeScript that `rp-generate` writes SHALL describe a value the same
way: a slot ranging over `linkml:Any` SHALL hold any JSON value (an unconstrained schema, `unknown`
in TypeScript); a slot fixed to one string SHALL be typed as that string in TypeScript; a
bookkeeping slot SHALL be left out of a component unless the class requires it or the toolkit
writes the class (`rp_writes: toolkit`), whose answer carries its tracking: such a slot SHALL then
be read-only and not required; and the component of an abstract class SHALL not refuse additional
properties, since it is only ever the base of another schema.

#### Scenario: Any is any JSON value
- **GIVEN** a class with a slot whose range is `linkml:Any`
- **WHEN** `rp-generate` writes its components
- **THEN** the `Any` component states no type, and openapi-typescript renders it `unknown`

#### Scenario: a slot fixed to one string is that string
- **GIVEN** a slot whose value is fixed to one string on a class
- **WHEN** `rp-generate` writes the class's TypeScript
- **THEN** the field is typed as that string literal; a slot not fixed stays `string`

#### Scenario: a bookkeeping slot a class requires is documented
- **GIVEN** a class that requires the bookkeeping slot `version`, and a class that does not list it
- **WHEN** `rp-generate` writes their components
- **THEN** the first component declares `version` and the second does not

#### Scenario: a bookkeeping slot of a class the toolkit writes is shown read-only
- **GIVEN** the toolkit-written class `Comment` and the document class `Book`, both tracked
- **WHEN** `rp-generate` writes their components
- **THEN** `Comment` declares `created` and `creator` read-only and not required, and `Book`
  declares neither

#### Scenario: an abstract component is open
- **GIVEN** an abstract class and a concrete class
- **WHEN** `rp-generate` writes their components
- **THEN** the abstract one does not refuse additional properties, and the concrete one does

### Requirement: A TypeScript target may hold the React layer

An entry that sets `react-layer = true` SHALL get the folder `rp_react/`, the generic React layer, in
the folder that receives its `rp_client.ts`, the same on every run, the same for every model but
for the path its modules import `rp_service` by, and not exported from `index.ts`. The key SHALL be
refused, before any step runs, on an entry without `typescript-client`. Without the key nothing a
target writes SHALL change. The module name `rp_react` SHALL be reserved.

#### Scenario: the toy asks for the layer
- **GIVEN** the toy's domain entry with `typescript-client = true` and `react-layer = true`
- **WHEN** `rp-generate` runs twice
- **THEN** its folder holds the same `rp_react/` both times, beside `rp_client.ts`, and `index.ts`
  does not name it

#### Scenario: the layer without the client
- **GIVEN** an entry with `react-layer = true` and no `typescript-client`
- **WHEN** `rp-generate` runs
- **THEN** it fails before writing anything, naming the entry and `typescript-client`

#### Scenario: the layer follows the client's folder
- **GIVEN** an entry with `typescript = "web/src/domain/generated"`,
  `typescript-client = "web/src/adapters/api/generated"` and `react-layer = true`
- **WHEN** `rp-generate` runs
- **THEN** `rp_react/` is in `web/src/adapters/api/generated`, its modules import `"../rp_client"`
  as before and `"../../../../domain/generated/rp_service"` in place of `"../rp_service"`

### Requirement: A reference names its target class in the shapes

The SHACL step SHALL mark each property shape of a slot that refers to another aggregate with a
non-validating hint naming the class of its range, and SHALL NOT add it to an owned part or a
literal slot. It SHALL also give the read-only hint to every internal slot and, on a class that
follows a workflow, to its state and assignee slots. Validation SHALL be unchanged.

#### Scenario: the sequel of a book
- **WHEN** the toy's shapes are generated
- **THEN** the property shape of a book's sequel names the book class as its reference target, and
  the property shapes of its label and its chapters name none

#### Scenario: a class under a workflow
- **WHEN** the toy's shapes are generated
- **THEN** the property shapes of a book's workflow state and assignees carry the read-only hint,
  as do those of every internal slot

#### Scenario: validation is unchanged
- **GIVEN** a book whose sequel is a book stored as another aggregate
- **WHEN** it is written
- **THEN** it validates as it did before the hint

### Requirement: A declared extension of a toolkit class is checked

`rp-generate` SHALL fail, naming the class and the rule, when a class with `rp_extends` names a
class outside the toolkit's metamodel, names a toolkit class without `rp_extensible: true`, does not
have it as its `is_a`, has another class IRI, has a required own slot, a `slot_usage` on an
inherited slot, mixins, a path or is abstract, has an own slot whose IRI is one of the toolkit
class's slot IRIs, or shares its toolkit class with another extension; and when a class that is an
`is_a` of an extensible toolkit class with its IRI carries no `rp_extends`.

#### Scenario: a valid extension
- **GIVEN** a schema whose class extends `Comment` with the IRI `oa:Annotation` and an optional slot
- **WHEN** the developer generates
- **THEN** generation succeeds and the class is generated in the schema's package as a subclass of
  the toolkit's `Comment`

#### Scenario: an extension the generator refuses
- **GIVEN** a schema whose extension of `Comment` <breaks>
- **WHEN** the developer generates
- **THEN** generation fails, naming the class and rule <rule>

  | breaks | rule |
  |---|---|
  | has its own class IRI | E4 |
  | has a required slot | E5 |
  | reuses the IRI `oa:bodyValue` | E6 |
  | is the second extension of `Comment` | E7 |

### Requirement: A comment class is served by the comment routes only

`rp-generate` SHALL fail, naming the class, rule E9 and `rp_extends`, when a class below the
toolkit's `Comment`, by `is_a` or a mixin and at any depth, has no `rp_extends` and is served at a
path, its own or an ancestor's. A class below `Comment` that no path serves, one of the application
database included, SHALL be accepted.

#### Scenario: a comment class at a path of its own
- **GIVEN** a schema with a class below `Comment` that has a path and no `rp_extends`
- **WHEN** the developer generates, or checks with `--check`
- **THEN** the run ends with an error that names the class, rule E9 and `rp_extends`

### Requirement: A served class holds no comment in its body

`rp-generate` SHALL fail, naming the holder, the slot, the comment class and rule E10, when a class
the tenant's routes serve, the tenant's root included, or `Comment` or its extension holds the
toolkit's `Comment` or a class below it in an owned slot, itself or in a part at any depth. A slot
that is not owned, which only refers to a comment, and a class of the application database SHALL be
accepted.

#### Scenario: a served class that holds a comment
- **GIVEN** a schema with a served class whose owned slot ranges over a class below `Comment`
- **WHEN** the developer generates, or checks with `--check`
- **THEN** the run ends with an error that names the holder, the slot, the comment class and rule E10

#### Scenario: a comment class that holds a comment
- **GIVEN** a schema where `Comment` or its extension, itself or in a part, has an owned slot that
  ranges over a comment class
- **WHEN** the developer generates, or checks with `--check`
- **THEN** the run ends with an error that names the holder, the slot, the comment class and rule E10,
  and says to refer to the other comment or to post it as a comment of its own

#### Scenario: a slot that refers to a comment
- **GIVEN** a schema with a served class whose slot ranges over `Comment` and is not owned
- **WHEN** the developer generates, and a reader reads an aggregate of the class
- **THEN** generation succeeds and the slot's value is the comment's IRI

### Requirement: An extension's shape stands in for its toolkit class's

In a schema with a declared extension, the generated shapes SHALL hold one closed node shape for the
shared class IRI, the extension's, with the inherited and own properties; a schema without an
extension SHALL produce the same shapes as before.

#### Scenario: one shape for the annotation
- **GIVEN** a schema extending `Comment` with a severity
- **WHEN** the shapes are generated
- **THEN** exactly one node shape targets `oa:Annotation`, and a comment with a severity conforms

### Requirement: The reference lists the W3C mappings

The generated reference SHALL list, for each class and slot that has any, its `exact_mappings`,
`close_mappings`, `broad_mappings`, `narrow_mappings` and `related_mappings`, in that order, and
SHALL add nothing for one that has none.

#### Scenario: the stored file
- **WHEN** the reference page of `StoredFile` is generated
- **THEN** it lists `close: ldp:NonRDFSource` and `close: dcat:Distribution`

### Requirement: A file class names the slots its fill hook fills

The annotation `rp_derived` MAY also sit on a file class (a served root that is or derives from
`StoredFile`, a class of its family or an `is_a` ancestor of one), the one exception to the
placement rule of "A class names the slots its writes derive"; its other rules hold. The slots are
the class's filled slots: its component SHALL declare each read-only, and it SHALL get no write
form. A service-written root that is no file class SHALL still be refused.

#### Scenario: on a file class
- **GIVEN** a schema whose file class `Scan` carries `rp_derived: label`
- **WHEN** `rp-generate` runs
- **THEN** it reports no problem for the annotation, the component `Scan` declares `label` read-only, and the property shape of `label` carries the read-only hint

#### Scenario: the file key cannot be filled
- **GIVEN** a schema whose file class carries `rp_derived: file_key`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a problem naming the class and the value

#### Scenario: a client-written class keeps its component
- **GIVEN** a schema whose client-written `Book` carries `rp_derived: label`
- **WHEN** `rp-generate` runs
- **THEN** the component `Book` does not declare `label` read-only
