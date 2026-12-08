## ADDED Requirements

### Requirement: A marked dependent goes with the root it references

When a dependent class's reference slot carries `rp_delete_with_referenced: true` (DEC-1), a
delete of a root that slot names SHALL remove, in the same transaction and under the caller's
access, every dependent that names it, before the referrer guard judges the root (DEC-2).

#### Scenario: the records go with B
- **GIVEN** a dependent record of A that references B through a marked slot, and B's class refuses
  a referenced delete
- **WHEN** B is deleted through the generic DELETE route
- **THEN** the record and its loaded graph are removed in the same transaction and B is deleted

#### Scenario: another referrer still refuses
- **GIVEN** B is also referenced by a root that is not marked to go with it
- **WHEN** B is deleted
- **THEN** the delete is refused naming only that root, and no record is removed

#### Scenario: a record the caller may not delete
- **GIVEN** the caller may not delete one of the marked records
- **WHEN** B is deleted
- **THEN** the delete is refused and nothing is removed
