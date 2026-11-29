## MODIFIED Requirements

### Requirement: Deleting a whole deletes its dependent parts

Removing an aggregate SHALL remove, in the same update request, every dependent part that points at
it, transitively, each with its loaded graphs, registry entries and dependent records, all or
nothing, whatever path removes it (session, transaction, unit of work). The parts SHALL be counted
before anything is written, each aggregate once: when the transaction's roots and the parts exceed
`max_roots`, it SHALL raise `CommitTooLarge` whose message gives the limit and not the number of
parts. A part added or replaced in the same transaction as the removal of its whole, whether the
caller removes that whole or the cascade reaches it, SHALL raise `Conflict` naming both, nothing
sent; the checks a commit makes of its own links to removed roots SHALL include the cascaded ones.
A part written, changed or removed after the parts were read and before the removal is applied
SHALL make the removal a `Conflict` naming the whole; a caller retries it. A part of a class annotated `rp_on_referenced_delete: refuse`
that an aggregate outside the cascade refers to SHALL refuse the whole removal with `InUse`; the
pointers of the cascade's own parts SHALL NOT count. The commit SHALL record one activity with one
invalidation per removed aggregate. An error SHALL name a cascaded part only when the caller may
read it. A unit of work committed in batches SHALL cascade each batch within its own limit, as one
transaction: a batch that fails SHALL raise its own error, its message saying how many batches were
committed before it, and SHALL leave the earlier batches committed.

#### Scenario: a whole with parts on two levels
- **GIVEN** audit A1 with results R1 and R2, R1 with finding F1 and a loaded graph L1
- **WHEN** A1 is removed
- **THEN** A1, R1, R2, F1 and L1 are gone, in one request, and one `Remove` activity holds four
  invalidations

#### Scenario: above the limit
- **GIVEN** `max_roots` 3 and audit A1 with three results
- **WHEN** A1 is removed
- **THEN** `CommitTooLarge` gives the limit 3 and nothing is removed

#### Scenario: a refusing part referred to from outside
- **GIVEN** finding F1 of A1, `AuditFinding` annotated `refuse`, and audit A2 citing F1
- **WHEN** A1 is removed
- **THEN** `InUse` is raised and A1, its results and F1 remain

#### Scenario: a part written during the delete
- **GIVEN** the removal of A1 has read its parts
- **WHEN** another session adds R3 of A1 before the removal is applied
- **THEN** the removal is a `Conflict` naming A1 and nothing is removed

#### Scenario: a unit of work that removes a whole and one of its parts
- **GIVEN** `max_roots` 4
- **WHEN** a unit of work removes A1 and R2 and commits
- **THEN** A1, R1, R2 and F1 are removed once each, and the commit is not too large

#### Scenario: a part added under a whole the cascade reaches
- **WHEN** a transaction removes A1 and adds finding F9 of R1
- **THEN** `Conflict` names F9 and R1, and nothing is sent

#### Scenario: a link to a part the cascade removes
- **GIVEN** `AuditFinding` annotated `refuse`
- **WHEN** a transaction removes A1 and adds audit A2 citing F1
- **THEN** `InUse` is raised and nothing is sent

#### Scenario: a later batch whose cascade is too large
- **GIVEN** `max_roots` 2, audits A1 and A2 without results, and audit A3 with results R1 and R2
- **WHEN** a unit of work removes A1, A2 and A3 and commits in batches
- **THEN** `CommitTooLarge` gives the limit 2 and says 1 of 2 batches was committed before it
- **AND** A1 and A2 are removed, and A3, R1 and R2 remain

#### Scenario: a part written in a batch after its whole's batch
- **GIVEN** `max_roots` 1 and audit A1
- **WHEN** a unit of work removes A1, then adds result R3 of A1, and commits in batches
- **THEN** `NotFound` names A1 and says 1 of 2 batches was committed before it
- **AND** A1 is removed and R3 is not stored
