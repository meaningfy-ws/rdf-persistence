## MODIFIED Requirements

### Requirement: Aggregates are read by slot value

The service kit SHALL give a consumer's code, as a public and stable read taking a tenant and a
caller, the aggregates of a class (its family included) whose slot holds a given value, as their
generated classes, in IRI order. It SHALL check that the caller may `read` the tenant, as a
listing does, and refuse it otherwise; it SHALL leave out every aggregate a `read` Prohibition
hides from the caller. It SHALL refuse a name that is not a listable slot of the class, naming the
slot and the class. `Session.graphs_with` SHALL stay an unchecked read for the toolkit's own
services. A consumer that stops reading early SHALL be able to close the read with `aclosing`,
which closes its session before the `async with` exits.

#### Scenario: the books of an author
- **GIVEN** books b1 and b2 written by author A, and book b3 written by author B
- **WHEN** a consumer reads, for a reader of the library, the books whose `written_by` holds A
- **THEN** it gets b1 and b2, each as a `Book`, in IRI order

#### Scenario: a hidden book is left out
- **GIVEN** books b1 and b2 written by author A, and a caller with a read Prohibition on b2
- **WHEN** a consumer reads, for that caller, the books whose `written_by` holds A
- **THEN** it gets b1 only

#### Scenario: an outsider is refused
- **GIVEN** a caller with no grant in the library
- **WHEN** a consumer reads, for that caller, the books whose `written_by` holds A
- **THEN** the read is refused as a listing of the library is refused, and no book is given

#### Scenario: an unknown slot
- **WHEN** a consumer reads the books whose `colour` holds "red"
- **THEN** it is refused, naming `colour` and `Book`

#### Scenario: a read stopped early
- **WHEN** a consumer reads the books of author A inside `async with aclosing(...)` and breaks after the first
- **THEN** the read's session is closed before the `async with` exits
