## MODIFIED Requirements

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

