## ADDED Requirements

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
