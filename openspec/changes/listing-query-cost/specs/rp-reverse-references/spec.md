## ADDED Requirements

### Requirement: A refused removal is diagnosed in two reads

When a commit removes several roots of classes that refuse deletion while referenced, the
diagnosis SHALL ask the store two reads, whatever the number of removed roots: one that names the
removed roots still referred to from outside the removed set, and one that reads the referrers of
the first of them in IRI order. The `InUse` it raises SHALL be the one raised before: every
still-referenced root, and the referrers and counts of the first.

#### Scenario: three refused roots
- **GIVEN** `Author` annotated `refuse`, authors A1, A2 and A3, and a `Book` referring to all three
- **WHEN** one transaction removes A1, A2 and A3
- **THEN** the diagnosis asks the store exactly two reads, and `InUse` names A1, A2 and A3, with
  the referrers and counts of A1
