## MODIFIED Requirements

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

## ADDED Requirements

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
