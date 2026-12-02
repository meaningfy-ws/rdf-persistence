## ADDED Requirements

### Requirement: The testkit's reader answers whether a hidden aggregate refers to the root

`FakeAggregateReader` SHALL take an optional keyword `root`, the IRI of the root the rule under test
guards, and SHALL answer `any_hidden_referrer(cls, slot)` as the real reader does: `True` when a
seeded model of `cls` or of a class derived from it that is in `unreadable` holds `root` as a value
of `slot`, else `False`, with the real reader's refusals in its order. Without `root` the call SHALL
raise `RuntimeError`. It SHALL record the call in `calls`. Its `find` SHALL match models of `cls`
and of classes derived from it, as the real reader does. `rdf_persistence.testkit.reader_conformance`
SHALL hold `ROOT_CASES`, each taking a factory of readers bound to a root, run against the fake and
the real reader when the `Seeded` given names `referred` (held by the unreadable seeded aggregate on
`iri_slot`) and the derived-class fields they need; a case whose fields are absent SHALL be skipped,
so a `Seeded` without them keeps running the existing cases.

#### Scenario: a rule under unit test refuses for a hidden referrer
- **GIVEN** a `FakeAggregateReader` bound to shelf `s1`, seeded with a book on `s1` listed as unreadable
- **WHEN** a rule for `Shelf` runs on it
- **THEN** `any_hidden_referrer(Book, "shelf")` answers `True` and the rule refuses

#### Scenario: the fake is not bound to a root
- **GIVEN** a `FakeAggregateReader` built without `root`
- **WHEN** a rule calls `any_hidden_referrer(Book, "shelf")`
- **THEN** it raises `RuntimeError`

#### Scenario: the fake finds a derived class
- **GIVEN** a `FakeAggregateReader` seeded with a `Magazine` and a `SpecialIssue` both labelled "Wired"
- **WHEN** a rule calls `find(Magazine, label="Wired")`
- **THEN** it receives both IRIs, sorted, as the real reader does

#### Scenario: the fake and the real reader agree on hidden referrers
- **GIVEN** the reader conformance cases and a `Seeded` that names a `referred` root
- **WHEN** they run against the fake and against the real reader over the same seeded aggregates
- **THEN** every case passes on both
