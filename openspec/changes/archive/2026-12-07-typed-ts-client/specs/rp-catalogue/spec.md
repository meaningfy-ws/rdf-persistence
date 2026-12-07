## MODIFIED Requirements

### Requirement: A cursor walks a listing without repeating or skipping

A listing page that is not the last, of a summary listing or of a full-body one, SHALL carry an
opaque cursor to the next page, absent on the last page; a full-body listing SHALL still take
`limit` and `offset` on a page asked without a cursor. Pages SHALL be ordered by the listing's
sort key and then by IRI, and the cursor SHALL hold the position after the page's last item, so
that walking the cursor from the first page to the last answers each aggregate present throughout
the walk exactly once, whatever is created or deleted meanwhile, whatever the sort slot's range
(an IRI-valued slot included).

#### Scenario: a walk with a create and a delete in between
- **GIVEN** books B, D, F and H in IRI order
- **WHEN** a client reads the first summary page with `limit=2`, getting B and D, then a book C and
  a book E are created and F is deleted, and the client follows the cursors to the last page
- **THEN** B, D and H each appear exactly once over the pages, C does not appear, and F does not
  appear

#### Scenario: equal sort values
- **GIVEN** three books published on the same date
- **WHEN** a client walks the book summaries sorted by `published` with `limit=1`
- **THEN** each book appears exactly once, in IRI order

#### Scenario: sorted by a reference
- **GIVEN** five books, three written by author A and two by author B
- **WHEN** a client walks the book summaries sorted by `written_by` with `limit=2`
- **THEN** each book appears exactly once, A's books before B's when A's IRI is lower, each
  author's in IRI order

#### Scenario: sorted by an enum
- **GIVEN** five books, three of genre fiction and two of genre poetry
- **WHEN** a client walks the book summaries sorted by `genre` with `limit=2`, and streams them
  sorted by `genre`
- **THEN** each book appears exactly once in the walk, and the stream holds the same books in the
  same order

#### Scenario: the last page
- **GIVEN** three books
- **WHEN** a client reads the book summaries with `limit=3`
- **THEN** the page carries no cursor

#### Scenario: a full-body walk sorted by a slot
- **GIVEN** five books
- **WHEN** a client walks the full-body book listing sorted by `-label` with `limit=2`, following
  the cursors to the last page
- **THEN** each book appears exactly once, as a full body, in the order of the one page asked
  with `limit=5&sort=-label`
