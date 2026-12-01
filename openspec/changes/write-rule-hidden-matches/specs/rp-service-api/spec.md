## ADDED Requirements

### Requirement: A consumer rule learns that a hidden aggregate refers to the root it guards

The reader an aggregate validator, a delete validator or a write transformer receives SHALL answer,
through `any_hidden_referrer(cls, slot)`, whether at least one aggregate of the root class `cls` or
of a class derived from it, in the write's tenant, that the writer may not read, states the IRI of
the root the reader guards (the root being written, or being removed) as a value of its own slot
`slot`. It SHALL take no value from the rule, and SHALL answer only `True` or `False`: no IRI, no
number. It SHALL answer `False` when the write has no caller (every aggregate is readable). It SHALL
read the store as committed and record no version or absence guard. For an aggregate validator and
a delete validator it SHALL leave out a root the transaction removed earlier, and SHALL judge a root
the transaction added or replaced earlier as the store holds it; for a write transformer it SHALL
judge every aggregate as the store holds it. A
dotted slot SHALL raise `BadQuery`, and a slot whose type does not take an IRI as text SHALL raise
`BadQuery` naming the slot and the class, each before any query; a `cls` that is no aggregate root
with a path SHALL raise `ValueError`, and a slot the class does not have SHALL raise `BadQuery`, as
`find` does. `find`'s answers SHALL NOT change.

#### Scenario: a hidden aggregate refers to the root
- **GIVEN** a stored `Book` the writer may not read, standing on shelf `s1`, and a rule for `Shelf` that refuses when `reader.find(Book, shelf=new.id)` is not empty or `reader.any_hidden_referrer(Book, "shelf")` is true
- **WHEN** the writer replaces shelf `s1`
- **THEN** the rule refuses and the shelf is unchanged

#### Scenario: only readable referrers
- **GIVEN** a stored `Book` the writer may read, standing on shelf `s1`, and no other book on it
- **WHEN** a rule for `Shelf` calls `reader.any_hidden_referrer(Book, "shelf")` during a replace of `s1`
- **THEN** it answers `False`, and `reader.find(Book, shelf=new.id)` answers that book

#### Scenario: a hidden referrer by another slot or of another class
- **GIVEN** a stored aggregate the writer may not read that refers to shelf `s1` through another slot than `shelf`, or that is not a `Book`
- **WHEN** a rule for `Shelf` calls `reader.any_hidden_referrer(Book, "shelf")` during a replace of `s1`
- **THEN** it answers `False`

#### Scenario: a hidden referrer of a derived class
- **GIVEN** a stored `SpecialIssue` (a `Magazine`) the writer may not read, whose `description` is the IRI of shelf `s1`
- **WHEN** a rule for `Shelf` calls `reader.any_hidden_referrer(Magazine, "description")` during a replace of `s1`
- **THEN** it answers `True`

#### Scenario: a referrer changed earlier in the same unit of work
- **GIVEN** a unit of work that replaces the readable book `b1`, either moving it onto shelf `s1` or renaming it while it stands on `s1`, then replaces `s1`
- **WHEN** the shelf's rule calls `reader.find(Book, shelf=new.id)` and `reader.any_hidden_referrer(Book, "shelf")`
- **THEN** neither reports `b1`: `find` leaves out a root the unit of work changed, and `b1` is not hidden

#### Scenario: a write with no caller
- **GIVEN** a stored `Book` standing on shelf `s1`, and a unit of work with no caller that replaces `s1`
- **WHEN** a rule for `Shelf` calls `reader.any_hidden_referrer(Book, "shelf")`
- **THEN** it answers `False`

#### Scenario: the hidden referrer was removed in the same transaction
- **GIVEN** a unit of work that removes the hidden `Book` standing on shelf `s1`, then replaces `s1`
- **WHEN** the shelf's rule calls `reader.any_hidden_referrer(Book, "shelf")`
- **THEN** it answers `False`

#### Scenario: a delete rule
- **GIVEN** a stored `Book` the writer may not read, standing on shelf `s1`
- **WHEN** a delete rule for `Shelf` calls `reader.any_hidden_referrer(Book, "shelf")` during the removal of `s1`
- **THEN** it answers `True`

#### Scenario: a slot that cannot hold the root
- **WHEN** a rule calls `reader.any_hidden_referrer(Book, "published")` on a date slot, or `reader.any_hidden_referrer(Book, "shelf.label")`
- **THEN** it raises `BadQuery`, before any query

#### Scenario: no caller still refuses an unknown slot
- **GIVEN** a unit of work with no caller that replaces shelf `s1`
- **WHEN** a rule for `Shelf` calls `reader.any_hidden_referrer(Book, "no_such_slot")`
- **THEN** it raises `BadQuery`, as `find` does
