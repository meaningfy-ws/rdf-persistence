## ADDED Requirements

### Requirement: A create or replace body asks only what the client sends

The OpenAPI document SHALL declare the JSON body of the generic create and replace of a served class
as the write form `<Class>Write` of the class (for a class with subclasses served at its path,
`anyOf` the write forms of the family), and every answer as the class itself; a class with no write
form (one of another target's schemas) SHALL keep its class as its body. The write forms are those
"A class names the slots its writes derive" (`rp-generation`) generates; what a derived slot leaves
out is proven there, on the generated forms. The service SHALL refuse to start, naming the class
and the slots, when a class written through the generic routes has derived slots and no write
transformer applies to it. What a write accepts, refuses and stores SHALL NOT change.

#### Scenario: a class without derived slots
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** the create and replace bodies of `books` name `BookWrite`, which requires `label` and not `id`, its `chapters` items name `ChapterWrite`, which does not require `id`, and the read, create and replace answers name `Book`, which requires both

#### Scenario: a family's bodies
- **WHEN** the OpenAPI document of the toy service is read
- **THEN** the create and replace bodies of `magazines` are `anyOf` `MagazineWrite` and `SpecialIssueWrite`

#### Scenario: a derived slot with no transformer
- **GIVEN** a schema whose `Book` carries `rp_derived: label`
- **WHEN** the service starts with no write transformer that applies to `Book`
- **THEN** it refuses to start, naming `Book` and `label`

## MODIFIED Requirements

### Requirement: A route serves its class's subclasses as themselves

The generic route of a class SHALL serve an aggregate stored as a descendant of that class as the
class it is stored as, the most specific class of the route's class and its descendants among its
stored types: a read, the answer of a create or a replace, a listing item and a collection's member
SHALL carry that class's `type` and slots. A listing of a class SHALL include the aggregates of its
descendants. Its filters and sort SHALL take every listable slot of the class, as the class
declares it, unless a concrete class of the family holds it as not listable (internal,
bookkeeping or an owned part), and any other slot listable on a concrete descendant that every concrete class of the
family inducing it induces as listable with the same predicate, range and multiplicity; any other
slot SHALL answer 400 `bad-query`. A filter through references SHALL take these slots on its first
hop only. An equality or contains filter SHALL never match an aggregate without a value for the
slot, `absent` SHALL match it whatever its class, and a sort SHALL place it as an aggregate with no
value. A create SHALL accept a body whose `type` names the route's class or a descendant, single or
in a batch, and SHALL mint the IRI the route reads. For a route whose class has descendants, the
OpenAPI document SHALL give the request bodies as `anyOf` the write forms of the concrete classes
of the family (as "A create or replace body asks only what the client sends" states), the answers
and the listing items as `anyOf` the concrete classes of the family, and its filter and sort
parameters SHALL be the family's; for any other route they SHALL be those of its one class.

#### Scenario: a subclass read through its parent's path
- **GIVEN** a special issue, a kind of magazine with no path of its own, stored under the magazines' path with a theme
- **WHEN** a client reads it through the magazines' path
- **THEN** the body's `type` is `SpecialIssue` and it holds the theme

#### Scenario: the parent's listing
- **GIVEN** the special issue
- **WHEN** a client lists the magazines
- **THEN** the special issue is listed as a special issue and counted in the total

#### Scenario: a filter on the subclass's own slot
- **GIVEN** the special issue with the theme `snow` and a plain magazine
- **WHEN** a client lists the magazines filtered by `theme` equal to `snow`
- **THEN** only the special issue is listed

#### Scenario: absent on the subclass's own slot
- **GIVEN** the special issue with a theme and a plain magazine
- **WHEN** a client lists the magazines with `absent=theme`
- **THEN** only the plain magazine is listed

#### Scenario: a sort on the subclass's own slot
- **GIVEN** the special issue with a theme and a plain magazine
- **WHEN** a client lists the magazines sorted by `theme`
- **THEN** the plain magazine comes first

#### Scenario: the OpenAPI lists the family
- **WHEN** a client reads the OpenAPI document
- **THEN** the magazines' create body is `anyOf` `MagazineWrite` and `SpecialIssueWrite`, their answers `anyOf` `Magazine` and `SpecialIssue`, the listing takes a `theme` filter, and the books' bodies are `BookWrite` and their answers `Book`

#### Scenario: a member of a collection
- **GIVEN** a shelf naming the special issue
- **WHEN** a client reads the shelf's members
- **THEN** the special issue is a member, as a special issue

#### Scenario: a subclass created through its parent's path
- **WHEN** a client creates a magazine with a body whose `type` names `SpecialIssue`
- **THEN** the answer is 201, the body is a special issue, and it is read back at its `Location`

#### Scenario: the class's own slot stays filterable
- **GIVEN** a class whose descendant declares one of the class's own slots with another range
- **WHEN** its listing is filtered or sorted on that slot
- **THEN** the filter and the sort apply, typed by the class

#### Scenario: a slot a descendant hides is not filterable
- **GIVEN** a class whose concrete descendant holds one of the class's own slots as internal
- **WHEN** its listing is filtered on that slot
- **THEN** the answer is 400 `bad-query`

### Requirement: The router serves an aggregate's referrers

For every aggregate class it serves, service-written ones included, the router SHALL serve
`GET /{tenant_segment}/{t}/{rp_path}/{id}/referrers`, under the same `read` permission as
`GET /{tenant_segment}/{t}/{rp_path}/{id}`. It SHALL take `limit` and `offset` with the listings'
bounds, and `with=label` at most once, and SHALL answer `400 bad-query` to any other parameter or
`with` value. It SHALL answer, as JSON, a page with `referrers`, `total`, `limit`, `offset` and
`hidden_count`. The referrers SHALL be those `Collaboration.referrers` returns for the aggregate,
one per referrer and slot, ordered by IRI and then slot, each with its IRI, class and slot, and
`referrer_rp_path` and `referrer_id` as "A referrer says where to read it" states. With
`with=label`, each referrer of the page SHALL also carry `referrer_label`: the value its root states
for the `label` slot in its own graph, the lexically first when it states several, and no
`referrer_label` when it states none; all the labels of a page SHALL be read in one store query,
and none when the page is empty. Without `with=label`, no referrer SHALL carry `referrer_label`.
`total` SHALL count the referrers listed over all pages, and `hidden_count` SHALL count the
referrer aggregates the caller may not read, each once; both SHALL be the same on every page of an
unchanged tenant. A referrer the caller may not read SHALL NOT appear on any page, nor its label.
An `id` with no stored aggregate of the route's class SHALL answer 404. The OpenAPI document SHALL
show the route for every aggregate class, with its `with` parameter.

#### Scenario: a readable referrer
- **GIVEN** an author and a book the reader may read whose `written_by` names the author
- **WHEN** the reader reads the author's referrers
- **THEN** the page holds one referrer: the book's IRI, class `Book`, slot `written_by`, and the
  `rp_path` and `id` it is served at, with `total` 1 and `hidden_count` 0

#### Scenario: a hidden referrer
- **GIVEN** an author referred to by two books, and a reader who may not read the second
- **WHEN** the reader reads the author's referrers
- **THEN** the page holds the first book only, `hidden_count` is 1, and the second book's IRI is
  nowhere in the answer

#### Scenario: pages keep their counts
- **GIVEN** an author referred to by three books the reader may read
- **WHEN** the reader reads its referrers with `limit=2&offset=2`
- **THEN** the page holds the third book by IRI, `total` is 3 and `hidden_count` 0

#### Scenario: no aggregate of the route's class
- **WHEN** a reader reads the referrers of an `id` under `authors` that holds no author
- **THEN** the answer is 404 `not-found`

#### Scenario: a filter is refused
- **WHEN** a reader reads an author's referrers with `slot=written_by`
- **THEN** the answer is 400 `bad-query`

#### Scenario: referrers named by their labels
- **GIVEN** an author whom the books labelled "Dune" and "Emma" name through `written_by`, both readable by the reader
- **WHEN** the reader reads the author's referrers with `with=label`
- **THEN** the two referrers carry `referrer_label` "Dune" and "Emma", and the store was asked exactly one query more than without `with=label`

#### Scenario: a referrer with no label
- **GIVEN** an author named in the references of a comment the reader may see (a comment has no label slot)
- **WHEN** the reader reads the author's referrers with `with=label`
- **THEN** the comment is listed without `referrer_label`, and the other referrers keep theirs

#### Scenario: a hidden referrer is never labelled
- **GIVEN** an author referred to by two books, and a reader who may not read the second
- **WHEN** the reader reads the author's referrers with `with=label`
- **THEN** the second book's label and IRI are nowhere in the answer, and `hidden_count` is 1

#### Scenario: labels without the option
- **WHEN** a reader reads an author's referrers without `with`
- **THEN** no referrer carries `referrer_label`

#### Scenario: a bad option
- **WHEN** a reader reads an author's referrers with `with=class`, or with `with=label` twice
- **THEN** the answer is 400 `bad-query`
