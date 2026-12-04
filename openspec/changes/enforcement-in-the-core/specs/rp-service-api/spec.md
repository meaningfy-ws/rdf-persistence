## ADDED Requirements

### Requirement: Every surface reads and writes through a checked session

The service kit SHALL offer one call that, for a verified caller and a tenant id, checks the
caller's access to the tenant once and opens a session checked for that caller. Every route of the
generic API that reads or writes aggregates for a caller SHALL use a checked session, and SHALL
keep its early check at the gate on the same policy. A surface SHALL answer an unverified caller
itself; the core SHALL never receive one. The kit SHALL give a surface that cannot use a session
the graphs the caller may not read, to leave out before paging.

#### Scenario: a surface without a route
- **GIVEN** a principal granted `reader` in a library
- **WHEN** code with no HTTP route opens the kit's checked session for it and adds a book
- **THEN** the commit is refused with `Forbidden` and no book is stored

#### Scenario: the REST answers do not change
- **GIVEN** the access scenarios of `rp-access` "Access is decided per tenant and per aggregate"
  and "Tenants without a grant stay hidden"
- **WHEN** they are run against the generic API
- **THEN** each answers as before (403, 404, 204)

### Requirement: Shape validation is a library capability

Validating a body against the generated shapes SHALL be a function of the library, outside the
API kit, that any surface calls before it stages a body; a violation SHALL raise `InvalidBody`
naming the slots. The generic API SHALL validate bodies with that function.

#### Scenario: a body without its title
- **WHEN** a book without its required title is validated by the library's function
- **THEN** `InvalidBody` is raised naming `title`
