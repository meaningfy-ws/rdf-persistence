## ADDED Requirements

### Requirement: A marked dependent goes with the root it references

When a dependent class's reference slot carries `rp_delete_with_referenced: true` (DEC-1), a
delete of a root that slot names SHALL remove, in the same transaction and under the caller's
access, every dependent that names it, with its loaded graphs and its own dependent parts, before
the referrer guard judges the root (DEC-2). It SHALL do so whether or not the root's class carries
`rp_on_referenced_delete`. Each such dependent SHALL need the caller's right to delete it. Nothing
SHALL be removed when the delete is refused, and the refusal SHALL name only the referrers that do
not go with the root. A dependent that names the root through a marked slot and is written after
the delete read the dependents, or in the same commit, SHALL make the delete fail with `Conflict`.
A marked dependent is not one of the records a remove drops (`dependent_records`): it is an
aggregate removed with its version check, loaded graphs, dependent parts and delete rules.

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

#### Scenario: a root that does not refuse
- **GIVEN** a record that references B through a marked slot, and B's class without
  `rp_on_referenced_delete`
- **WHEN** B is deleted
- **THEN** the record is removed with B

#### Scenario: a record naming two roots
- **GIVEN** a record whose multivalued marked slot names B1 and B2
- **WHEN** B1 is deleted
- **THEN** the record is removed, and B2 remains

#### Scenario: a record written after the read
- **GIVEN** a record naming B through a marked slot, committed after the delete of B read B's
  records and before it is applied
- **WHEN** the delete of B is applied
- **THEN** it fails with `Conflict` naming B, and nothing is removed

#### Scenario: a record written in the same commit
- **WHEN** one transaction removes B and adds a record naming B through a marked slot
- **THEN** the commit is refused with `Conflict` naming the record and B, and nothing is sent
