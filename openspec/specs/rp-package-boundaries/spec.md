# rp-package-boundaries Specification

## Purpose
The shape of the package: no dependency on a consumer, layers that import downward only, a public API for consumers, and declared types.

## Requirements

### Requirement: The toolkit depends on no consumer

The `rdf_persistence` package SHALL NOT import any consumer package, and its code, tests and
architecture pages SHALL NOT use consumer terms; the background study is exempt.

#### Scenario: a consumer term in code
- **WHEN** a module under `rdf_persistence/` contains "Mapping Workbench"
- **THEN** `make check-quality` fails and names the file

#### Scenario: a consumer term in an architecture page
- **WHEN** a page under `docs/modules/ROOT/pages/architecture/` contains "Mapping Workbench"
- **THEN** `make check-docs` fails and names the page

#### Scenario: tested alone
- **WHEN** CI runs this repository's tests with no consumer installed
- **THEN** all of them pass

### Requirement: Layers import downward only

The package SHALL be divided into themes (`rdf_persistence/<theme>/`), each holding only the layers
it needs. Inside a theme and across themes, the layers SHALL import as
`entrypoints > services > adapters > domain`: entrypoints from services and domain, services from
adapters and domain, adapters from domain, domain from no other layer of any theme. Only services
SHALL import adapters: no adapter SHALL import a service or an entrypoint, and no entrypoint SHALL
import an adapter module directly, except a generated technical model of an adapters layer
(`<theme>.adapters.generated`), which is data, not an adapter, and the telemetry module
(`rdf_persistence.core.adapters.telemetry`), which services, adapters and entrypoints log through
(a domain module imports neither). An entrypoint MAY
reach an adapter through a service it imports. `testkit` MAY import any layer. The
generator is a sibling package outside the layers and MAY import any of them. A generated
technical model SHALL sit in the `generated/` package of the highest layer that every user of it
may import, in the lowest theme that uses it, so the layers order it like any other module of that
layer, and no module of a domain layer SHALL import a technical model. No module of a theme SHALL
sit outside its layers.

#### Scenario: an adapter imports a service
- **WHEN** a module in `rdf_persistence/files/adapters/` imports from `rdf_persistence/core/services/`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: an adapter imports an entrypoint
- **WHEN** a module in `rdf_persistence/access/adapters/` imports from `rdf_persistence/api/entrypoints/`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: a service imports an adapter
- **WHEN** a module in `rdf_persistence/persistence/services/` imports from `rdf_persistence/persistence/adapters/`
- **THEN** `make check-architecture` passes

#### Scenario: a service imports a wire model
- **WHEN** a module in `rdf_persistence/tenancy/services/` imports from `rdf_persistence.access.adapters.generated`
- **THEN** `make check-architecture` passes: services sit above adapters

#### Scenario: an entrypoint imports an adapter
- **WHEN** a module in `rdf_persistence/api/entrypoints/` imports from `rdf_persistence.access.adapters.jwks`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: an entrypoint imports a technical model of an adapters layer
- **WHEN** a module in `rdf_persistence/api/entrypoints/` imports from `rdf_persistence.access.adapters.generated`
- **THEN** `make check-architecture` passes

#### Scenario: an entrypoint reaches an adapter through a service
- **GIVEN** a module in `rdf_persistence/access/services/` that imports from `rdf_persistence/access/adapters/`
- **WHEN** a module in `rdf_persistence/api/entrypoints/` imports that service
- **THEN** `make check-architecture` passes

#### Scenario: an entrypoint logs through telemetry
- **WHEN** a module in `rdf_persistence/api/entrypoints/` imports `log_extra` from `rdf_persistence.core.adapters.telemetry`
- **THEN** `make check-architecture` passes, and importing any other module of `rdf_persistence/core/adapters/` fails naming both modules

#### Scenario: a technical model used by a service and an adapter
- **GIVEN** a generated technical model that a service and an adapter of the `core` theme both import
- **WHEN** it is generated into `rdf_persistence/core/services/generated/`
- **THEN** `make check-architecture` fails and names the adapter and the model's module; generated
  into `rdf_persistence/core/adapters/generated/`, the highest layer both may import, it passes

#### Scenario: a domain module imports a technical model
- **WHEN** a module of `rdf_persistence/iris/domain/` imports `ServiceSettings` from `rdf_persistence.iris.services.generated`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: a domain module imports a service of another theme
- **WHEN** a module in `rdf_persistence/iris/domain/` imports from `rdf_persistence/core/services/`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: a module outside the layers
- **WHEN** a module `rdf_persistence/tenancy/helpers.py` is added
- **THEN** `make check-architecture` fails and names it

### Requirement: Consumers use the public API only

Every name a consumer needs SHALL be exported from the top-level `rdf_persistence` package for the
library, from `rdf_persistence.api` for the service kit, and from `rdf_persistence.testkit` for
tests (`rdf_persistence_generation.testkit` for the tests of generated code); the public API page
SHALL list them.

#### Scenario: a name used by the toy library
- **WHEN** the toy library's end-to-end test imports anything from `rdf_persistence`
- **THEN** `testkit.assert_public_imports` finds only names of the library face, of the service
  face or of `rdf_persistence.testkit`

### Requirement: The package declares its types

The built wheel SHALL contain `rdf_persistence/py.typed` and `rdf_persistence_generation/py.typed`
(PEP 561), so a consumer's type checker analyses the toolkit's and the generator's annotations
without configuration.

#### Scenario: a typed consumer
- **GIVEN** a project that depends on rdf-persistence and has no mypy override for it
- **WHEN** mypy checks a module that imports `rdf_persistence` and `rdf_persistence.testkit`
- **THEN** it reports no `import-untyped` error, and a wrong argument type to a toolkit function is
  reported

#### Scenario: one wheel, two packages
- **WHEN** the wheel is built
- **THEN** it contains both packages, each with its `py.typed`, and the generator's model and
  templates

### Requirement: The library never imports the generator

The `rdf_persistence` package, its testkit included, SHALL NOT import the
`rdf_persistence_generation` package; the generator MAY import the library. The only exceptions
SHALL be the deprecation shims of the moved testkit modules, each named in the import contract,
for one minor release.

#### Scenario: a library module imports the generator
- **WHEN** a module under `rdf_persistence/` imports from `rdf_persistence_generation`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: a library test imports the generator
- **WHEN** a test outside `tests/generator/` imports `rdf_persistence_generation` and is not one of
  the named tests that use the generator as a tool on the library's own schemas
- **THEN** the unit tests fail and name the file

### Requirement: Themes import in one order

The themes SHALL import only themes below them, in the order `core`; `iris`, `schema`;
`provenance`; `files`; `persistence`; `access`, `migrations`; `tenancy`; `discussion`;
`prefixes`, `reference_collections`, `workflow`; `collaboration`, `events`;
`messaging`; `api`, where themes named together import neither the other.

#### Scenario: a theme imports one above it
- **WHEN** a module of `rdf_persistence/collaboration/` imports from `rdf_persistence/messaging/`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: two themes of one rank
- **WHEN** a module of `rdf_persistence/events/` imports from `rdf_persistence/collaboration/`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: files above provenance
- **WHEN** a module of `rdf_persistence/files/domain/` imports from `rdf_persistence/provenance/domain/`
- **THEN** `make check-architecture` passes, and the reverse import fails naming both modules

#### Scenario: one feature imports another beside it
- **WHEN** a module of `rdf_persistence/prefixes/` imports from `rdf_persistence/workflow/`
- **THEN** `make check-architecture` fails and names both modules

### Requirement: The public names survive the move, the old deep paths do not

Every name exported from `rdf_persistence` SHALL stay the same object through the move, except
`mint_aggregate_iri`, which SHALL be removed. The old deep paths `rdf_persistence.domain.base` and
`rdf_persistence.adapters.fuseki` SHALL be removed in the release that moves the themes, with no
deprecation period (D-26); a consumer's generated code SHALL import `RpModel` from
`rdf_persistence`, and its freshness check SHALL ask it to regenerate once.

#### Scenario: a consumer's generated code before it regenerates
- **GIVEN** a consumer module with `from rdf_persistence.domain.base import RpModel`
- **WHEN** it is imported in the release that moves the themes
- **THEN** it fails with `ModuleNotFoundError`, and the consumer's freshness check names its generated code as stale

#### Scenario: the public names
- **WHEN** a consumer imports `FusekiStore` and `Tenancy` from `rdf_persistence`, and `ServiceKit`
  from `rdf_persistence.api`
- **THEN** it gets the same classes as before the move, with no warning

### Requirement: The domain layer may import a value module

A domain module SHALL be allowed to import a module annotated `module_kind: value`, which is a
domain-layer module; it SHALL still not import a technical or an access module, directly or through
a value module.

#### Scenario: a domain function returns a generated value
- **GIVEN** a domain module that imports a value module
- **WHEN** the boundary check runs
- **THEN** it reports no problem

### Requirement: A session's concerns live in their own modules behind one face

`rdf_persistence/persistence/services/session.py` SHALL hold the session's face only: `Session`.
`open_session` SHALL live in `session_open.py`, which sits above the face and builds a `Session`.
Each concern of a session (the triples a graph stores, the request a commit sends, the shared
scope, the write-guard port, the reads of aggregates, the relay outbox, the loaded graphs, the
transaction, its ledger, its request and its refusals) SHALL live in a module of its own of at most
300 lines, and no such module SHALL import the face but for a type hint under `TYPE_CHECKING`. The
public members of `Session` and `Transaction` and the parameters of `open_session` SHALL be those of
the recorded face; the outbox is read through `Session.outbox`. `Session` and `open_session` SHALL
stay root names of `rdf_persistence`.

#### Scenario: the face keeps its members
- **GIVEN** the recorded names and signatures of the public members of `Session` and `Transaction` and of `open_session`
- **WHEN** the face test runs
- **THEN** every recorded member is there with its recorded signature, and there is no public member beside them

#### Scenario: a part imports the face
- **WHEN** a module of the session's parts imports `rdf_persistence.persistence.services.session` outside `TYPE_CHECKING`
- **THEN** the developer checks fail and name the module and line: `make check-architecture` for a part whose edge is not one of the named type-hint exceptions, and the session scope test for any part, those included

#### Scenario: the root names do not move
- **WHEN** a consumer imports `Session` and `open_session` from `rdf_persistence`
- **THEN** it gets the objects defined in `session.py` and `session_open.py`, with no warning

### Requirement: The generator imports the library only across its interface

The `rdf_persistence_generation` package SHALL import from `rdf_persistence` only: generated
models, their base and exceptions; the reading modules, loaders and (from its `testkit/` only)
conformance modules named in `library_interface.py`. Only the facade readers named there SHALL
import either face, `rdf_persistence` or `rdf_persistence.api`, and they SHALL use only names the
faces' `__all__` list. A unit test SHALL fail naming the file, line and module of any other
import at any depth, a module the interface names that does not exist, and a facade reader's
name neither `__all__` lists.

#### Scenario: an import outside the interface
- **GIVEN** a generator check module that imports `rdf_persistence.persistence.services.session`
  inside a function
- **WHEN** the unit tests run
- **THEN** the boundary test fails naming the file, the line and
  `rdf_persistence.persistence.services.session`

#### Scenario: the conformance testkit
- **GIVEN** `rdf_persistence_generation/testkit/conformance.py` importing the server's document
  reader named in the interface's testkit list
- **WHEN** the unit tests run
- **THEN** the boundary test passes, and the same import from `rdf_persistence_generation/checks/`
  fails

#### Scenario: a renamed library module
- **GIVEN** the interface names `rdf_persistence.schema.services.vocabulary` and the module is
  renamed
- **WHEN** the unit tests run
- **THEN** the boundary test fails naming the missing module

#### Scenario: a facade reader reads the service face
- **GIVEN** `rdf_persistence_generation/technical_checks.py`, a facade reader, imports
  `rdf_persistence.api` and reads its `__all__`
- **WHEN** the unit tests run
- **THEN** the boundary test passes, and the same import from any other generator module fails

### Requirement: The API kit's concerns live in their own modules behind their faces

`Documents`, `ServiceKit`, `DocumentApi`, `build_router` and `install_openapi` SHALL each be a face
whose public members, signatures and docstrings a consumer or test uses, with each concern of
their bodies in a module of at most 300 lines; `ServiceKit` SHALL stay defined in
`rdf_persistence.api.entrypoints.kit`, `limited_body` in `rdf_persistence.api.entrypoints.router`.
A part of the kit SHALL read only the kit's public attributes and SHALL import the kit's module
only for type checking. A module serving a family of collaboration, file or tenant-dump routes
SHALL reach the library only through `ServiceKit` and `rdf_persistence.api.services`.
`make check-architecture` and the module size guard SHALL hold these.

#### Scenario: a kit part reads a private attribute
- **GIVEN** a part of the kit that reads `kit._tenancy`
- **WHEN** the parts test runs
- **THEN** it fails naming the module and the line

#### Scenario: a route module reaches a library service
- **GIVEN** a route module of the comments family that imports `rdf_persistence.persistence.services`
- **WHEN** `make check-architecture` runs
- **THEN** it fails naming the import

#### Scenario: the split leaves the REST contract unchanged
- **GIVEN** the toy service's OpenAPI document taken before the split
- **WHEN** the split of `Documents`, `ServiceKit`, the router and the OpenAPI builder is complete
- **THEN** the document is equal to the one taken before, but the two sentences that state the inner checks

### Requirement: A split of the generator leaves its generated files unchanged

A change that only splits modules of `rdf_persistence_generation/` SHALL leave every file
the generator writes byte for byte as it was. Only the `inputs` entries of the `rp-manifest.json`
files MAY change, since every module of the generator is an input.

#### Scenario: a split is regenerated
- **GIVEN** a stage of `generator-layers` merged into a worktree, and `make generate` run there
- **WHEN** `git diff` is read
- **THEN** it shows no change to any file but the `rp-manifest.json` files, and in them only the
  `inputs` entries

#### Scenario: the size guard after the last stage
- **WHEN** the size check runs after the last stage of `generator-layers`
- **THEN** no module of `rdf_persistence_generation/` is listed with a ceiling

### Requirement: A theme module's concerns live in parts behind its face

A module of `rdf_persistence/` that held several concerns and was split by `split-the-themes`
SHALL keep, at its old path, its face: the public classes and functions other code imports from
it, each public member of a class keeping its name and signature. Each concern it held SHALL live
in a part, a module of at most 300 lines beside the face, and the face itself SHALL hold at most
300 lines. A part SHALL be a class built with what it uses, never with its face, or a module of
functions over one concept; a face SHALL compose its parts, not inherit from them. No part SHALL
import its face but for a type hint under `TYPE_CHECKING`. A name moved to a part SHALL be
imported from the part; the face SHALL NOT re-export it, but a test-control tool's face SHALL keep
every name of its `__all__`. The root names of
`rdf_persistence` SHALL stay the same objects, but for `Tenancy`'s constructor (`rp-tenancy`).

#### Scenario: a face keeps its members
- **GIVEN** the names, kinds and parameters of the public members of a face, recorded before its split
- **WHEN** its face test runs after the split
- **THEN** every recorded member is there with its recorded parameters

#### Scenario: a face does not list a moved name
- **GIVEN** a name moved from a face to a part, and a face module that defines `__all__`
- **WHEN** the face test reads that `__all__`
- **THEN** the moved name is not in it, but in the two test-control tool faces, and the CHANGELOG names the name's new module; for a face with no `__all__`, review and the importer lists hold the rule

#### Scenario: a tool face keeps its public names
- **GIVEN** the `__all__` of the `selection_data` and `changed_tests` tools, recorded before the split
- **WHEN** a consumer imports each recorded name from the tool's module after the split
- **THEN** every import succeeds

#### Scenario: a part imports its face
- **WHEN** a part imports its face's module outside `TYPE_CHECKING`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: the size guard after the split
- **WHEN** the size check runs after the last stage of `split-the-themes`
- **THEN** no module of the tenancy, migrations, iris, schema, core, access, collaboration, messaging or testkit themes, nor of the test-control distribution, is listed with a ceiling

### Requirement: The service kit has its own face

A name defined under `rdf_persistence/api/` that a consumer uses SHALL be a name of
`rdf_persistence.api` and SHALL NOT be a name of `rdf_persistence`. Each face SHALL declare its
names once, and its lazy map, its `__all__` and its type-checking imports SHALL agree with that
declaration. Importing `rdf_persistence` SHALL NOT load the HTTP framework. No module of
`rdf_persistence/testkit/` SHALL import a module of `rdf_persistence.api`.

#### Scenario: a service name at the root
- **WHEN** a consumer reads `rdf_persistence.install_service`
- **THEN** it raises `AttributeError`, and `rdf_persistence.api.install_service` is the function

#### Scenario: the library alone
- **WHEN** `rdf_persistence` is imported in a fresh process
- **THEN** `fastapi` is not in `sys.modules`

#### Scenario: the testkit and the api
- **WHEN** the architecture check scans `rdf_persistence/testkit/`
- **THEN** it finds no import of `rdf_persistence.api`

### Requirement: An oversized service module lives in parts behind its face

A module that `oversized-modules` split SHALL keep its face at its old path, each public member
keeping its name and signature, and each concern it held SHALL live in a part of at most 300 lines.
A face SHALL compose its parts and no part SHALL import its face outside `TYPE_CHECKING`. A moved
name SHALL be imported from its part, never re-exported. The face SHALL hold at most 300 lines; a
face kept longer SHALL be listed in the size guard at its measured count, with the reason.

#### Scenario: a face keeps its members
- **GIVEN** the names, kinds and parameters of the public members of a face, recorded before its split
- **WHEN** its face test runs after the split
- **THEN** every recorded member is there with its recorded parameters

#### Scenario: a moved name is not re-exported
- **GIVEN** `open_session` moved from `session.py` to `session_open.py`
- **WHEN** a test imports `open_session` from `rdf_persistence.persistence.services.session`
- **THEN** the import fails, and the root name `rdf_persistence.open_session` is the same object as before

#### Scenario: the outbox is read through its part
- **GIVEN** a `Session` after stage 3
- **WHEN** a caller reads `session.outbox.pending_activities()`
- **THEN** it answers as `Session.pending_activities()` did, and `Session` has no `pending_activities` attribute

#### Scenario: a part imports its face
- **WHEN** a part imports its face's module outside `TYPE_CHECKING`
- **THEN** `make check-architecture` fails and names both modules

#### Scenario: a problem answer keeps its bytes
- **GIVEN** the slug, title and status of each of the 19 problem kinds, recorded before the split
- **WHEN** the face test runs after `problem_kinds` is split from `problems`
- **THEN** every kind answers with the recorded slug, title and status

#### Scenario: the size guard after the last stage
- **WHEN** the size check runs after the last stage of `oversized-modules`
- **THEN** `problems.py`, `kit_wiring.py`, `documents.py`, and `aggregates.py` are not listed with a ceiling, and `session.py` and `kit.py` are each listed at their measured count with the reason beside it

### Requirement: Each collaboration feature has a theme of its own

Comments, workflow with assignment, reference collections and the prefix registry SHALL live in the
themes `discussion`, `workflow`, `reference_collections` and `prefixes`, with their models;
`collaboration` SHALL hold only what composes them. A moved module or class SHALL NOT be importable
at its old path, and a rule that bars route modules from `collaboration` services SHALL bar theirs.

#### Scenario: a feature module's old path
- **WHEN** a consumer imports `rdf_persistence.collaboration.services.prefixes`
- **THEN** it fails with `ModuleNotFoundError`, and `rdf_persistence.prefixes.services.prefixes`
  holds the class

#### Scenario: a route module reaches a feature's services
- **WHEN** a toolkit route module imports from `rdf_persistence/workflow/services/`
- **THEN** `make check-architecture` fails and names both modules
