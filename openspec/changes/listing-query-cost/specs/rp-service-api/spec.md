## ADDED Requirements

### Requirement: A collection filter is joined inside the listing query

A `held_by` or `not_held_by` listing without `deep=true`, on a collection with no membership
rule whose `has_part` the caller sees and is not empty, SHALL join the collection's
`dct:hasPart` statements inside its query, whose text SHALL hold no member IRI. Other cases MAY
resolve the members first. Either way the pages, order, `total` and cursor SHALL be those of the
members resolved first, and SHALL neither show nor count an aggregate the caller may not read.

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
