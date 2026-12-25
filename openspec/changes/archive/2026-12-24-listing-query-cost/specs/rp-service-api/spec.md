## ADDED Requirements

### Requirement: A collection filter is joined inside the listing query

A `held_by` or `not_held_by` listing SHALL join in its query the visible `dct:hasPart` and the
rule of each collection it reads. Its query text SHALL name no member but, with `deep=true`, the
collections the walk enters. A collection whose `dct:hasPart` holds a literal MAY resolve its
members first. Pages, order, `total` and cursor SHALL be those of the members resolved first,
except that an imported member whose IRI the policy does not mint, which the member list drops,
is held by the join. A collection filter SHALL not show or count an aggregate the caller may
not read, but for the known gap #1193 of every listing: a banned aggregate root that has a
second, unbanned graph may be listed.

#### Scenario: a plain shelf is joined
- **GIVEN** shelf X naming books a and b, and books a, b and c
- **WHEN** books are listed with `held_by=<X>`, then with `not_held_by=<X>`
- **THEN** the first page holds a and b, total 2, the second holds c, total 1, and no query the
  store was asked holds the IRI of a, b or c

#### Scenario: the join answers as the member list
- **GIVEN** shelf X naming books a, b and c, and a caller with a read Prohibition on b
- **WHEN** the caller lists books with `held_by=<X>&limit=1`, following the cursors to the last
  page, once with the join and once with the members resolved first
- **THEN** both walks hold a and c, in the same order, total 2, and b's IRI is nowhere in either

#### Scenario: a ruled shelf is joined
- **GIVEN** shelf X naming book d, whose rule is class `Book` with `genre` equal to `poetry`;
  books a and b of genre `poetry` and c of genre `prose`; a caller with a read Prohibition on b
- **WHEN** the caller lists books with `held_by=<X>`, then with `not_held_by=<X>`
- **THEN** the first page holds a and d, total 2, the second holds c, total 1, and no query the
  store was asked holds the IRI of a, b, c or d

#### Scenario: a deep listing names only the collections it enters
- **GIVEN** nesting shelf X naming book a and shelf Y, shelf Y naming book b and shelf X, and
  book c on no shelf
- **WHEN** books are listed with `held_by=<X>&deep=true`, then with `not_held_by=<X>&deep=true`
- **THEN** the first page holds a and b, total 2, the second holds c, total 1, and no query the
  store was asked holds the IRI of a, b or c

#### Scenario: a deep listing of collections
- **GIVEN** nesting shelf X naming book a and shelf Y; bookcase P, a collection of shelves,
  naming shelf X; and shelf Z on no shelf or bookcase
- **WHEN** shelves are listed with `held_by=<X>&deep=true`, then with
  `not_held_by=<X>&deep=true`, then with `held_by=<P>&deep=true`
- **THEN** the first page is empty, total 0; the second holds X, Y and Z, total 3; the third
  holds X, total 1, as Y is the structure of X

### Requirement: A referrers page builds only its own items

The router SHALL read and judge every referrer of the aggregate, as `Collaboration.referrers`
does, and SHALL build the items of the referrers page (class, `referrer_rp_path` and
`referrer_id`) only for the referrers of that page. The page SHALL equal the same slice of the
whole answer, and `total` and `hidden_count` SHALL stay those of the whole answer.

#### Scenario: a middle page
- **GIVEN** an author referred to by six books the reader may read and one it may not
- **WHEN** the reader reads the author's referrers with `limit=2&offset=2`
- **THEN** the page holds the third and fourth books of `Collaboration.referrers`, `total` is 6,
  `hidden_count` is 1, and only those two referrers were located

## MODIFIED Requirements

### Requirement: A listing filters by the collections that hold its aggregates

When the service's schema has reference collections, every listing SHALL take
`held_by=<collection>` and `not_held_by=<collection>`, each an absolute or compact IRI given at
most once, and `deep` (`true` or `false`, default `false`). `held_by` SHALL keep only the
aggregates the collection holds, and `not_held_by` only those it does not hold, as
`Collaboration.members` returns them for the caller and the same `deep`: named or by rule, and
with `deep` those of its sub-collections; except that an imported member whose IRI the policy
does not mint, which `members` drops, is held. Both MAY be given together. They SHALL combine
with the other filters, `id`, sort, paging, `total`, `fields`, the stream and the cursor as any
filter does. A cursor SHALL stay valid when the collection's members change between two pages. A
value that is not an IRI, either given twice, `deep` with another value or without `held_by` or
`not_held_by`, a collection that is not a reference collection, and either parameter on a service
without collections SHALL answer `400 bad-query`. A collection the caller can see nothing of, or
that does not exist, SHALL answer 404, and one it may see but not read SHALL answer 403, as the
members route does.

#### Scenario: not in a collection
- **GIVEN** shelf X naming book a and holding book b by its rule, and books a, b and c
- **WHEN** books are listed with `not_held_by=<X>`
- **THEN** the page holds c only, total 1

#### Scenario: held, sorted
- **GIVEN** the same shelf and books
- **WHEN** books are listed with `held_by=<X>&sort=-label`
- **THEN** the page holds b and a, in that order, total 2

#### Scenario: with sub-collections
- **GIVEN** X naming sub-shelf Y, which names book c
- **WHEN** books are listed with `not_held_by=<X>&deep=true`, then with `not_held_by=<X>`
- **THEN** the first page holds no book, and the second holds c

#### Scenario: a hidden member
- **GIVEN** X naming books a and b, and a caller who may not read b
- **WHEN** the caller lists books with `held_by=<X>`
- **THEN** the page holds a, total 1

#### Scenario: a cursor across a change of membership
- **GIVEN** a `next_cursor` from books listed with `fields=&not_held_by=<X>&limit=1`
- **WHEN** a book is added to X, then books are listed with the same query and that cursor
- **THEN** the answer is 200 with the next page

#### Scenario: deep alone
- **WHEN** books are listed with `deep=true`
- **THEN** the answer is 400 `bad-query`

#### Scenario: not a collection
- **WHEN** books are listed with `held_by=<a book>`
- **THEN** the answer is 400 `bad-query`

#### Scenario: an unknown collection
- **WHEN** books are listed with `held_by=<an IRI that names nothing>`
- **THEN** the answer is 404
