## ADDED Requirements

### Requirement: A dependent's reference slot may go with the root it names

The metamodel's `RpAnnotation` SHALL declare `rp_delete_with_referenced`, a slot annotation whose
value is `true` or `false`. It SHALL be allowed only on a single- or multivalued reference slot,
ranging over served aggregate roots, of the class that names `rp_dependent_on`, and not on its
pointer slot (DEC-3); the class's subclasses SHALL inherit the mark, and a subclass whose mark
differs SHALL be refused. `rp-generate` SHALL fail on any other use, naming the class and the slot.
The runtime SHALL read the mark into the class's link of dependence.

#### Scenario: a marked reference
- **GIVEN** `AuditResult` annotated `rp_dependent_on: of_audit` and its slot `checked_by`, ranging
  over the root `Auditor`, marked `rp_delete_with_referenced: true`
- **WHEN** the runtime reads the schema
- **THEN** the link of `AuditResult` lists the predicate of `checked_by` among its marked pointers

#### Scenario: a mark on a class that depends on nothing
- **GIVEN** a slot marked on a class without `rp_dependent_on`
- **WHEN** the schema is generated
- **THEN** generation fails naming the class and the slot

#### Scenario: a mark on a slot that is no reference
- **GIVEN** a marked slot that is owned, inlined, or ranges over a type or a class that is no
  served root
- **WHEN** the schema is generated
- **THEN** generation fails naming the slot and why

#### Scenario: a mark on the pointer slot
- **GIVEN** the pointer slot itself marked
- **WHEN** the schema is generated
- **THEN** generation fails naming the slot

#### Scenario: a subclass marks unlike its base
- **GIVEN** a subclass of the dependent class whose `slot_usage` marks a slot its base does not
- **WHEN** the schema is generated
- **THEN** generation fails naming the subclass, the slot and the base

#### Scenario: a value that is not a boolean
- **GIVEN** `rp_delete_with_referenced: maybe`
- **WHEN** the schema is generated
- **THEN** generation fails naming the annotation and its allowed values
