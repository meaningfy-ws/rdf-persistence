## ADDED Requirements

### Requirement: A test prohibits one aggregate for one principal

The testkit SHALL export `prohibit(kit, tenant, principal, target, action=Action.READ)`, which adds
to the tenant's access record one Prohibition of `action` for `principal` on `target` (an aggregate
of the tenant, or the tenant itself), keeping every grant and prohibition of the record, through
`kit.set_grants`, and answers the record's version. The Prohibition SHALL be one the access check
applies to `target`. A `target` that is neither the tenant nor one of its aggregates SHALL be
refused with `ValueError` and nothing written; a Prohibition already in the record SHALL NOT be
added again. It SHALL work over the testkit's fakes and over real stores alike.

#### Scenario: one of two collections hidden
- **GIVEN** a member who may read tenant T, and a file of T held by collections C1 and C2
- **WHEN** a test prohibits the member from reading C2, and the member's collaboration reads the collections of the file
- **THEN** it gets C1, with a hidden count of 1

#### Scenario: the members of the hidden collection
- **GIVEN** the member prohibited from reading C2
- **WHEN** the member's collaboration reads the members of C2
- **THEN** it raises `Forbidden`

#### Scenario: grants kept
- **GIVEN** a tenant whose access record grants three principals a role and prohibits one aggregate already
- **WHEN** a test prohibits another aggregate for one of them
- **THEN** the record holds the three grants and both prohibitions

#### Scenario: a target outside the tenant
- **GIVEN** an aggregate IRI of tenant U
- **WHEN** a test prohibits it on tenant T
- **THEN** it raises `ValueError` and T's access record is unchanged
