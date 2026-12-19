## MODIFIED Requirements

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
