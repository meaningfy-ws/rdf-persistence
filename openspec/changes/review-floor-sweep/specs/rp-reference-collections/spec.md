## MODIFIED Requirements

### Requirement: Deleting a collection keeps its members unless a cascade is asked for

Deleting a collection SHALL delete only the collection. A delete with an explicit cascade SHALL
also delete every member as resolved at that moment (explicit, and by rule those the caller may
`read`; a nested collection is deleted as a member, its own members kept), and only if the caller
may `delete` every one of them,
none was replaced after its version was read for the cascade, and each member that only matches the
rule still matches it when the delete is applied; otherwise nothing SHALL be deleted. A member that
another writer removed before the cascade added its removal to the request SHALL be skipped; one
removed after that SHALL refuse the cascade with a `Conflict` naming it, and nothing SHALL be
deleted. A refusal for the right to delete SHALL name the members that caused it which the caller
may read and count the other named members. An aggregate that only matches the rule and that the caller may
not `read` SHALL NOT be deleted and SHALL NOT cause a refusal, so that a refusal cannot tell the
author of a rule that something hidden matches it. A refusal because a member changed SHALL name it; one because a member stopped matching the rule
MAY name no member. A cascade SHALL delete only stored aggregates of the collection's member
class, and SHALL refuse the tenant root. A cascade of a nesting collection SHALL refuse, with
`StoredDataInvalid` naming the collection and deleting nothing, when a nested collection it would
delete has another member class than the collection's, as a deep read of it does. The cascade
SHALL rely on the version of each nested collection whose member class it checked: a nested
collection changed after that check SHALL make the cascade a `Conflict` naming it, and nothing
SHALL be deleted. A cascade SHALL refuse, with `BadQuery` naming
the class and deleting nothing, when a member it would delete is of a class the service writes
(`rp_writes: service`, or a stored file), whoever calls it; it SHALL check this only after its
limit of roots and the caller's right to delete every member.

#### Scenario: a plain delete
- **GIVEN** a collection with two books
- **WHEN** a session deletes the collection
- **THEN** the collection is gone and both books still exist

#### Scenario: a cascade refused for one member
- **GIVEN** a collection with books b1 and b2, and a caller who may delete b1 but not b2
- **WHEN** the caller deletes the collection with cascade
- **THEN** nothing is deleted and the refusal names b2

#### Scenario: a cascade over a nested collection of another member class
- **GIVEN** a nesting collection L1 of `Book` holding a nested collection L2 of the same class whose member class is `Author`, stored past the write guard
- **WHEN** a caller deletes L1 with cascade
- **THEN** `StoredDataInvalid` names L1, and L1 and L2 remain

#### Scenario: a nested collection's member class changes during a cascade
- **GIVEN** a nesting collection L1 of `Book` holding a nested collection L2 of `Book`
- **WHEN** a caller deletes L1 with cascade, and another writer changes L2's member class to `Author` after the cascade checked it and before it is applied
- **THEN** the cascade is refused with a `Conflict` naming L2, and L1 and L2 remain

#### Scenario: a nested collection rewritten alike during a cascade
- **GIVEN** a nesting collection L1 of `Book` holding a nested collection L2 of `Book`
- **WHEN** a caller deletes L1 with cascade, and another writer rewrites L2 with the same member class after the cascade read the members' versions and before it checked L2
- **THEN** the cascade relies on the version of L2 it checked, the cascade is refused with a `Conflict` naming L2, and L1 and L2 remain

#### Scenario: a member removed before the cascade added its removal
- **GIVEN** a collection naming books b1 and b2
- **WHEN** a caller deletes the collection with cascade, and another writer removes b2 before the cascade adds b2's removal to the request
- **THEN** b2 is skipped, the cascade succeeds, and the collection and b1 are gone

#### Scenario: a member removed after the cascade read it
- **GIVEN** a collection naming books b1 and b2
- **WHEN** a caller deletes the collection with cascade, and another writer removes b2 after the cascade added its removal to the request and before the request is applied
- **THEN** the cascade is refused with a `Conflict` naming b2, and the collection and b1 remain

#### Scenario: a cascade over a member the service writes, called from code
- **GIVEN** a collection naming an author, whose class the service writes, and a caller who may delete both
- **WHEN** the application's own code deletes the collection with cascade
- **THEN** it is refused with `BadQuery` naming the author's class, and nothing is deleted
