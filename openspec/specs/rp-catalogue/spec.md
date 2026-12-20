# rp-catalogue Specification

## Purpose
The read side of the toolkit: one port, the Catalogue, through which every read that finds many
aggregates of a tenant runs (listings, summaries, many by IRI, the read by slot value, the lookup
across types, cursor pages and the stream), so a search index can later serve them without any
client changing, while one aggregate read by IRI stays on the store. It states what each read
answers, that none lists or counts what the caller may not read, and the time targets they meet.
Created by `catalogue-port` (2026-12-03).

## Requirements

### Requirement: Reads that find aggregates go through the Catalogue

Every read that finds aggregates of a tenant (a listing, a summary listing, the read of many
aggregates by IRI, the read by slot value, the lookup, the search, a cursor page and the stream)
and `Session.find` SHALL run through the Catalogue port, whose only adapter is SPARQL.
A listing and `Session.find` SHALL answer as they did before they went through the Catalogue: the
same items, order, totals, filters, refusals and access.

#### Scenario: existing listings answer as before
- **GIVEN** every listing scenario of `rp-service-api` and every `find` scenario of
  `rp-aggregate-store`
- **WHEN** they run against the toolkit whose listings and `find` go through the Catalogue
- **THEN** each passes unchanged

#### Scenario: a paged, filtered and sorted listing
- **GIVEN** five books, three of genre fiction
- **WHEN** books are listed with `genre=fiction&sort=label&limit=2&offset=1`
- **THEN** the page holds the second and third fiction books by label, with total 3, as before

### Requirement: One aggregate read by IRI is answered by the store

The read of one aggregate by its IRI (the generic read route, a session's read and a rule's
reader) SHALL be answered by the store, never by the Catalogue, so that it gives the version the
last commit wrote.

#### Scenario: a read right after a replace
- **GIVEN** a book replaced at version `v1`, giving version `v2`
- **WHEN** the book is read by its IRI at once
- **THEN** the answer holds the replaced body and the `ETag` is `v2`

### Requirement: A summary carries an aggregate's identity and its summary slots

A summary of an aggregate SHALL carry its `iri`, its `type` (the class it is stored as), its
`label`, the `rp_path` of the route that lists it, its `id` (the segment that
`GET /{tenant_segment}/{t}/{rp_path}/{id}` takes), keyed as a write's answer (`WriteResult`)
keys them, and the values of its summary slots: the slots
the listing's class marks `rp_summary` (capability `rp-metamodel`), or those a request names. A
summary slot SHALL hold scalars and IRIs only, never a nested part. A slot with no value SHALL be
left out of the summary, as it is of the full body.

#### Scenario: the default summary of a book
- **GIVEN** `Book` marks no summary slot, and a stored book labelled "Dune"
- **WHEN** the book's summary is read
- **THEN** it holds `iri`, `type` `Book`, `label` "Dune", `rp_path` `books` and `id`, and no other
  slot

#### Scenario: marked summary slots
- **GIVEN** `Loan` marks `lends` and `description` as summary slots, and a loan with both set
- **WHEN** the loan's summary is read
- **THEN** it holds `lends` and `description` beside its identity, and no other slot

#### Scenario: a summary slot without a value
- **GIVEN** the same marks, and a loan with no description
- **WHEN** the loan's summary is read
- **THEN** it holds `lends` and no `description`

#### Scenario: a subclass listed by its parent
- **GIVEN** a special issue stored under the magazines' path
- **WHEN** the magazines' summaries are read
- **THEN** the special issue's summary has `type` `SpecialIssue` and `rp_path` `magazines`

### Requirement: A summary value equals the full body's value

Each value of a summary slot SHALL equal the value of the same slot in the aggregate's full plain
JSON body: the same language tags, the same compact or full IRI, and the same values of a
multivalued slot.

#### Scenario: a language-tagged slot
- **GIVEN** a book whose `titles` are `"Dune"@en` and `"Dune"@FR`, and `titles` in the summary
- **WHEN** its summary and its full body are read
- **THEN** both show `titles` as two value objects of "Dune", one tagged "en" and one tagged "FR",
  the tags compared in any case, in any order, and the summary's values equal the body's

#### Scenario: a compact IRI
- **GIVEN** a book in the state the full body shows as `review:draft`, and `workflow_status` in
  the summary
- **WHEN** its summary is read
- **THEN** `workflow_status` is `review:draft`

#### Scenario: a multivalued slot
- **GIVEN** a book whose `authors` are "Herbert" and "Anderson", and `authors` in the summary
- **WHEN** its summary and its full body are read
- **THEN** both show `authors` as the same two values, in any order

### Requirement: Many aggregates are read by IRI

The Catalogue SHALL read, for a set of IRIs, the aggregates of a listing's class (its family
included) at those IRIs that the caller may read, each once, in IRI order unless a sort key is
given, combined with any other filter of the listing. An IRI with no such aggregate SHALL be left
out and not counted.

#### Scenario: three books asked out of order
- **GIVEN** books b1, b2 and b3, in IRI order
- **WHEN** the books at b3, b1 and b2 are read
- **THEN** they are answered as b1, b2, b3, total 3

#### Scenario: an unknown IRI
- **GIVEN** books b1 and b2, and an IRI that names no aggregate
- **WHEN** the books at b1, b2 and that IRI are read
- **THEN** b1 and b2 are answered, total 2

#### Scenario: an IRI of another class
- **GIVEN** book b1 and author a1
- **WHEN** the books at b1 and a1 are read
- **THEN** only b1 is answered, total 1

#### Scenario: an IRI given twice
- **WHEN** the books at b1 and b1 are read
- **THEN** b1 is answered once, total 1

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

### Requirement: Lookup finds aggregates across types by text

The Catalogue SHALL find, for a text, the aggregates of the served types (or of the types asked,
each with its family) that the text matches, each aggregate once, in its first group below. The
text SHALL match an aggregate when it equals the aggregate's IRI, case included, written in full, as a compact
IRI the generated JSON-LD context expands to it, or as its path `id`; a text that is only part of
an IRI SHALL NOT match it. The text SHALL also match when a lookup slot (capability
`rp-metamodel`) holds a value that contains it, ignoring case, in whatever language the value is
tagged. It SHALL answer per aggregate its `iri`, `type`, `rp_path`, `id` and `label`, ordered in
these groups: first the aggregates whose IRI the text equals; then those whose label equals the
text ignoring case; then those whose label starts with it; then those whose label contains it;
then those matched on another lookup slot only. An item's `label` SHALL carry every value of the
aggregate's label slots as its full body shows them, language tags included. Each group SHALL be
ordered by the item's lowest label value, ignoring case, and then by IRI, and the answer SHALL
stop at the limit asked. The lookup SHALL take no language preference.

#### Scenario: exact, then prefix, then the rest
- **GIVEN** books labelled "Children of Dune", "Dune Messiah" and "Dune", and a book labelled
  "Emma"
- **WHEN** the text "dune" is looked up
- **THEN** the answer is "Dune", "Dune Messiah", "Children of Dune", in that order, and no "Emma"

#### Scenario: the IRI first
- **GIVEN** a book b1 labelled "Emma", and a book labelled "b1 notes" whose label holds b1's path
  `id`
- **WHEN** b1's path `id` is looked up
- **THEN** b1 comes first, before the book labelled "b1 notes"

#### Scenario: the IRI in full or compact
- **GIVEN** a book b1 labelled "Emma"
- **WHEN** b1's full IRI is looked up
- **THEN** b1 is answered
- **AND** a compact IRI is matched as the full IRI the generated context expands it to

#### Scenario: an IRI in another case does not match exactly
- **GIVEN** a book b1 labelled "Emma"
- **WHEN** b1's full IRI with its path `id` in upper case is looked up
- **THEN** b1 is not answered

#### Scenario: every label value in the item
- **GIVEN** a term labelled "Library"@en and "Bibliothèque"@fr
- **WHEN** the text "lib" is looked up
- **THEN** the item's `label` holds both value objects, "Library" tagged "en" and "Bibliothèque"
  tagged "fr", the tags compared in any case

#### Scenario: ordered by the lowest label value
- **GIVEN** a term A labelled "Zoo"@en and "atlas"@fr, and a term B labelled "Book"@en
- **WHEN** the text "o" is looked up, which both labels "Zoo" and "Book" contain without starting
  with it
- **THEN** A comes before B, since "atlas" is lower than "Book" ignoring case

#### Scenario: part of an IRI does not match
- **GIVEN** a book b1 labelled "Emma", whose IRI holds the tenant's base IRI
- **WHEN** the tenant's base IRI, or the first half of b1's path `id`, is looked up
- **THEN** b1 is not answered

#### Scenario: a label in a second language
- **GIVEN** a term labelled "Library"@en and "Bibliothèque"@fr
- **WHEN** the text "BIBLIO" is looked up
- **THEN** the term is answered

#### Scenario: a label hit before a hit on another marked slot
- **GIVEN** a term labelled "Aardvark"@en whose `definition` holds "A dune animal"@en, and a term
  labelled "Children of Dune"@en
- **WHEN** the text "dune" is looked up
- **THEN** "Children of Dune" comes before "Aardvark", though "Aardvark" sorts first by its label

#### Scenario: a marked slot in a second language
- **GIVEN** a term labelled "Sand"@en whose `definition` holds "Grain de dune"@fr
- **WHEN** the text "grain" is looked up
- **THEN** the term is answered

#### Scenario: the IRI of a comment is not answered
- **GIVEN** a comment on book b1, readable by the caller in b1's thread
- **WHEN** the comment's full IRI is looked up
- **THEN** the comment is not answered

#### Scenario: an exact IRI outside the types asked
- **GIVEN** an author a1
- **WHEN** a1's full IRI is looked up in the type `books`
- **THEN** a1 is not answered

#### Scenario: alphabetical within a group
- **GIVEN** books labelled "Dune Messiah" and "Dune Encyclopedia"
- **WHEN** the text "dune" is looked up
- **THEN** "Dune Encyclopedia" comes before "Dune Messiah"

#### Scenario: equal labels
- **GIVEN** two books labelled "Dune", b1 before b2 in IRI order
- **WHEN** the text "dune" is looked up
- **THEN** b1 comes before b2

#### Scenario: across types
- **GIVEN** a book labelled "Dune" and an author labelled "Dune Fan Club"
- **WHEN** the text "dune" is looked up with no type
- **THEN** both are answered, the book with `type` `Book` and `rp_path` `books`, the author with
  `type` `Author` and `rp_path` `authors`

#### Scenario: narrowed to a type
- **GIVEN** the same book and author
- **WHEN** the text "dune" is looked up in the type `authors`
- **THEN** only the author is answered

#### Scenario: a marked lookup slot
- **GIVEN** `Pamphlet` marks `description` as a lookup slot, and a pamphlet labelled "Notice"
  whose description is "Opening hours of the reading room"
- **WHEN** the text "reading room" is looked up
- **THEN** the pamphlet is answered

#### Scenario: a mark adds to the labels
- **GIVEN** the same mark, and a pamphlet labelled "Reading list"
- **WHEN** the text "reading" is looked up
- **THEN** the pamphlet is answered on its label

#### Scenario: a slot that is not a lookup slot
- **GIVEN** `Book` marks no lookup slot, and a book labelled "Dune" whose `authors` hold
  "Herbert"
- **WHEN** the text "herbert" is looked up
- **THEN** the book is not answered

#### Scenario: the limit
- **GIVEN** five books whose labels contain "dune"
- **WHEN** the text "dune" is looked up with a limit of 2
- **THEN** the first two of the ordered answer are given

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

### Requirement: The stream gives every match

The Catalogue SHALL stream the summaries of every aggregate a listing matches, with the listing's
filters, sort and access, in the listing's order, paging the store internally, and SHALL stop
reading when the client goes away. A store failure before the first line SHALL be answered with
the problem response a listing gives (503 when the tenant's database is gone); a store failure
after the first line SHALL abort the connection, with no error line, so that a client never takes
a cut stream for a whole one. The
stream SHALL hold the same summaries, in the same order, as
the pages of a cursor walk of the same listing over an unchanged tenant. Each summary SHALL be
one line: the characters U+0085, U+2028 and U+2029 SHALL be written as JSON escapes, so that a reader
splitting on any line terminator reads the same lines.

#### Scenario: the stream equals the cursor pages
- **GIVEN** 450 books, 300 of genre fiction
- **WHEN** a client streams the books with `genre=fiction&sort=label`, and walks the same listing
  by cursor with `limit=200`
- **THEN** the stream holds the 300 fiction summaries, equal to the concatenation of the three
  pages, in the same order

#### Scenario: nothing matches
- **WHEN** a client streams the books with `genre=poetry` and no book is of that genre
- **THEN** the stream holds no summary

#### Scenario: the store fails mid-stream
- **GIVEN** 450 books, and a store that fails after the first internal page
- **WHEN** a client streams the books
- **THEN** the connection is aborted after the lines already sent, and no line reports an error

#### Scenario: a label holds a line separator
- **GIVEN** a book whose label holds the character U+2028, and one whose label holds U+0085
- **WHEN** a client streams the books
- **THEN** the stream holds one line per book, the character written as its JSON escape (a backslash, `u` and the four hex digits), not raw
- **AND** the book's line parses to its label with the character

### Requirement: What the caller may not read is neither listed nor counted

A summary listing, the read of many aggregates by IRI, the read by slot value, the lookup and the
stream SHALL leave out every aggregate of another tenant and every aggregate a `read` Prohibition
hides from the caller, before counting, ordering and paging, and SHALL carry no `hidden_count` or
other trace of it. A caller with no grant in the tenant SHALL be refused as a listing refuses it.

#### Scenario: a hidden book in a summary listing
- **GIVEN** books b1 and b2, and a caller with a read Prohibition on b2
- **WHEN** the caller reads the books' summaries
- **THEN** only b1 is answered, total 1, and the page has no `hidden_count`

#### Scenario: a hidden book asked by IRI
- **GIVEN** the same books and caller
- **WHEN** the caller reads the books at b1 and b2
- **THEN** only b1 is answered, total 1, and b2's IRI is nowhere in the answer

#### Scenario: a hidden book by slot value
- **GIVEN** books b1 and b2 written by author A, and a caller with a read Prohibition on b2
- **WHEN** the caller's code reads the books whose `written_by` holds A
- **THEN** it gets b1 only

#### Scenario: a hidden book in the lookup
- **GIVEN** books labelled "Dune" and "Dune Messiah", and a caller with a read Prohibition on
  "Dune Messiah"
- **WHEN** the caller looks up "dune"
- **THEN** only "Dune" is answered, with no count of anything left out

#### Scenario: a hidden book in the stream
- **GIVEN** books b1 and b2, and a caller with a read Prohibition on b2
- **WHEN** the caller streams the books
- **THEN** the stream holds b1's summary only

#### Scenario: another tenant's book
- **GIVEN** a book labelled "Dune" in library L2 only, and a caller with `read` in L1 and L2
- **WHEN** the caller reads summaries, reads by the book's IRI, reads by slot value, looks up
  "dune" and streams the books, each in L1
- **THEN** none of them answers the book

#### Scenario: an outsider
- **GIVEN** a caller with no grant in library L1
- **WHEN** it reads the books' summaries, reads books by IRI, looks up a text or streams the books
  in L1
- **THEN** each is refused as a listing of L1 is refused, and nothing of L1 is answered

### Requirement: The reads meet their targets

The targets SHALL be: a summary page of 100 answered at the 95th percentile in at most 300 ms, and
the stream of all 1,226 summaries of one class taking at most 1 s from the request to the last
line. A guard in the perf lane SHALL, on a generated fixture of 1,226 aggregates of one class
against the local store, assert that the median page time and the median stream time are within
the targets, and SHALL record the 95th percentiles. Whether the 95th percentiles meet the targets
SHALL be judged by the timing spike and by a manual acceptance check on a deployment of that size.
If the SPARQL Catalogue misses a target, the measured numbers SHALL be recorded, and the guard
SHALL then assert, for that target, the measured median multiplied by 1.2 instead of the target.

#### Scenario: a page of summaries
- **GIVEN** the fixture of 1,226 aggregates of one class
- **WHEN** summary pages of 100 are read repeatedly in the perf lane
- **THEN** the median answer time is at most 300 ms, and the 95th percentile is recorded

#### Scenario: the whole class streamed
- **GIVEN** the same fixture
- **WHEN** all 1,226 summaries are streamed repeatedly in the perf lane
- **THEN** the median time to the last line is at most 1 s, the 95th percentile is recorded, and
  each stream holds 1,226 lines

#### Scenario: the targets are missed
- **GIVEN** the timing spike missed the stream's target, met the page's, and the numbers recorded
- **WHEN** the perf guard runs
- **THEN** it asserts the stream's median is at most 1.2 times the recorded median, and the page's
  median within its target

#### Scenario: manual acceptance on a deployment
- **GIVEN** a deployment holding 1,226 aggregates of one class, on its local store (`@manual`)
- **WHEN** a person reads summary pages of 100 repeatedly and streams all 1,226 summaries
- **THEN** the 95th percentile of the page times is at most 300 ms and the last line arrives at
  most 1 s after the request, and the result is recorded as acceptance evidence

### Requirement: Search finds aggregates by the words in their text

The Catalogue SHALL find, for a text of at most 8 distinct words split on white space, the
aggregates of the served types (or of the types asked, each with its family) whose search slots
(capability `rp-metamodel`) hold every word: each word contained, ignoring case, in some value of
some search slot of the root, not necessarily the same value for every word. It SHALL answer per
aggregate its `iri`, `type`, `rp_path`, `id` and `label`, as the lookup does, and read one tenant
only.

#### Scenario: every word is required
- **GIVEN** a book labelled "Dune" whose description, a search slot, is "The desert planet", and a
  book labelled "Desert"
- **WHEN** a reader searches "dune desert"
- **THEN** only "Dune" is answered

### Requirement: Search reads by language, orders and pages

A search given a language tag SHALL read only values tagged with it or a sub-tag, and untagged
values; without one, every language. It SHALL order first the aggregates whose label slots hold
every word, then the others, each group by the item's lowest label value ignoring case, then by
IRI. It SHALL answer at most `limit` items (1 to 200, 20 by default) after `offset` (`offset +
limit` at most 1,000), with `next_offset` when a further match follows.

#### Scenario: labels holding every word come first
- **GIVEN** a book labelled "Desert Planet", and a book labelled "Dune" whose description is "The
  desert planet"
- **WHEN** a reader searches "Planet DESERT"
- **THEN** "Desert Planet" is answered first and "Dune" second

#### Scenario: a language narrows the values read
- **GIVEN** a term whose definition is "arid land" in English and "trockenes Land" in German
- **WHEN** a reader searches "trockenes" with language `en`, then with language `de`
- **THEN** the first search answers nothing and the second answers the term

#### Scenario: paged within the window
- **GIVEN** five books whose descriptions hold "desert"
- **WHEN** a reader searches "desert" with `limit=2` at offsets 0, 2 and 4
- **THEN** the pages hold two, two and one books, in one order, the first two with `next_offset`
  2 and 4 and the last without it

### Requirement: Search sees every commit that returned

A search SHALL see every commit that returned before it started.

#### Scenario: a search right after a write
- **GIVEN** a book whose description is replaced by "The desert planet", the commit returned
- **WHEN** a reader searches "desert planet" at once
- **THEN** the book is answered

### Requirement: Search leaves out what the caller may not read

A search SHALL leave out every aggregate of another tenant and every aggregate a `read`
Prohibition hides from the caller, before ordering and paging, and SHALL carry no total, no
`hidden_count` or other trace of it. A slot the caller may not read SHALL NOT be searched. A caller
with no grant in the tenant SHALL be refused as a listing refuses it.

#### Scenario: a hidden book in the search
- **GIVEN** books labelled "Desert" and "Desert Song", and a caller with a read Prohibition on
  "Desert Song"
- **WHEN** the caller searches "desert", then searches "desert" with `limit=1`
- **THEN** each time only "Desert" is answered, with no `next_offset` and no count of anything
  left out

#### Scenario: another tenant's book
- **GIVEN** a book labelled "Desert" in library L2 only, and a caller with `read` in L1 and L2
- **WHEN** the caller searches "desert" in L1
- **THEN** nothing is answered

### Requirement: Search meets its budget

A guard in the perf lane SHALL, on the generated fixture of 1,226 aggregates against the local
store, assert that the median time of a two-word search across every served type is at most 1.5
times its first measured median, and SHALL record the 95th percentile. The search and lookup
times on that fixture and on one ten times its size SHALL be measured once and recorded with the
change that adds search.

#### Scenario: a two-word search on the fixture
- **GIVEN** the fixture of 1,226 aggregates, a quarter of whose descriptions hold "desert planet"
- **WHEN** a search for "desert planet" across every type runs repeatedly in the perf lane
- **THEN** its median is at most 1.5 times its first measured median, each answer is not empty,
  and the 95th percentile is recorded
