## ADDED Requirements

<!-- Stage 2. Written for DEC-4 option 1 (proposed, owner to confirm). Task 2.2 rewrites it to the
     option confirmed: 1b states that the context has no default for it; 2 that a warning is
     logged; 3 removes this delta. -->

### Requirement: A write guard's context checks what it is given

A transaction SHALL hand each write guard a context whose `rely_on` and `rely_on_absent` add
guards to the transaction's commit. A context built outside a transaction SHALL NOT accept an
absence guard it cannot check: calling its default `rely_on_absent` SHALL raise a programming
error that says the context checks no absence guard, and SHALL NOT return as if the guard held.
A context built outside a transaction SHALL always be given its own `rely_on`.

#### Scenario: a context built by hand refuses an absence guard
- **GIVEN** a write guard context built outside a transaction, without `rely_on_absent`
- **WHEN** a guard calls its `rely_on_absent`
- **THEN** a programming error is raised that says the context checks no absence guard

#### Scenario: a transaction's context takes an absence guard
- **GIVEN** a transaction collecting a change
- **WHEN** a guard calls `rely_on_absent` on the context the transaction handed it
- **THEN** nothing is raised, and the commit fails with a conflict if a graph the transaction does not write then matches
