# rp-reference-collections Specification

## Purpose
An aggregate that groups other aggregates of one class without owning them, by name or by a rule:
how its members are checked on write, listed for a caller, and deleted with it on request.

## Requirements

### Requirement: A reference collection holds typed references it does not own

The metamodel SHALL provide a reference collection class (a `dcmitype:Collection`) that an
application uses as an aggregate root or mixes into one. A collection SHALL name the class of its
members and SHALL hold references (`dct:hasPart`) to aggregates of the same tenant, never their
triples. Saving a collection with a member of another class, or with an IRI the IRI policy does
not mint for the tenant, SHALL be refused and nothing SHALL be stored. A member SHALL count when it
is stored or written by the same commit, in any order within the commit, and SHALL be checked the
same way; a member the same commit removes SHALL NOT count.

#### Scenario: a shelf of books
- **WHEN** a session saves a collection of class `Book` naming two stored books
- **THEN** reading the collection returns both IRIs, and each book's graph is unchanged

#### Scenario: a member of the wrong class
- **WHEN** a session saves a collection of class `Book` naming a shelf
- **THEN** the save is refused as invalid and the collection is not stored

#### Scenario: a collection written after the books it names in one commit
- **WHEN** one commit writes two new books and then a collection of class `Book` naming them
- **THEN** the commit succeeds and reading the collection returns both IRIs

#### Scenario: a collection written before the books it names in one commit
- **WHEN** one commit writes a collection of class `Book` naming two books and then writes those new books
- **THEN** the commit succeeds and reading the collection returns both IRIs

#### Scenario: a member of the wrong class written by the same commit
- **WHEN** one commit writes a shelf and a collection of class `Book` naming it
- **THEN** the commit is refused as invalid and nothing is stored

### Requirement: Membership can be given by a stored rule

A collection SHALL accept, instead of or beside explicit members, a stored rule made of a class
and slot equalities, the same shape `session.find` takes. Its members SHALL be computed on every
read as the aggregates of the tenant that match the rule, together with the explicit members.
A member the caller may not `read` SHALL NOT be listed: one named explicitly SHALL be counted as
hidden; one that only matches the rule SHALL NOT be counted either, so that a rule cannot be used
to count the aggregates hidden from its author. The answer of `members` SHALL name, in
`by_rule_iris`, the listed members that only match a rule and are not named, and SHALL leave it
absent when there are none.

#### Scenario: a rule does not count what its author may not read
- **GIVEN** a collection whose rule matches two books, and a principal holding `read` on only one of them
- **WHEN** that principal reads the members of the collection
- **THEN** it gets the one book it may read and a hidden count of zero

#### Scenario: a new matching book appears
- **GIVEN** a collection whose rule is class `Book` with `genre` equal to `poetry`
- **WHEN** a poetry book is saved and the collection is read again
- **THEN** the new book is among its members

#### Scenario: the members held by rule are named
- **GIVEN** a collection that names book b1 and whose rule matches b1 and b2
- **WHEN** a principal who may read both reads the members of the collection
- **THEN** it gets b1 and b2, and `by_rule_iris` holds b2 only

### Requirement: Collections can contain collections

A collection SHALL accept other collections as members when its member class is the collection
class. A deep read SHALL return the members of the nested collections as well, visiting each
collection once, so that a cycle ends the walk instead of repeating it.

#### Scenario: nested shelves
- **GIVEN** collection A containing collection B, and B containing book b
- **WHEN** a session reads A deeply
- **THEN** b is among the members

#### Scenario: a cycle
- **GIVEN** collection A containing B and B containing A
- **WHEN** a session reads A deeply
- **THEN** the read ends and lists A's and B's own members once each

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

### Requirement: A collaboration lists the collections a resource belongs to

A collaboration SHALL return, through `collections_of(iri)`, the collections of the tenant that hold
`iri` explicitly or by their rule, filtered by the caller's `read` access with the others counted
as hidden, as for referrers: a collection the caller may not read SHALL be counted once, whether it
names `iri` or only its rule matches it. The answer SHALL name, in `by_rule_iris`, the listed
collections whose rule matches `iri` and that do not name it, and SHALL leave it absent when there
are none.

#### Scenario: by list and by rule
- **GIVEN** a poetry book listed in collection A and matched by the rule of collection B
- **WHEN** a session lists the collections of the book
- **THEN** it gets A and B, and `by_rule_iris` holds B only

#### Scenario: a hidden collection that holds by rule is counted
- **GIVEN** a poetry book listed in collection A and matched by the rule of collection B, and a principal who may not read B
- **WHEN** the principal lists the collections of the book
- **THEN** it gets A, a hidden count of 1, and B is named nowhere in the answer

### Requirement: Collections state their members with dct:hasPart

A reference collection SHALL state each member it names with `dct:hasPart` (slot `has_part`), and
SHALL NOT state `prov:hadMember`. Every collection service (`members`, `collections_of`,
`delete_cascade`, `referrers`) and access counting SHALL read membership through `dct:hasPart`.

#### Scenario: members are stated with dct:hasPart
- **GIVEN** a collection class
- **WHEN** a collection is saved with two members
- **THEN** its graph states `dct:hasPart` twice and no `prov:hadMember`, and `members`,
  `collections_of`, `delete_cascade` and `referrers` find both

#### Scenario: stored collections are migrated
- **GIVEN** a tenant at schema version 2 holding a collection stated with `prov:hadMember`
- **WHEN** the migration to version 3 runs
- **THEN** the collection states `dct:hasPart` for the same members and the services find them

#### Scenario: a dump at version 2 is restored
- **GIVEN** a dump of a tenant taken at the toolkit's schema version 2, holding a collection stated with `prov:hadMember`
- **WHEN** it is restored into a service at version 3
- **THEN** the new tenant's collection states `dct:hasPart` for the same members and `members` lists them

### Requirement: A collection may nest collections of its own kind

A collection with `nests: true` SHALL accept as members collections of exactly the same collection
class and `member_class`, which may themselves have `nests` false. A stored collection's class,
for this check, for its decoding and wherever the toolkit reads a collection, SHALL be the most
specific of the collection classes it is stored as (one that none of the others descends from,
through `is_a` or a mixin; of two unrelated ones, the first by schema name). It SHALL refuse a cycle with
`InvalidBody` naming the saved collection and the member that closes the cycle, and counting the
collections between on the shortest way back without naming them; a save that loses a race which
would otherwise store a cycle SHALL be refused with a conflict. A collection the same transaction
removed earlier SHALL NOT be on any way back. The member class of a collection that a nesting
collection of its class holds SHALL NOT change; a save that changes it and loses a race to a save
that makes a nesting collection of its class hold it SHALL be refused with a `Conflict` that names
no holder, and nothing SHALL be stored. A save that makes a nesting collection hold a collection
whose member class another writer changes after the save read it SHALL be refused with a
`Conflict` naming that collection, and nothing SHALL be stored. A nesting collection the same transaction replaces or
removes SHALL count as the transaction leaves it. `members(deep=True)` SHALL list the items of the whole tree, without the
nested collections themselves. (The issue's `transitive=True` is written `deep=True`: the existing
flag is kept so that no caller breaks.) A collection whose member class is itself a collection
class SHALL NOT set `nests`. A collection without `nests` SHALL behave as before.

#### Scenario: a nested collection
- **GIVEN** a nesting collection of `Book` holding a book and a nested collection of `Book`
- **WHEN** it is saved
- **THEN** it is accepted, and `members(deep=True)` lists the books of both

#### Scenario: a deep read lists no sub-collections
- **GIVEN** a nesting collection of `Book` holding book b1 and a nested collection S holding book b2
- **WHEN** a session reads its members with `deep=True`
- **THEN** it gets b1 and b2, and not S

#### Scenario: a cycle
- **GIVEN** a collection that would contain itself through a nested one
- **WHEN** it is saved
- **THEN** it is refused with `InvalidBody` naming the collection and the member that closes the
  cycle, and counting the collections between without naming them

#### Scenario: a held collection's member class
- **GIVEN** a collection of `Book` that a nesting collection of `Book` holds
- **WHEN** it is saved with another member class
- **THEN** it is refused with `InvalidBody` that does not name the holder

#### Scenario: racing saves
- **GIVEN** two saves read before either commits, one adding collection B to A and one adding A to B
- **WHEN** both commit
- **THEN** one succeeds and the other is refused with a conflict, and no cycle is stored

#### Scenario: a leaf race
- **GIVEN** a save adding collection N, which does not nest, to C, and a racing save that makes N nest and adds C to it, read before either commits
- **WHEN** the racing save commits first and then the other
- **THEN** the second is refused with a conflict naming N, and no cycle is stored

#### Scenario: a hidden level
- **GIVEN** a nesting collection holding a nested collection the reader may not read
- **WHEN** the reader lists the members with `deep=True`
- **THEN** the nested collection is counted once in the hidden count and its members are neither listed nor counted

#### Scenario: another member class
- **GIVEN** a nested collection whose member class is not `Book`
- **WHEN** it is saved
- **THEN** it is refused as a member of the wrong class

#### Scenario: nesting over a collection member class
- **GIVEN** a collection whose member class is itself a collection class
- **WHEN** it is saved with `nests: true`
- **THEN** it is refused with `InvalidBody`

#### Scenario: a member-class change races a new holder
- **GIVEN** a collection S of `Book` that no nesting collection holds, and two saves read before either commits: one changing S's member class to `Author`, one making nesting collection P of `Book` hold S
- **WHEN** the save of P commits first and then the save of S
- **THEN** the save of S is refused with a `Conflict` that does not name P, and S keeps member class `Book`

#### Scenario: a new holder races a member-class change
- **GIVEN** a collection S of `Book` that no nesting collection holds, and two saves read before either commits: one changing S's member class to `Author`, one making nesting collection P of `Book` hold S
- **WHEN** the save of S commits first and then the save of P
- **THEN** the save of P is refused with a `Conflict` naming S, and P does not hold S

#### Scenario: the member class changes between the save's reads
- **GIVEN** a save making nesting collection P of `Book` hold collection S of `Book`
- **WHEN** another writer stores S with member class `Author` right after the save read S, before the save finishes its checks
- **THEN** the save of P is refused with a `Conflict` naming S, and P does not hold S

#### Scenario: a member-class change with no holder
- **GIVEN** a collection S of `Book` that no nesting collection holds
- **WHEN** S is saved with member class `Author`
- **THEN** it is stored

#### Scenario: a member-class change in the transaction that frees it
- **GIVEN** a collection S of `Book` that nesting collection P holds
- **WHEN** one transaction replaces P without S and then saves S with member class `Author`
- **THEN** both are stored

#### Scenario: the shortest way back is counted
- **GIVEN** nesting shelves where A names C and B, B names D, D names E, E names C, and C would name A
- **WHEN** C is saved naming A
- **THEN** the refusal counts 0 collections between (C → A → C), not the longer way

#### Scenario: a collection removed earlier in the transaction is no way back
- **GIVEN** nesting shelves where Y names X and Z names Y
- **WHEN** one transaction removes Y and then saves X naming Z
- **THEN** both are stored and no cycle is refused

#### Scenario: a nesting subclass collection holds its own kind only
- **GIVEN** a nesting special shelf of `Book`, `SpecialShelf` deriving from `Shelf`
- **WHEN** it is saved holding a special shelf of `Book`, or holding a plain shelf of `Book`
- **THEN** the first is accepted and the second is refused as a member of the wrong class

#### Scenario: a collection stored as a class and its parent is read as the class
- **GIVEN** a collection stored with the types `Shelf` and `StudyShelf`, held by a nesting study shelf of `Book`
- **WHEN** the nesting study shelf is saved, or the collection is read or deleted with cascade
- **THEN** the collection is taken as a `StudyShelf` every time: accepted as a member, decoded as a `StudyShelf`

### Requirement: A membership rule names slots of the member class only

A membership rule's equality SHALL name a slot of the member class itself. An equality whose slot
is a path through references (`<reference>.<slot>`) SHALL be refused when the collection is
written, and a stored rule holding one SHALL be reported as invalid stored data, so that no path
condition reaches `matches` or the commit guard.

#### Scenario: a rule through a reference
- **WHEN** a caller writes a collection whose membership rule has the equality `written_by.label = Frank Herbert`
- **THEN** the write is refused as an invalid body and nothing is stored
