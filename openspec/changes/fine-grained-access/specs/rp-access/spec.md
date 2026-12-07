## ADDED Requirements

### Requirement: Protected slots are declared in the policy file

A deployment's policy file SHALL declare a protected slot by class and slot, with the roles that
may read it and the roles that may modify it; a slot no rule names SHALL be decided by aggregate
access alone. The kit SHALL refuse to start with a rule on an unknown class or slot, on the
identifier, on a unique-key slot, or naming an undefined role.

#### Scenario: a rule on a unique-key slot
- **GIVEN** a policy file protecting the book's `isbn`, a slot of its unique key
- **WHEN** the kit is installed
- **THEN** it refuses to start, naming the class and the slot

### Requirement: Protected slots are hidden from callers without access

A session opened for a caller SHALL leave out of every aggregate it returns the triples of a slot
the caller may not read, and the owned parts reached only through it, for every surface and every
format (plain JSON, JSON-LD, Turtle, full listings, summaries, lookup, members, referrers). The
aggregate decision SHALL run first: a slot rule never changes a 404 or a 403 the aggregate gives.

#### Scenario: a reader cannot see a protected slot
- **GIVEN** the toy library protects the book's `published` so only a cataloguer reads it, and a stored book with `published` set
- **WHEN** a reader gets the book as JSON, as JSON-LD and as Turtle, through REST and through a checked session
- **THEN** no representation holds the slot or its value, and a cataloguer's representation holds it

#### Scenario: a hidden slot takes its owned parts with it
- **GIVEN** the chapter's `notes` are readable only by a librarian, and a chapter of a stored book holds a note
- **WHEN** a reader gets the book as Turtle
- **THEN** neither the link to the note nor any statement about the note is present

#### Scenario: a filter would reveal a protected value
- **GIVEN** the same protected `published`
- **WHEN** a reader lists books filtered on, or sorted by, `published`
- **THEN** the request is refused as a bad query and reveals no value

#### Scenario: a membership rule on a protected slot
- **GIVEN** the same protected `published`
- **WHEN** any caller writes a reference collection whose membership rule filters on `published`
- **THEN** the write is refused as an invalid body

#### Scenario: a referrer through a protected slot
- **GIVEN** a book that refers to another through a slot the reader may not read
- **WHEN** the reader asks for the other book's referrers
- **THEN** that referrer is not listed

### Requirement: Writes keep hidden slots and refuse changes to frozen ones

On a replace, a session opened for a caller SHALL decide access to the aggregate first, SHALL keep
the stored values of the slots the caller may not read, and SHALL refuse a body that names such a
slot or drops a stored part holding one. A commit SHALL be refused, writing nothing,
when it adds, changes or removes a slot the caller may not modify, whatever surface or handler made
it.

#### Scenario: a replace without the hidden slot keeps it
- **GIVEN** a caller who may modify the book but may not read `published`, and a stored book with
  `published` set
- **WHEN** the caller replaces the book with a body without `published`
- **THEN** the write succeeds and the stored `published` is unchanged

#### Scenario: a caller without access changes a protected slot
- **GIVEN** the same cataloguer
- **WHEN** the cataloguer replaces the book with a new value in `published`
- **THEN** the write is refused and the stored book is unchanged

#### Scenario: a handler drops a hidden slot
- **GIVEN** a message-bus handler running for a caller who may not read the chapter's `notes`
- **WHEN** it replaces the book without the notes and without completing the body first
- **THEN** the commit is refused and nothing is written

### Requirement: Accepted disclosures are stated

The version (ETag) of an aggregate SHALL be the same for every caller, so a change to a hidden slot
changes the version a reader sees; refusing a filter, a sort or a field on a protected slot SHALL
reveal that the slot exists and never its value. Both SHALL be stated in the access documentation.

#### Scenario: the same version for every reader
- **GIVEN** a stored book with `published` set
- **WHEN** a reader and a cataloguer get it
- **THEN** both receive the same ETag

### Requirement: An alternative role source agrees with the access records

If OpenFGA is configured as the role source, the roles it returns SHALL be fed only from the access
records, one way; Prohibitions, actions, ceilings and slot rules SHALL still be decided by the
policy; and every cell of the toy library's permission matrix SHALL get the same decision as with
the access records. A revocation SHALL take effect in OpenFGA before the access record changes;
every writer of grants, tenant creation included, SHALL sync; a failure SHALL leave fewer roles,
never more.

#### Scenario: the permission matrix under both sources
- **GIVEN** the toy library's roles, grants and prohibitions, synced to OpenFGA
- **WHEN** every cell of the permission matrix is decided with each source
- **THEN** every decision is equal

#### Scenario: a grant change counts at the next decision
- **GIVEN** OpenFGA as the role source
- **WHEN** a grant is removed through the grants endpoint
- **THEN** the next request by that caller is decided without it

#### Scenario: OpenFGA unreachable
- **GIVEN** OpenFGA as the role source and OpenFGA stopped
- **WHEN** a caller makes a request
- **THEN** the request is refused as unavailable, never allowed
