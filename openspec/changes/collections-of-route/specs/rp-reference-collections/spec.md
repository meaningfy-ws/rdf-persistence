## MODIFIED Requirements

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
