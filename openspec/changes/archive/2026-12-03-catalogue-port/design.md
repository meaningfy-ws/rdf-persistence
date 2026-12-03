# Design: catalogue-port

> Derives from: EPIC `catalogue-port` ([proposal.md](proposal.md)); issues #647, MWB2 #224 and
> #220 ([inputs/seeds/](inputs/seeds/)); Q&A [inputs/qa.md](inputs/qa.md). Decisions DEC-1 to
> DEC-11 are the EPIC's; this file adds D-1 to D-21 and RISK-1 to RISK-11, and applies the
> developer's rounds 4 to 8 (Q-13 to Q-26; round 8 is #493)
> and the lead's settled points ([inputs/qa.md](inputs/qa.md)).
> Requirements live in the spec deltas (`specs/`), not here.

## Context

Every read of many aggregates is one `ListPlan` (generated, `persistence/services/generated/
rp_persistence_services.py:91`), built by `Listings.plan` (`persistence/services/listing.py:513`)
and run by `Session.page` (`session.py:822`) as one CONSTRUCT (`_LISTING`, `listing.py:96`) that
returns the count and every triple of the page's graphs. The router (`api/entrypoints/router.py:268`
`DocumentApi.listing`) rebuilds the order in Python (`items_of`, `listing.py:590`) and frames each
item alone (`_item`, `router.py:421`, then `Documents.render`/`frame`, `api/services/documents.py:728,791`).
`Session.find` (`session.py:1113`) walks the same CONSTRUCT by `offset` and keeps only IRIs.
`Session.graphs_with` (`session.py:907`) is a separate query with no plan and no access.

Constraints that shape the design:

- **PD-3**: services build all SPARQL through `core/domain/sparql.py`; adapters forward SPARQL and
  build none. A "SPARQL adapter" of the Catalogue is therefore a services-layer implementation
  over the `Store` port (D-1).
- **Access**: a listing needs `read` on the tenant and leaves out `hidden_graphs` before counting
  (`architecture/access-control.adoc:140`); hidden things are counted, never named (`:208`).
- **Value mapping**: the generated context coerces IRIs (`"@type": "@id"`), marks multivalued slots
  `"@container": "@set"`, maps enums with `"@type": "@vocab"` and a scoped context, and the plain
  JSON form drops language tags except on language-string slots (`Documents._without_languages`).
  A second, hand-written mapping would drift from it (Rabbit-hole 4).
- **Open neighbours**: `framing-and-context-fixes` puts every pyld call behind one process-wide lock
  in `persistence/services/jsonld.py`; `module-size-and-layers` caps modules at 300 lines with
  ceilings for `session.py`, `listing.py`, `router.py`, `documents.py` and `openapi.py` (none may
  grow); the toolkit's reserved-prefix rule (cited as D-15 in `api/entrypoints/sse.py:37` and
  `router.py:845`) keeps `rp-` for toolkit routes (`rp-events`, `rp-transactions`).

## Goals / Non-Goals

**Goals** (all of DEC-1's scope): one Catalogue port that every `ListPlan` read goes through (DEC-2); summary items (DEC-3);
any-of-IRIs (DEC-4); lookup across types (DEC-5); keyset cursor and NDJSON stream (DEC-6); the public
read by slot value (DEC-7); no hidden count on the new reads (DEC-8); the targets measured and
guarded (DEC-9, DEC-10); one release (DEC-11).

**Non-Goals:** the EPIC's No-gos; the tenant listing (`router.py:718`, a tenancy read of the
system database, not a `ListPlan`); the members walk and `heads` (`router.py:286`,
`Collaboration.members`), which stay, while its slice read is a `ListPlan` read ([D-21](#d-21)); GraphQL resolvers (`graphql-read-api`, follow-up).

## Decisions

- <a id="d-1"></a>**D-1 Where the port lives.** `Catalogue` is a `Protocol` in a new module
  `persistence/services/catalogue.py`, beside the `Store` port (`persistence/services/store.py`,
  the repository's precedent for ports in services). Its implementation `SparqlCatalogue` lives in
  the same layer, in `persistence/services/sparql_catalogue.py`, with its query templates as module
  constants (PD-3), and runs on the `Store` port; it works on any store that passes the `Store`
  conformance suite (Fuseki today, GraphDB with `second-store`). An index-backed implementation
  (EPIC B) is an adapter and needs the plan models reachable from `adapters` (RISK-8).
  *Rejected:* `SparqlCatalogue` in `persistence/adapters/` (would build SPARQL, against PD-3).
- <a id="d-2"></a>**D-2 What goes through it.** Every read that runs a `ListPlan`: the aggregate
  listing route, `Session.find`, summaries, the stream and D-15; lookup goes through the same port
  with a `LookupPlan` (D-3), not a `ListPlan`. The body projection keeps today's CONSTRUCT
  (`listing_query`) and its `Graph` inside `SparqlCatalogue`, decoded by `items_of` and `total_of`
  as today; `Session.page` keeps its signature (`-> Graph`) and delegates to that CONSTRUCT, so
  parity (Q-10) is shown by the existing listing scenarios unchanged. Only the summary, IRI and graph
  projections, `walk` and lookup use SELECTs. The tenant listing is not a `ListPlan` read and stays
  where it is; the members walk and `heads` stay, its slice read goes through the port ([D-21](#d-21)).
  The session exposes its port as the property `Session.catalogue` (the one `page` delegates to);
  the members route (D-21) and D-15 call it.
- <a id="d-3"></a>**D-3 The port's surface.**

  ```python
  class Catalogue(Protocol):
      async def page(self, plan: ListPlan) -> CataloguePage: ...      # one page: items, total, offset, next position
      def walk(self, plan: ListPlan) -> AsyncIterator[CataloguePage]: ...  # every match, keyset pages of PAGE
      async def lookup(self, plan: LookupPlan) -> list[LookupRow]: ...
  ```

  `CataloguePage` and `LookupRow` are generated models where they hold data (`items` are pairs of a
  root IRI and an rdflib `Graph`, as `items_of` gives today, so `CataloguePage` is a frozen dataclass
  holding generated parts, like `Stored`); its `total` is optional, absent on `walk` pages and in
  `graph` projection, which count nothing. What a page projects is in the plan (D-4), so one
  `page` serves bodies, summaries, IRIs and whole graphs. `lookup` alone takes a `LookupPlan`. `walk`
  runs no COUNT and pages by keyset (D-10). In `graph` projection (D-15) each walked page is a SELECT
  of the next `PAGE` roots by IRI keyset, then the `graph` SELECT of those roots (`VALUES ?root`,
  D-21), decoded per root in the first SELECT's IRI order. `find` uses `walk` with the IRI projection: it no
  longer reads bodies and no longer walks by `offset`.
- <a id="d-4"></a>**D-4 The plan grows, generated.** In `model/technical/persistence/
  rp_persistence_services.yaml`: `ListPlan` gains `iris` (any-of, DEC-4), `after` (a `KeysetPosition`:
  `after_key` as an N-Triples term or absent, `after_key_absent`, `after_root`), `projection`
  (enum `body | summary | iri | graph`, default `body`; `graph` for D-21) and `summary_predicates`,
  and the description of `targets` widens to "the types an aggregate is listed by: a class and its
  descendants, or the types of the IRIs asked" (D-21); `ListRequest` gains
  `iris`, `fields` (absent: body; empty list: the default summary) and `cursor`; `Page` gains
  optional `next_cursor`, and its `items` description names "aggregate summaries" beside the
  tenant summaries it already holds (the tenant listing's items are also called summaries); new `ListCursor` (version, plan fingerprint, position), `LookupPlan` (text, the served class IRIs in
  scope (D-47), candidate IRIs, rows of class IRI, predicate and kind `label | marked`,
  `hidden_graphs`, limit). In the API schema: `LookupItem` (its `label` any JSON value, as `Page.items` is, D-17)
  (`iri`, `type`, `rp_path`, `id`, `label`) and `LookupPage` (`items`). All by `make generate`.
- <a id="d-5"></a>**D-5 Metamodel.** `rp_core.yaml` `RpAnnotation` gains `rp_summary` and `rp_lookup`
  (slot annotations, `true`, on the slot or its `slot_usage`; inherited through induced slots).
  `schema_structure.py` gains `summary_slots(view, cls)`, `lookup_slots(view, cls)` and
  `label_slots(view, cls)` (slots whose `slot_uri` expands to `skos:prefLabel` or `rdfs:label`). The
  generator's hard checks refuse `rp_summary` on a slot outside `family_listable_slots` or named like
  a reserved summary key (D-7), and `rp_lookup` on a slot that is neither text nor language string
  (the identifier is always matched, exactly, D-14). Summary default with no marks: the identifier
  (shown as `iri`) and the label slots. Lookup always takes the identifier and the label slots;
  `rp_lookup` adds further slots (a definition, a comment, notes), language-tagged or not (Q-13).
- <a id="d-6"></a>**D-6 Summary values come from the body's own compaction, once per page.** The
  summary query is a SELECT (no CONSTRUCT of whole graphs). Its rows become one rdflib graph of the
  page (`?root a ?type` and `?root ?p ?o` for the summary predicates); `Documents.summaries` frames
  that graph once, through the locked `jsonld.py`, with the generated context and a summary frame
  derived at start-up from the class's generated frame: its `@type` list, `"@embed": "@never"`,
  `"@omitDefault": true`. For JSON it then applies `_without_languages` as `render` does. Same
  context, same term definitions, same language rule: values equal the body's by construction, and
  the parity scenarios prove it (Q-10). *Rejected:* a Python value mapper (a second mapping, Rabbit-hole
  4); framing each item (the cost #647 removes). Fallback if the spike shows framing the page costs
  more than 50 ms per 100 items: `jsonld.compact` of the flattened page, same context, behind the
  same parity tests.
- <a id="d-7"></a>**D-7 A summary item's keys.** `iri`, `type` (the class name of the most specific
  served class, `Documents.rendered_class`, as `collection_class` names it), `rp_path`, `id` (the
  path segment, as `WriteResult.id`), `label`, then each summary slot by its JSON name, absent
  when the aggregate holds no value (as the body omits it). <a id="label-rule"></a>**The label
  rule** (also for lookup items, D-17): `label` is the class's label slot exactly as the body shows
  it, all its values: one value, or a list, a language string's values as `{"@value", "@language"}`
  objects; with two label slots, a language-string one first, else the first by name (D-36);
absent when there is none or no value. The identifier slot is shown only as `iri`.
  Reserved keys: `iri`, `type`, `rp_path`, `id`, `label`; a slot so named cannot be a summary slot
  (D-5), except a label slot named `label`, which is the same value.
- <a id="d-8"></a>**D-8 `fields=`.** Empty (`fields=`) asks for the class's default summary, the
  only form of it (Q-15); `fields=a,b` asks for exactly those slots, which may narrow or extend the
  default (DEC-3), each in `family_listable_slots` and readable (D-18). Summaries and lookup answer
  plain JSON only (lead, round 4). Refusals: the `fields` rows of the [error matrix](#error-matrix).
- <a id="d-9"></a>**D-9 Any-of-IRIs.** `id=` (repeatable, deduplicated, at most 50 values: 50
  full IRIs, percent-encoded, stay well under the request-line limit of uvicorn's h11, about
  16 KiB by default, to confirm in stage 1; MWB2 asks for 25) takes an absolute IRI or a compact
  IRI the context expands (`Documents.expand_iri`); it becomes `VALUES ?root { … }` inside
  `_MATCHING`, ANDed with the other filters, ordered by IRI unless `sort` is given. An IRI not
  stored, of another class or tenant, or hidden is simply not listed: no 404, no count (DEC-8).
  Works on body and summary listings alike. Refusals: the `id=` rows of the [error matrix](#error-matrix).
- <a id="d-10"></a>**D-10 Keyset order (summary pages and the stream), and the rule for
  multivalued, IRI-valued and language-tagged sort slots.** The total order is the sort key, then
  the root IRI ascending. The key is the smallest of the aggregate's values of the sort slot; for a
  slot whose values are IRIs (references, enums stored as meaning IRIs, `rdf_term`) or language
  strings it is the smallest lexical form, `MIN(STR(?value))`, because SPARQL's `<` on IRIs or
  `rdf:langString` is a type error and would drop rows silently. Numbers, strings, booleans and
  `xsd:dateTime` compare natively; `xsd:date` and `xsd:time` `<` are not SPARQL 1.1 (Jena accepts
  them; RISK-8). No value orders first ascending and last descending (SPARQL's unbound rule). The
  root compares and orders as `STR(?root)`. `order_by` (`core/domain/sparql.py:335`) takes plain
  variables only, so the template binds `BIND(STR(?root) AS ?root_key)` and orders by `?root_key`,
  never an expression. Full-body listings keep today's `MIN(?value)` and `items_of` order
  unchanged (Q-18): a body and a summary listing sorted on a language-string or IRI slot may order
  ties differently, which no client can mix since a cursor takes a summary listing only.
- <a id="d-11"></a>**D-11 The cursor** (summary pages and the stream only, Q-18). `cursor` is base64url
  of the JSON of a generated `ListCursor`: version `1`, a fingerprint and the last item's key and
  root. The fingerprint is the first 16 hex digits of SHA-256 over canonical JSON (`sort_keys`, no
  spaces) of `target`, sorted `targets`, the conditions sorted by (predicate, value, flags), sorted
  `iris`, `sort_by`, `descending`, `projection` and sorted `summary_predicates`; so query order does
  not matter and a schema change that moves a predicate invalidates old cursors. Not signed: a forged
  cursor only moves the caller's position inside what it may read; its terms are written through
  `term()`. A summary page carries `next_cursor` when more items follow, so a client starts with an
  ordinary first summary page; a full-body page (JSON or JSON-LD) never does and keeps
  `limit`/`offset`. A cursor page answers `total` and `offset` (matches before it), both from the count
  part of the same request. A page asks `limit + 1` rows to know whether more follow.
- <a id="d-12"></a>**D-12 Order is taken from the store, not rebuilt** (summary, IRI projection,
  stream). The outer SELECT repeats the page's `ORDER BY`; the code keeps the order in which roots
  first appear, so a cursor key and the order cannot disagree. The body projection keeps `items_of`
  and its Python re-sort unchanged (Q-18, D-2).
- <a id="d-13"></a>**D-13 The stream.** `Accept: application/x-ndjson` on the aggregate listing route
  is negotiated by a new `accepted_aggregate_listing_type` in `catalogue_routes.py`;
  `accepted_listing_type` stays as it is, so the members route (`router.py:300`) does not learn
  NDJSON. The handler reads the first internal page before it builds the response, so a store
  failure there is the usual problem response (`503`); only then does it return a
  `StreamingResponse` that writes that page and continues `catalogue.walk` in summary projection:
  keyset pages of `PAGE`, each one SELECT in a session of its own, framed once in a worker thread,
  written as lines; before each page it checks `request.is_disconnected()` and stops. Hidden graphs
  are computed once, at the start (RISK-9). Filters, `sort` and `fields` apply; paging parameters
  are refused (lead, round 4; [error matrix](#error-matrix)). No `total`, no `hidden_count`. A
  failure after the first byte aborts the connection without the final chunk and is logged.
- <a id="d-14"></a>**D-14 Lookup** (DEC-5 as refined by Q-13; route `/{tenant_segment}/{t}/rp-lookup`,
  Q-14). `Catalogue.lookup` runs one SELECT over the served roots of the tenant database
  (`served_roots`, not `rp_writes: toolkit`, not the tenant root), narrowed by `type` to the
  families of the named `rp_path`s. Three kinds of match:
  - **The IRI, exactly, never by substring.** The service turns the text into candidate IRIs: the
    text itself when absolute, its expansion when compact (`Documents.expand_iri`), and, when it is
    a valid path id, the IRI the read route would serve at `{rp_path}/{text}` for each class in
    scope (`Iris.aggregate`, `iris/services/iris.py:598`). They go in a `VALUES ?root`; no scan.
    The match is case-sensitive, as IRIs compare (lead, round 4); only the compact prefix is
    expanded, nothing is lower-cased.
  - **Label slots** (`label_slots`), case-insensitive contains, every language:
    `CONTAINS(LCASE(STR(?value)), LCASE($text))`. `STR` drops the tag, so plain and
    language-tagged literals match alike (unlike `~=`, which still refuses language strings).
  - **Other `rp_lookup` slots**, the same contains, every language.

  Every branch joins `?root a ?type` to `VALUES ?type { … }`, the concrete served classes in
  scope, the exact-IRI branch included: a comment (`rp-comments`, `rp_writes: toolkit`, whose
  visibility is its audience, not `hidden_graphs`) or an aggregate of a type outside `type=` is
  never answered. Class-to-slot choice is one `VALUES (?type ?p ?kind)` table over the same
  classes (no UNION of N queries). Rank per root, best wins: `0` exact IRI; `1` a label equals the text,
  `2` a label starts with it, `3` a label contains it; `4` another marked slot contains it. Order:
  rank, then the lowest label value (D-17), then `STR(?root)`; `LIMIT limit`. Case folding is
  SPARQL `LCASE` on both sides, never Python. The hits' `type` and `rp_path` come from `heads` and
  `Documents.rendered_class`; `label` from D-17. The service call is
  `kit.lookup(tenant, caller, text, types, limit)`; the route needs `read` on the tenant, as a
  listing. Default `limit` 20; no `total` (lead, round 4).
- <a id="d-15"></a>**D-15 The public read by slot value (DEC-7), checked** (Q-17):
  `kit.aggregates_with(checked: Authorised, cls: type[M], **equals) -> AsyncIterator[M]`. `checked`
  comes from `kit.require` or `kit.require_principal` (`api/entrypoints/kit.py:491,509`) and so
  carries tenant and caller; the call requires `read` on the tenant (`AccessRules.require`), plans
  with the caller's `hidden_graphs` (`AccessRules.hidden_graphs`), walks `session.catalogue` in
  `graph` projection (D-3), so each aggregate keeps its whole graph, a subject another aggregate
  also states included, as `Session.graphs_with` gives it (`session.py:907-932`), and decodes each aggregate through the `Mapper` (`from_graph`) into the generated
  class. `equals` takes `find`'s forms (equality, `Contains`, lists, paths). Comment audiences do not
  apply: comments are `rp_writes: toolkit` and no listing serves them. `Session.graphs_with` keeps
  its callers in `collaboration/services` and its docstring says it is internal.
- <a id="d-16"></a>**D-16 New code in new modules.** `catalogue.py`, `sparql_catalogue.py`,
  `cursor.py` (encode, decode, fingerprint) and `list_parameters.py` (D-19) in
  `persistence/services`; `api/services/summaries.py` (the summary frame and item keys, used by
  `Documents`); `api/entrypoints/catalogue_routes.py` (summary branch, stream, lookup route) and its
  OpenAPI part. `listing.py` (608 lines), `session.py`, `router.py`, `documents.py` and `openapi.py`
  get only the call sites they need. `module-size-and-layers` DEC-3 lets a change raise a ceiling
  in its own diff; this plan expects not to, and a task that must says so in its PR.
- <a id="d-17"></a>**D-17 A lookup item's label** (Q-16) follows [the label rule](#label-rule) of
  D-7; there is no `lang` parameter. It comes from a second read, `catalogue.page` with `iris=`
  (the hits) and a summary of the label slot only, framed once with the body's context (D-6). The
  sort key within a rank is the lowest label value, `MIN(LCASE(STR(?l)))` over every label value
  of the root, every language; an item with no label value sorts after those with one, by IRI. A
  hit deleted or relabelled between the two reads: see the [error matrix](#error-matrix).
- <a id="d-18"></a>**D-18 One per-caller seam for readable slots** (Q-19). `AccessRules.readable_slots(caller,
  access, cls) -> frozenset[str] | None` answers the slots the caller may read in `cls`; `None`
  means all, which is every answer today. Each new read takes its slot set through it once per
  request: the summary default and `fields=`, lookup's label
  and marked slots, and the sort keys of summary pages, the stream and cursors. Full-body listings,
  `find` and D-15 are left to `fine-grained-access` (RISK-10).
- <a id="d-19"></a>**D-19 Request parsing and reserved names.** `list_parameters.py` parses `id`,
  `fields` and `cursor` before `list_request` sees the rest, with its own `PARAMETERS =
  frozenset({"id", "fields", "cursor"})`. `RESERVED` in `listing.py` is unchanged, so
  `listable_slots`, `Session.find`, stored collection rules and validators keep every slot they
  have. Over HTTP a slot named `fields` or `cursor` can no longer be filtered (it is read as the
  parameter); the generator warns about such a listable slot. `id` is the identifier, already not
  listable (RISK-7).
- <a id="d-20"></a>**D-20 Accepted gap: this file exceeds the LARGE size budget** (Q-22, clarity gate
  run 1, G-9). Accepted by the developer because its examples, error matrix and risks are
  load-bearing for the builders; duplicates were removed instead (the label rule stated once in
  D-7, refusals only in the error matrix). Size now 44,740 bytes (41,088 before the #493 and
  (h) amendments), against Q-22's "about 40 KB"; the growth is D-21, (h) and RISK-11.
- <a id="d-21"></a>**D-21 A members page reads its slice in one query** (#493; Q-24 to
  Q-26, decided by the developer on 2026-12-01). `DocumentApi.members`
  keeps its walk, `heads`, IRI order, `total` and `hidden_count`; its per-item `get_graph` becomes one
  `session.catalogue.page` (D-2) of `members_plan(slice heads, hidden)` in `catalogue.py`:
  `iris` the slice, `targets` every type of its heads and `target` the first, no sort, `limit` the
  slice's length, `offset` 0, `hidden_graphs` from `AccessRules.hidden_graphs`, projection `graph`.
  The `graph` projection is `SELECT DISTINCT ?root ?s ?p ?o` over each matched `GRAPH ?graph` (as
  `READ_GRAPHS_WITH`, `session.py:249`), decoded per root, with no count: each member keeps its whole
  graph, as `get_graph` gives it, even a subject another member's graph also states (Q-26). Items are
  taken in the heads' order; a missing one is skipped as `NotFound` is today; an empty slice sends no
  query. 2 + `limit` queries beyond the walk become 4 (the collection's stored check, the members'
heads, the slice's roots and their graphs; 2 for a page past the end), counted as before (D-34). Detail:
  [inputs/amendment-493.md](inputs/amendment-493.md#what-changes-d-21).

## Algorithm / approach

**Summary page** (`GET /libraries/t1/books?fields=title,written_by&published=2020&limit=2`):

```sparql
SELECT DISTINCT ?total ?root ?root_key ?type ?p ?o WHERE {
  { SELECT (COUNT(DISTINCT ?root) AS ?total) WHERE { <_MATCHING> } }
  UNION
  { { SELECT DISTINCT ?root ?graph ?root_key WHERE { <_MATCHING> BIND (STR(?root) AS ?root_key) }
      ORDER BY ASC(?root_key) LIMIT 3 OFFSET 0 }
    GRAPH ?graph { { ?root a ?type } UNION { ?root ?p ?o VALUES ?p { ex:title ex:writtenBy skos:prefLabel } } } }
} ORDER BY ASC(?root_key)
```

`DISTINCT` stays at both levels: a root typed with two family types, or a triple asserted twice
through the `UNION`, must not repeat a row.

`<_MATCHING>` is today's: registry join, `VALUES ?type { family }`, condition patterns,
`FILTER (?graph NOT IN (hidden))`. One frame of the page's rows (D-6) gives:

```json
{"items": [
  {"iri": "https://ex.org/t1/book/0a1…", "type": "Book", "rp_path": "books", "id": "0a1…",
   "label": "Dune", "title": "Dune", "written_by": "ex:author/7f…"},
  {"iri": "https://ex.org/t1/book/3c9…", "type": "Book", "rp_path": "books", "id": "3c9…",
   "label": "Emma", "title": "Emma"}],
 "total": 41, "limit": 2, "offset": 0, "next_cursor": "eyJ2IjoxLCJmIjoi…"}
```

**Cursor page, sorted by a multivalued string slot** (`fields=&sort=-subject&cursor=…`), where the
cursor holds `key = "history"`, `root = <…/book/3c9…>`:

```sparql
{ SELECT ?root ?graph ?key ?root_key WHERE {
    { SELECT ?root ?graph (MIN(?value) AS ?key) WHERE { <_MATCHING> OPTIONAL { GRAPH ?graph { ?root ex:subject ?value } } }
      GROUP BY ?root ?graph }
    BIND (STR(?root) AS ?root_key)
    FILTER (!BOUND(?key) || ?key < "history" || (?key = "history" && ?root_key > "https://ex.org/t1/book/3c9…"))
  } ORDER BY DESC(?key) ASC(?root_key) LIMIT 101 }
```

Descending puts unbound keys last, so after a bound key they still follow (`!BOUND`). After an
unbound key (ascending) the filter is `(!BOUND(?key) && ?root_key > r) || BOUND(?key)`. For an
IRI-valued or language-string slot the inner aggregate is `MIN(STR(?value))` and the cursor holds a
plain string (D-10). Walk under writes: an aggregate present
throughout keeps its key and is met once; a new one appears if its key is past the position; a
deleted one disappears. An aggregate whose sort value changes mid-walk can repeat or be missed
(RISK-4); IRI order never changes.

**Any-of-IRIs** (`?id=ex:book/3c9…&id=https://ex.org/t1/book/0a1…&fields=`): expanded, deduplicated,
`VALUES ?root { <…0a1…> <…3c9…> }` in `_MATCHING`; answered in IRI order with the default summary.

**Stream** (`Accept: application/x-ndjson`, `GET /libraries/t1/books?published=2020`): pages of 200
by keyset until a page has no next; each line is one item as in the summary page:

```
{"iri":"https://ex.org/t1/book/0a1…","type":"Book","rp_path":"books","id":"0a1…","label":"Dune"}
{"iri":"https://ex.org/t1/book/3c9…","type":"Book","rp_path":"books","id":"3c9…","label":"Emma"}
```

**Lookup** (`GET /libraries/t1/rp-lookup?text=dun&type=books&type=pamphlets&type=terms&limit=10`;
`dun` is a valid path id, so it also yields three candidate IRIs). The marks follow the toy
fixture of tasks.md 3.2: `Book` unmarked (label only), `Pamphlet` with `description` marked
`rp_lookup`, `Term` with a language-string `label` and a marked language-string `definition`:

```sparql
SELECT ?root (MIN(?rank) AS ?best) (MIN(?k) AS ?key) (SAMPLE(STR(?root)) AS ?root_key) WHERE {
  GRAPH $registry { ?graph $p_kind $aggregate ; $p_owned_by ?root }
  FILTER (?graph NOT IN ($hidden))
  { VALUES ?root { <…/book/dun> <…/pamphlet/dun> <…/term/dun> } GRAPH ?graph { ?root a ?type }
    VALUES ?type { ex:Book ex:Pamphlet ex:Term } BIND (0 AS ?rank) }
  UNION
  { GRAPH ?graph { ?root a ?type ; ?p ?value } VALUES (?type ?p ?kind) {
      (ex:Book skos:prefLabel "label") (ex:Pamphlet skos:prefLabel "label") (ex:Pamphlet dcterms:description "marked")
      (ex:Term skos:prefLabel "label") (ex:Term ex:definition "marked") }
    BIND (LCASE(STR(?value)) AS ?v) FILTER (CONTAINS(?v, LCASE("dun")))
    BIND (IF(?kind = "marked", 4, IF(?v = LCASE("dun"), 1, IF(STRSTARTS(?v, LCASE("dun")), 2, 3))) AS ?rank) }
  OPTIONAL { GRAPH ?graph { ?root ?lp ?l } VALUES (?type ?lp) { (ex:Book skos:prefLabel) (ex:Pamphlet skos:prefLabel) (ex:Term skos:prefLabel) }
             BIND (LCASE(STR(?l)) AS ?k) }
} GROUP BY ?root ORDER BY ASC(?best) ASC(?key_absent) ASC(?key) ASC(?root_key) LIMIT 10
```

(`?key_absent` is `BIND(!BOUND(?key) AS ?key_absent)` in an outer SELECT; `order_by` takes plain
variables only, D-10.)

Then one summary read of the label slot for the hits (D-17): a book with a plain label (rank 1),
then a term labelled in two languages whose `definition` matched (rank 4):

```json
{"items": [{"iri": "https://ex.org/t1/book/0a1…", "type": "Book", "rp_path": "books", "id": "0a1…", "label": "Dune"},
           {"iri": "https://ex.org/t1/term/5d4…", "type": "Term", "rp_path": "terms", "id": "5d4…",
            "label": [{"@value": "Erg", "@language": "en"}, {"@value": "Sandmeer", "@language": "de"}]}]}
```

**Idempotency.** Every read here is safe to retry: no write, no state but the cursor, which the
client holds. A retried cursor page answers the same position's next items as they stand then.

<a id="spike"></a>**The timing spike (first piece of work, DEC-10, Q-20).** Before any summary code, a probe
(`evidence/probes/probe_catalogue_timing.py`) measures on a fixture of 1,226 aggregates on the
Fuseki test container and, by hand, on the eForms demo (MWB2 stack, measurement context only). The
fixture's builder is a `tests/perf` helper (`tests/perf/store/catalogue_fixture.py`, not the
testkit, which cannot import `tests/`) that writes RDF straight to the store: registry entries
and one graph per aggregate, each with a label in two languages, a two-language description, a
code string, six string slots, two references and two owned parts, so bodies weigh like the
demo's. Timing the queries needs no generated classes; framing is timed with the toy library's
context and frames. It measures: (a) today's CONSTRUCT for 100 and for all items; (b) framing per
item; (c) the summary SELECT for 100 and for all; (d) one frame per page of 100 and 200; (e) the
lookup query with texts of 1, 3 and 8 characters over every class and over one, on labels only and
on labels plus marked slots, and with its second label read; (f) the count with a keyset filter;
(g) a full keyset walk of all 1,226 in pages of 200 with no COUNT, as the stream does; (h) for
comparison only (Q-23), (e)'s texts through jena-text on the second container (`fuseki_b`,
`testkit/containers/fixtures.py:160`): first a smoke test that the vendored jlink image runs
Lucene; then the probe creates a dataset through `POST /$/datasets` with the assembler
`evidence/probes/fuseki-text.ttl` (TDB2, `text:TextIndexLucene`, one field per label and marked
predicate, `text:graphField` for (e)'s registry and hidden-graph filter, `text:langField` for the
two-language labels; TDB2 in `/fuseki/databases/catalogue-text`, Lucene in
`/fuseki/databases/catalogue-text-index`, both under the writable `FUSEKI_BASE`), loads the fixture
through it (indexed on write, no `textindexer`), and queries each text per field as
`(?s ?score) text:query (<predicate> "text")` (whole token) and `(<predicate> "text*")` (prefix),
listing the hits that differ from `CONTAINS`. If any step of (h) fails (Lucene in the image, the
admin refusing the uploaded configuration or its paths, the load, a query), (h) is recorded as
skipped with the error; no stage waits on it. Median and
p95 of 20 runs after 3 warm-ups go to `evidence/spike-timing.md` with the verdict against DEC-9,
judged on p95. If (c)+(d) misses 300 ms for a page of 100, or (g) with framing misses 1 s for all
1,226, DEC-10 applies (Q-20): the stages go on unchanged and the numbers become EPIC B's trigger.

<a id="perf-guard"></a>**The perf guard.** `tests/perf/store/test_catalogue_budgets.py` (marker `perf`, real Fuseki
through `tests/perf/store/conftest.py`, the same fixture helper) asserts the **median** within
DEC-9's targets and **records p95** in its output (Q-21; the machine is shared, so a p95 assertion
would flake): a summary page of 100 through the in-process app, median of 20 ≤ 300 ms; the stream
of all 1,226 from request to last line, median of 5 ≤ 1 s. p95 is judged against DEC-9 in the spike
and in the `@manual` acceptance on the demo with MWB2 (the spec's scenario), not by the guard. If
DEC-10 applied, the two asserted medians become the spike's measured medians × 1.2, and the miss
stays recorded. Lookup: median ≤ 1.5 × its first measured median, a constant written into the
guard when stage 4 lands (a regression guard; DEC-9 sets no lookup target). `make test-perf` is
outside `check-all`; the lead runs it once in stage 4.

**Stage cut** (DEC-11: merged to `develop` stage by stage, released together):

| Stage | Ships | Manifest inputs touched (own worktree, `make generate` there) |
|---|---|---|
| 0 | the spike, `evidence/spike-timing.md`, the fixture helper | none |
| 1 | the port (D-1 to D-3), `find` and listings through it, parity, any-of-IRIs (D-9), request parsing (D-19), the checked public read (D-15), the readable-slot seam (D-18), plan models (D-4), the members page's slice (D-21) | `rp_persistence_services.yaml` |
| 2 | metamodel annotations (D-5), summaries and `fields=` (D-6 to D-8), OpenAPI per-class summary schema | `rp_core.yaml`, `schema_structure.py`, `rdf_persistence_generation/checks/hard.py` |
| 3 | keyset cursor on summary pages (D-10 to D-12), the stream (D-13) | `rp_persistence_services.yaml` (`ListCursor`) |
| 4 | lookup (D-14, D-17) service and route, `LookupItem`/`LookupPage`, the perf guard, docs | `model/technical/api/rp_api_entrypoints.yaml` (`LookupItem`) |

A task that edits a manifest input stops every pytest session until `make generate` runs; its brief
says so and its builder works in its own worktree. Stage 2 must follow `framing-and-context-fixes`
(the locked `jsonld.py`); if that change has not merged, stage 2 waits (RISK-8).

<a id="docs"></a>**Docs.** `architecture/api.adoc` (the port, summaries, cursor, stream, lookup in "Anatomy of a
request"); `architecture/access-control.adoc` (the new reads in the "neither listed nor counted"
column of the hidden-things table, DEC-8); a how-to `howto/summaries-lookup-and-streams.adoc`
(`fields=`, `id=`, cursor, NDJSON, lookup, the checked public read of D-15);
`questions.adoc` (the how-to's question); a mu-search paragraph in
`background/soa/libraries/semantic-works.adoc` (index per authorization group, config-driven
mappings, what was and was not taken; exploration seed).

**Follow-ups (todos, R-0012).**

- TODO: open the issue "aggregate-only grantees cannot list" (Q-4, No-go), naming `ListPlan`'s
  missing `granted_graphs`.
- TODO: when the spike or the guard misses DEC-9, open EPIC B `search-index` with the numbers as its
  trigger (DEC-10).
- TODO: ask `graphql-read-api` to resolve its listings through the Catalogue.
- TODO: an index adapter (EPIC B) needs `ListPlan` reachable from `adapters`
  (`module-size-and-layers` DEC-8 moves adapter-used models to `adapters/generated`).

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Map summary values in Python (CURIEs, tags, `@set`) | Frame the page once with the generated context (D-6) | One value mapping; parity by construction |
| Frame each summary item | One frame per page, in a worker thread, through `jsonld.py` | The per-item cost is what #647 removes; pyld's lock |
| Re-sort items in Python for a cursor | Keep the store's `ORDER BY` order (D-12) | A Python order and a SPARQL keyset disagree on typed and tagged values |
| Compare IRI or language-string keys with `<` | `STR()` them, in the key and in the filter (D-10) | A type error drops rows without an error |
| Pass an expression to `order_by` | `BIND` it to a variable first | `order_by` refuses anything but a plain variable (`core/domain/sparql.py:335`) |
| Count or report hidden matches on the new reads | Leave them out before counting (DEC-8) | Text probing would reveal hidden content |
| Hold one session or one query for a whole stream | A session and a SELECT per keyset page; check disconnects | The API is one process; a stream must yield between pages |
| Build lookup as N per-class queries | One SELECT with a `VALUES (?type ?p)` table | One scan, one round trip |
| Lower-case the text in Python | `LCASE` both sides in SPARQL | One case-folding rule |
| Put SPARQL in an adapter | Templates in `sparql_catalogue.py`, values through `term()` | PD-3 |
| Grow `listing.py`, `session.py`, `router.py`, `documents.py`, `openapi.py` | New modules (D-16) | Module-size ceilings |
| Edit generated models by hand | Change the YAML, `make generate` | LinkML is the single source |

## Error matrix

| Input or state | Detected by | Answer |
|---|---|---|
| `fields` names an unknown (`*` included, Q-15), unreadable (D-18) or reserved slot, a path, an owned part, an internal or bookkeeping slot | `Listings` against `family_listable_slots` and the seam | `400 bad-query`, naming the slot |
| `kit.aggregates_with` (D-15) given a name that is not a listable slot of the class | `find`'s check, `Listings._slot` (`listing.py:385`) | `BadQuery` raised, naming the slot and the class (`400 bad-query` if it reaches a route) |
| `fields` given twice | `list_parameters` | `400 bad-query` |
| `fields` with `Accept: application/ld+json` | `accepted_aggregate_listing_type` | `406 not-acceptable` |
| `id=` not an absolute or compact IRI | `typed_value` after `expand_iri` | `400 bad-query` |
| more than 50 distinct `id=` values | `list_parameters` | `400 bad-query` |
| `cursor` on a full-body listing (no `fields`) | `list_parameters` | `400 bad-query`, "a cursor pages a summary listing" (Q-18) |
| `cursor` after a schema change that moved a predicate of the plan | fingerprint differs | `400 bad-query`, "the cursor belongs to another listing or an older schema; start again without it" |
| sort on an IRI-valued (reference, enum) or language-string slot in a summary page | D-10 | ordered by `STR`; no row lost |
| `id~=…` or `absent=id` | request parsing | `400 bad-query` |
| `id=` of an IRI not stored, of another class, another tenant, or hidden | not matched by `_MATCHING` | not listed; no 404, no count |
| `cursor` not base64url JSON, unknown version, bad term | `cursor.decode` | `400 bad-query` |
| `cursor` of another listing (fingerprint differs: filters, sort, class) | `cursor.decode` | `400 bad-query`, "the cursor belongs to another listing" |
| `cursor` and `offset` together | request parsing | `400 bad-query` |
| `cursor`, `limit` or `offset` with `Accept: application/x-ndjson` | request parsing | `400 bad-query` |
| `Accept: application/x-ndjson` on the tenant, members or another non-`ListPlan` route | negotiation | `406 not-acceptable` |
| no `read` on the tenant (listing, stream, lookup) | the gate | as any listing: the v1 refusal order (404 or 403, no detail) |
| `text` missing, empty, or over 200 characters | lookup parsing | `400 bad-query` |
| `type` names no served `rp_path` | lookup parsing | `400 bad-query`, naming it |
| `text` is a fragment of an IRI, or the IRI in another case | exact, case-sensitive IRI match (D-14) | no IRI hit; label and marked slots may still match |
| `text` is the IRI of a comment (`rp-comments`) | `VALUES ?type` of served classes on every branch (D-14) | not answered |
| `text` is the IRI of an aggregate of a type outside `type=` | the same `VALUES ?type` | not answered |
| a lookup hit deleted or relabelled between its two reads | the label read (D-17) | deleted: dropped, so the page may hold fewer than `limit`; relabelled: its current label, in the first read's place |
| `Accept: application/ld+json` on `rp-lookup` | negotiation | `406 not-acceptable` |
| `limit` outside 1..200 (lookup or listing) | generated model bounds | `400 bad-query` |
| aggregate deleted or created between cursor pages | keyset position | absent or present by its key; never repeated |
| sort value of an aggregate changed between pages | not detected | may repeat or be missed (RISK-4, documented) |
| client disconnects during a stream | `request.is_disconnected()` or cancellation | stops after the current page; logged at debug |
| store fails after the stream's first byte | exception in the generator | connection aborted without the final chunk; logged (D-13) |
| store fails on the stream's first page, or before | the handler reads that page before it returns (D-13) | the usual problem response (`503`) |
| a grant or prohibition changes during a stream | not detected | the stream keeps the access computed at its start (RISK-9) |
| aggregate holds no value for a summary slot | frame omits it | the key is absent, as in the body |
| class with no label slot, or no label value | `label_slots` | `label` absent |
| class marks no `rp_summary` / `rp_lookup` | `summary_slots` / `lookup_slots` | summary: `iri` and labels; lookup: exact IRI and labels (D-5) |
| `rp_summary` on a non-listable or reserved-key slot; `rp_lookup` on a non-text slot | generator hard check | `make generate` fails, naming class and slot |
| a listable slot named `fields` or `cursor` in a consumer schema | `list_parameters` reads the name as the parameter (D-19) | not filterable over HTTP, still by `find` and rules; generator warning (RISK-7) |
| D-15 called without `read` on the tenant | `AccessRules.require` | `Forbidden` / `NotFound` as the v1 refusal order |

## Risks / Trade-offs

- **RISK-1 The query, not the framing, dominates** (DEC-10, Q-8). Likelihood medium (never timed
  apart, #220), impact medium. Mitigation: the spike first; the summary SELECT reads only summary
  predicates. Acceptance: if missed, ship, record, open EPIC B.
- **RISK-2 MWB2 waits for the whole release** (DEC-11, Q-12). Likelihood certain, impact medium (its
  browsing stays slow until then). Mitigation: stages ordered so #647's parts land first on
  `develop`; MWB2's changes name this change (the consumer-need rule, AGENTS.md D-12); the lead reports each stage
  merge to the developer.
- **RISK-3 Lookup is a scan on Fuseki without a text index.** `CONTAINS(LCASE(STR(?value)), …)`
  uses no index: every value of every label and marked slot in scope is read, stringified and
  lower-cased per query, and `LIMIT` cuts only after grouping and ordering every hit. Marked
  slots such as definitions are long, multilingual texts, so they cost most (Q-13). Likelihood high,
  impact low at the demo's size, high beyond it. Mitigation: one scan with the `VALUES` table, exact
  IRI by `VALUES ?root` (no scan), `type=` narrowing; the spike (e) measures labels only and labels
  plus marked slots, apart. Acceptance: DEC-10, EPIC B (a store-native text index).
- **RISK-4 Cursor under concurrent writes.** An aggregate whose sort value changes mid-walk can
  repeat or be missed. Likelihood low, impact low. Accepted and documented; IRI order is fully stable.
- **RISK-5 The stream and the single process.** pyld runs under one process-wide lock; a long stream
  takes it once per page. Likelihood medium, impact medium for other requests during a large stream.
  Mitigation: pages of 200, a worker thread per frame, yield between pages, stop on disconnect;
  the spike's (d) bounds the lock time per page.
- **RISK-6 OpenAPI growth.** Each listing gains three parameters and a per-class summary schema;
  the lookup route is new. Likelihood certain, impact low (document size, generated TS types of
  `generic-api-client-types`). Mitigation: shared parameter components; one summary schema per class
  by `$ref`; the document's size before and after recorded in the stage 2 PR.
- **RISK-7 HTTP parameters shadow slots.** A listable slot named `fields` or `cursor` can no longer
  be filtered over HTTP (D-19); `RESERVED` is unchanged, so `find`, collection rules and validators
  are not touched. Likelihood low, impact low. Mitigation: a generator warning; the release notes say it.
- **RISK-8 Neighbouring changes.** `framing-and-context-fixes` (stage 2 needs its lock),
  `module-size-and-layers` (ceilings, layer direction for EPIC B), `second-store` (the SPARQL
  Catalogue must pass on GraphDB: `CONTAINS`, `LCASE`, `VALUES` pairs are SPARQL 1.1; `<` on
  `xsd:date` or `xsd:time` is a Jena extension, so the conformance suite gets a keyset case on a
  date slot), `graphql-read-api` (a second read path), `ldes-view` (new tenant routes under
  `rp-`, the same router and OpenAPI modules and their ceilings). Mitigation: stage 2 starts after
  the lock merges; new modules only; the follow-up todos.
- **RISK-9 Access snapshot in a stream.** A grant revoked mid-stream is applied from the next request
  only. Likelihood low, impact low (a listing page has the same window). Accepted.
- **RISK-10 Protected properties under `fine-grained-access`** (Q-19). That open change will hide
  slots per role; every new read here could leak one: a summary's default or `fields=`, a lookup
  `CONTAINS` that probes a protected value letter by letter, and a cursor that carries a protected
  sort key in clear text. Likelihood certain once that change lands, impact high. Mitigation:
  every new read takes its slots through the D-18 seam, so that change fills one method; it must
  also refuse a sort on a protected slot. Acceptance: until then the seam answers all slots, as
  today's access does.
- **RISK-11 A members item or a D-15 object differs from today's** (D-21, D-15). The listing
  CONSTRUCT gives a subject stated in two graphs to one item only (`listing.py:580-587`); hence the
  `graph` projection for both. Likelihood low, impact medium. Mitigation: tasks 2.8 and 2.5 each
  start with a failing test of two aggregates sharing a subject.

## Delivery decisions

Taken by the lead during delivery (R-0007), shown to the developer for validation at the end.

- <a id="d-22"></a>**D-22 DEC-10 applies to the full walk** (stage 0, task 1.4). The spike
  ([evidence/spike-timing.md](evidence/spike-timing.md)) meets DEC-9 for a summary page of 100
  ((c)+(d) 156 ms p95 against 300 ms) and misses it for the full keyset walk of 1,226 ((g)
  1,030 ms p95 against 1 s, by 3 %, borderline on a shared machine). As DEC-10 and Q-20 say, the
  stages go on unchanged and (g) becomes EPIC B's trigger (task 7.3). The perf guard (task 5.5)
  keeps the summary page's median at 300 ms, which the spike met, and asserts the stream's median at
  the spike's (g) median × 1.2 (1,045 ms) as [the perf guard](#perf-guard) says, unless the stage 4
  measurement through the route shows otherwise; the lead settles that at stage 4.
- **D-23 (h) skipped.** Fuseki 5.6.0's admin refuses an uploaded service configuration
  (`400 Service configuration from an upload file not supported`), so jena-text was not timed
  (Q-23); no stage waits on it. EPIC B starts from mounting the assembler into
  `$FUSEKI_BASE/configuration/`.
- **D-24 The demo measurement moves to acceptance.** Task 1.3's by-hand run on the demo with the
  first consumer was not made in stage 0; task 6.1 makes it on the same demo with the delivered
  routes.
- **D-25 GitNexus by path.** The repository name `rdf-persistence` resolves to the main checkout's
  index; every impact and change check of this delivery names the worktree path.
- **D-26 Stage 0 has no review pass.** It ships evidence and one `tests/perf` helper with no test
  and no production code; `make check-all` is its check, and the helper is reviewed with the perf
  guard in stage 4.
- **D-27 Stage 1 builders and its tester.** Tasks that share files and have no test of their own
  go to one builder: 2.1 to 2.3 (the models, the port, parity), 2.7 with 2.4 (the seam and the
  first read that takes it), 2.8 alone, then 2.5 with 2.6 (the public read and the access tests
  that cover it with the stage's other reads), all in the stage's worktree, one after another. The riskiest task is 2.8 (the members page's slice under the caller's hidden
  graphs, RISK-11, a security boundary): the adversarial tester runs on its diff right after its
  commit (`develop/agents.adoc#challenge`).
- **D-28 Tasks 2.1 to 2.3 were not built red-first.** The builder wrote the port before its
  tests; only the empty-`iris` case failed first. The tests stand as written; the stage's review
  pass (L2) and the tester judge their strength. Later briefs repeat the red-first rule.
- **D-29 The GitNexus index was rebuilt at stage 1's start.** `make reindex` failed on a duplicate
  embedding key; the lead ran `gitnexus clean --force` and a forced analyze, as
  `develop/agents.adoc#reindex` says.
- **D-30 `id`, `fields` and `cursor` over HTTP in stage 1.** `id=` is one shared parameter object
  on every aggregate listing, not yet a `components.parameters` `$ref` (the document's readers take
  parameters inline); stage 2 moves `id`, `fields` and `cursor` into components together (RISK-6).
  Until stages 2 and 3 give them a meaning, `fields` and `cursor` answer `400 bad-query` ("not
  supported yet"), never ignored. `id~=` and `absent=id` are refused by the parser.
- **D-31 Builders run the repository guards their change can trip.** Stage 1's first
  `make check-all` failed on 8 guard tests no builder ran (the model guard, `model_copy(update=)`
  outside the mapper, the layout table, cross-test imports, the shape snapshot, the served OpenAPI
  golden, a renamed constant, a filter-set test). One fixer fixed them without weakening a guard;
  `CataloguePage` joins the model guard's allow-list as D-3 decided (it holds rdflib Graphs).
  From stage 2 each brief names these guard tests as narrow checks for a change that adds a
  module, a model, a dataclass or an OpenAPI parameter.
- **D-32 Review set per stage: one L2+L3 pass.** As rule P-0005 and `develop/agents.adoc#challenge`
  set for this repository (overriding the LARGE set of `epic-delivery`), each stage gets one pass
  of L2 and L3 together; the full review (L1, L2 and L3 as separate passes, L4 and L5 as one) runs
  once, on stage 4, for the whole epic.
- **D-33 Stage 1 review: accepted findings** (L2+L3 pass, 11 findings).
  - **S1-1 (Critical)** `kit.aggregates_with` decodes every aggregate as the asked class, so a
    stored subclass loses its own slots (spec "Aggregates are read by slot value": "its family
    included … as their generated classes"). Fix: decode each by its most specific stored class,
    as the router renders it; a test with a family subclass.
  - **S1-2 (Warning, re-labelled Critical: the access boundary of RISK-11 and Q-25)** the `graph`
    projection's second read (`_GRAPHS_OF`) joins the registry without the caller's hidden graphs;
    safe only while a root has one graph. Fix: carry the plan's hidden graphs into that read, with
    a test.
- **Under the floor** (stage 1 review; not fixed in this stage, each a follow-up in tasks.md
  §7 where it needs one):
  - S1-3 the members page's cost on `howto/reference-collections.adoc` and in D-21 counts queries
    differently from the old text; verified and corrected in task 5.6 (docs).
  - S1-4 `Session.catalogue` returns the concrete `SparqlCatalogue` and `Session.page` calls
    `construct`, not on the port: the port is not yet injectable (follow-up 7.7, before EPIC B).
  - S1-5 `listing.py` 608 → 638 and `session.py` 2214 → 2235 lines: the ceilings held
    (`make check-quality`); the PR states the growth (DEC-3).
  - S1-6 `make test-containers` and `make check-docs` not on the PR's head: both run after the
    fix pass.
  - S1-7 `graph` projection tests assert some triples, not isomorphism with `get_graph`.
  - S1-8 `model_copy(update=)` in six new test sites (testing checklist rule 6).
  - S1-9 `architecture/data-flows.adoc` still names `list_request` (task 5.6).
  - S1-10 tasks.md 2.1 does not say `ListCursor` and `LookupPlan` come in stages 3 and 4, nor
    which task carries D-19's generator warning (noted in tasks.md).
  - S1-11 `Session.find_graphs` is not marked internal.
- **D-34 Stage 1 check: the members page's cost and two `id=` scenarios, fixed now** (the
  developer, 2026-12-02, as recommended). The checker found the page's cost wrong (3 queries
  beyond the walk in D-21, task 2.8 and `howto/reference-collections.adoc`; the code sends 4, 2
  past the end, counted as the old "2 + `limit`" was), which takes S1-3 out from under the floor;
  and no named test for the scenarios "an IRI of another class" and "an IRI given twice" of "A
  listing takes any of several IRIs". One fixer corrects the page and adds the two tests; D-21 and
  task 2.8 are corrected by the lead; one `make check-all` follows.
- **D-35 Stage 2 builders, no tester.** 3.1 with 3.2 (both edit manifest inputs, so one builder
  runs them in series and runs `make generate`; it also adds D-19's generator warning, D-33
  S1-10), then 3.3, then 3.4 with 3.5 and 3.6 (the route, its OpenAPI part, moving `id`, `fields`
  and `cursor` into shared components as D-30 says, and access), one after another in the stage's
  worktree. No adversarial tester: no task adds an invariant, a write order or concurrent writes
  (`develop/agents.adoc#challenge`); the parity scenarios of 3.3 and the access scenarios of 3.6
  guard the stage's risks (RISK-6, RISK-10). GitNexus is rebuilt by `clean` and a forced analyze
  at each stage start, since `make reindex` failed twice on this worktree (D-29).
- **D-36 A language-string label slot is the one shown** (the developer, 2026-12-02, two rounds).
  `make generate` refuses a `slot_usage` that turns the inherited plain `label` into a language
  string ("a slot keeps its range kind"); every aggregate root must include `Described`, so it
  always has the plain `label` on `skos:prefLabel`, and no second slot may use that IRI. A class
  with multilingual labels therefore has a second label slot on `rdfs:label`, and D-7's "first by
  name" would always show the plain one. The label rule (D-7, D-17) is amended: with two label
  slots, a language-string one first, else the first by name; `label_slots` answers them in that
  order. `Term` keeps `Described` and has `term_labels` (`rdfs:label`, language string,
  multivalued) beside `definition` (`rp_lookup`); a term's test data fills `term_labels`. The
  scenario "a language-string lookup slot" of `rp-metamodel` reads "whose label slot
  `term_labels`"; the developer re-signed it by this decision. (A first round chose a `Term`
  without `Described`; the generator's hard checks refused it.)
- **D-37 Upstream: a `slot_usage` annotation replaces the slot's own annotations** (found in task
  3.1). Marking an `owned` slot with `rp_summary` through `slot_usage` drops `owned`. This change
  marks only plain slots through `slot_usage` and the generation page says to mark an owned slot on
  the slot itself; the defect is filed as #715 (the developer, 2026-12-02).
- **D-38 How task 3.3 met D-6 and D-18.** The summary frame is derived from the class's generated
  frame on its first use and cached per class, not at start-up (same frame, no start-up cost for a
  class never summarised). A page of 100 frames in 17 ms median, so D-6's fallback is not used.
  `label` follows the readable-slots seam like any summary slot: a label slot the caller may not
  read gives no `label` (D-18, RISK-10). A summary sort compares IRIs and language strings by
  their text and other values natively, decided per value in SPARQL, since the plan carries no
  slot kind (D-10).
- **D-39 Stage 2 review: accepted findings** (L2+L3 pass, 7 findings, none labelled Critical).
  - **S2-1 (Warning, re-labelled Critical: the access seam of D-18 and RISK-10)** a summary page's
    sort slot is not checked against `readable_slots`; D-18 names the sort keys of summary pages.
    Fix: refuse a sort on a slot the caller may not read, as an unknown slot is refused, with a test.
  - **S2-2 (Warning, re-labelled Critical: the published contract every consumer's client is
    generated from)** a full-body listing's JSON items became `anyOf [bodies…, <Class>Summary]`;
    "The contract shows…" keeps the full-body page schema unchanged. Fix: the full-body page keeps
    its schema; a summary page is its own schema (`<Class>SummaryPage`, where stage 3 adds
    `next_cursor`), the listing's JSON answer `anyOf` the two (not `oneOf`: an empty page matches
    both, and the contract test refuses that under `oneOf`).
- **Under the floor** (stage 2 review):
  - S2-3 the gates on the PR head: `make check-all` and `make test-containers` run after the fix
    pass.
  - S2-4 `documents.py` grew by ~59 lines (D-16): within its ceiling; stated in the PR.
  - S2-5 the empty-group hazard of rdflib may also touch `_DISCOVERY` in `dependence.py`
    (follow-up 7.8); stage 4's lookup query carries the `HAVING (BOUND(?root))` guard.
  - S2-6 the summary route assembles its page in the entrypoint (follows S1-4; follow-up 7.7).
  - S2-7 the frame cache: no change needed (reviewer).
- **D-40 Stage 3 builders and its tester.** 4.1 with 4.2 and 4.3 (the cursor model, the keyset
  and its walk under writes: one invariant, never repeat or skip an item present throughout), then
  4.4 with 4.5 and 4.6 (the stream, its access and its contract), one after another in the
  stage's worktree. The riskiest task is 4.2 (it adds the keyset invariant and walks under
  concurrent writes, RISK-4): the adversarial tester runs on the diff of 4.1 to 4.3 right after
  its commit (`develop/agents.adoc#challenge`).
- **D-41 One message for a cursor of another listing or an older schema.** Both rows of the error
  matrix are the same check (the fingerprint differs), which cannot tell them apart, so both answer
  `400 bad-query` "the cursor belongs to another listing or an older schema; start again without
  it". A cursor page's `offset` counts the matches up to its position in the same request. The
  cursor's key is written as N-Triples (rdflib's `n3()` may write a triple-quoted literal). The
  cursor's OpenAPI part (the `cursor` component, `next_cursor` on the summary page) comes with
  task 4.6.
- **D-42 The tenant listing negotiates `Accept`** (stage 3, task 4.6). The PLAN said the tenant
  listing "still" refuses NDJSON; it ignored `Accept` and always answered JSON. It now calls
  `accepted_listing_type` before answering, so an `Accept` that admits neither JSON nor JSON-LD
  (NDJSON, or Turtle alone) is `406`, as HTTP says; what it answers is unchanged (JSON). The
  OpenAPI document gains the `406` on `GET /{tenant_segment}`. A client that sent such an `Accept`
  and read the JSON anyway now gets `406`; the release notes say so. The lead's decision (R-0007);
  the developer may overrule it. Each stream page runs the summary page's count, unused; a
  count-free summary walk is a later optimisation (the perf guard of stage 4 measures the stream).
- **D-43 Stage 3 tester: accepted findings** (11 tests, 43 cases, 6 failed first), decided before
  the stage's full gates so the PR opens green.
  - **T3-1 (Critical: D-10's order on the fake store, the testkit every consumer tests with)**
    rdflib evaluates the summary key `MIN(IF(isIRI(?value), …))` over an unbound `?value` to a
    bound error-text literal, so an aggregate with no value for the sort slot is not first
    ascending and last descending, and its cursor carries that text. Fix: guard `BOUND(?value)`
    inside the key expression, so an unbound key stays unbound on every store.
  - **T3-2 (Critical: a 500 on untrusted input)** a deeply nested JSON cursor raises
    `RecursionError` out of `cursor.decode`. Fix: any failure to decode a cursor is `400
    bad-query`.
  - A forged key of another datatype only narrows the caller's own page (it can read nothing
    else): accepted as D-11 says ("only moves the caller's position inside what it may read").
- **D-44 Stage 3 review: accepted findings** (L2+L3 pass, 5 findings).
  - **S3-1 (Critical: a 500 on untrusted input)** rdflib parses a key whose datatype IRI `term()`
    refuses (`}`, an escaped space), so the keyset query raised `SparqlError`. Fix: `decode` also
    renders the key through `term()`; two rows added to the tampered-cursor table.
  - Under the floor: S3-2 a `cursor` sent to a stream without `fields` is refused by the cursor's
    own check first (still 400, wording only); S3-3 the tenant listing now admits JSON-LD in
    `Accept` and answers JSON (D-42; the spec text is synced at archive); S3-4 the stream's abort is
    logged by the route and by the server (harmless); S3-5 the stream's OpenAPI still lists `limit`
    and `offset`, which it refuses (stage 4's docs task notes it).
  - The stage check (verdict fail, 3 findings): the scenario "sorted by an enum" had no test
    (Critical, added to `catalogue_stream.feature`); `inputs/amendment-493.md` still said 3 queries
    (annotated, D-34); the stream-equals-walk scenario runs on 205 books, not 450 (still crosses a
    page boundary; under the floor).
  - Pre-existing, not this change's: `test_every_json_body_is_valid_against_its_schema[POST
    /libraries/{t}/reviews]` fails when schemathesis sends a review with two invalidations of one
    entity: the 201 body gives each invalidation an `id` (a skolem IRI) that `Invalidation`'s schema
    forbids. It reproduces on `develop` at `4555e4dc8`, before any stage 3 code; filed as #729.
  - The full gates also found a test that armed a store failure by query count while the event
    relay polled on its 5 s timer: the stream feature's service now polls hourly (commits still
    wake it).
- **D-45 Stage 4 builders do not use Serena.** Serena is rooted at the main checkout in this
  session and cannot switch project, so builders read and edit by absolute worktree paths, as
  `develop/agents.adoc#serena-worktree` allows.
- **D-46 Stage 4 builders, no tester.** 5.1 with 5.2 (the lookup models, a [manifest] task, and the
  service that needs them; the builder is alone in the stage's worktree and runs `make generate`
  there), then 5.3 with 5.4 (the route, its contract and its access), then 5.5 and 5.6 in parallel
  (the perf guard in `tests/perf`, the docs and the stream's OpenAPI text: no shared file). No
  adversarial tester: lookup adds no invariant, write order or concurrent write
  (`develop/agents.adoc#challenge`); its access scenarios (5.4) and the full review guard it. The
  full review (L1, L2, L3 apart, L4 with L5) runs on this stage for the whole epic (D-32, P-0005).
- **D-47 How task 5.1 and 5.2 met D-4 and D-14.** `LookupPlan` also carries the served class IRIs
  in scope (`types`): the exact-IRI branch and every `VALUES ?type` need them, even for a class
  with no label row, and they are what keeps a comment or a type outside `type=` out. An empty
  `VALUES` block is left out of the query (rdflib refuses one), and a plan with neither candidates
  nor rows sends no query. `api/services` may not import the generated API models, so the service
  answers the summary items and `kit.lookup` builds the `LookupPage`. The first build gave the new
  slots aliases that already named other terms in the shared generated contexts (`type`, `label`,
  `iri`, `rp_path`, `items`, `kind`, `text`, `predicate`), which re-mapped existing models' RDF;
  returned to the builder (T1) with the rule that a context diff adds terms only. `LookupItem`
  now reuses the slots that already carry its wire keys (`result_iri`, `result_rp_path`,
  `result_id`, `label` with its range widened to any value, and `problem_type` for `type`, its
  description overridden: its title and `uri` range still read as a problem's type in the
  OpenAPI components, a documentation blemish only); `LookupPage` reuses `items`; the plan's
  colliding slots have no alias (`lookup_text`, `row_predicate`, `row_kind`).
- **D-48 Stage 4 build: the perf guard's numbers and the docs' reach.** The guard (task 5.5) runs
  through the in-process app on a tenant created by `POST /libraries`: the page and the stream on
  1,226 books (a route serves one class), the lookup (`text=dun`) on the four-class fixture. The
  builder's two runs: a summary page of 100, median 73 to 78 ms (p95 100 to 158 ms) against 300 ms;
  the stream, median 746 to 762 ms (p95 1,135 to 1,299 ms) against the asserted 1,045 ms, so D-22's
  number stands and the stream's p95 still misses DEC-9's 1 s (EPIC B's trigger, task 7.3); the
  lookup, median 112 to 150 ms, its guard constant 150 ms (first median) × 1.5. The route uses
  `ServiceKit.lookup`'s own `read` check, so a lookup is refused as a listing is and checked once.
  The docs task also brought `reference/http-api.adoc` and `user-manual/serve.adoc` current (both
  still said a listing is JSON or JSON-LD only); the stream pages through `catalogue.page` with a
  keyset position, counting each page (D-42's note), not through `walk` as D-13 reads.
- **D-49 The full review: accepted findings** (L1, L2, L3 apart, L4 with L5, on stage 4 and the
  epic's modules, 21 findings, none labelled Critical by its reviewer).
  - **S4-L2-2 (Warning, re-labelled Critical: a spec scenario no test can fail)** "a label hit
    before a hit on another marked slot": the marked-slot term "Zebra" also sorts after "Children
    of Dune" by its label, so a rank-4 match given rank 3 passes every test. Fix: the marked hit's
    label sorts first ("Aardvark") in the scenario and its tests.
  - **S4-L2-3 (Warning, re-labelled Critical: half of a spec scenario unproven)** "the IRI in full
    or compact": the compact form is tested only on `Lookups.candidates` with an invented IRI, never
    on a stored aggregate. Fix: one lookup of a stored aggregate by its compact IRI. The fixer
    found it cannot be written: the test app mints aggregates under `http://test/library/…`, no
    prefix of the toy context covers that base, and the toy schema is a manifest input. Taken to
    the developer with the acceptance sign-off (reword the scenario to "a compact IRI the context
    expands", which the candidates test proves, or add a prefix in a later change).
- **Under the floor** (the full review; not fixed in this change, follow-ups in tasks.md §7 where
  they need one):
  - S4-L1-1 the stream writes U+2028, U+2029 and U+0085 raw (`ensure_ascii=False`), valid JSON
    that a reader splitting on `splitlines()` cuts (follow-up 7.9).
  - S4-L1-2 the cursor's fingerprint leaves out the tenant: a cursor replayed in another tenant
    only moves the position inside what the caller may read (D-11); adding the tenant would turn
    it into the "another listing" 400.
  - S4-L1-3 the lookup's marked slots are matched by contains until `fine-grained-access` fills
    the readable-slot seam (RISK-10, accepted).
  - S4-L2-1 the gate logs were incomplete when the reviewers read them; the lead read them whole.
  - S4-L2-4 many scenarios are tied to tests by "also …" text in `scenario-map.csv`, which
    `make check-map` cannot check, and "Many aggregates are read by IRI" has no requirement row;
    the manual acceptance (6.1) is made after the merge.
  - S4-L2-5 no lookup test sends a quote, backslash or newline (`term()` escapes them).
  - S4-L3-1 `catalogue_openapi` imports the lookup parameter names from `catalogue_routes`, a
    cycle hidden by a `TYPE_CHECKING` import; the constants belong in `catalogue_openapi`.
  - S4-L3-2 the lookup's OpenAPI `limit` maximum uses `MAX_TEXT` instead of `PAGE` (both 200).
  - S4-L3-3, S4-L5-2 `Lookups` asks the readable-slot seam twice per class (`_rows` directly,
    `_Seam` later); one `_Seam` per `find` would give it one answer (before `fine-grained-access`).
  - S4-L3-4 `Lookups.plan` and `candidates` are public for tests only.
  - S4-L4-1 with `type=` naming a parent class, the label read takes the label predicates of the
    scope classes only: a served subclass that declares its own label slot would show no `label`
    (not reachable with the toy schema; follow-up 7.10).
  - S4-L4-2 a label read with no readable label predicate would render an empty `VALUES` (not
    reachable: every served root includes `Described`, D-36).
  - S4-L4-3, S4-L4-4, S4-L4-5 `Lookups` mixes planning and framing; the rank numbers and
    `"marked"` are literals in the SPARQL; `limit` accepts `int()`'s other digit forms and a
    whitespace-only `text`.
  - S4-L5-1 every stream page re-runs the listing's count and the `before` count, quadratic in the
    listing's size (D-42's note; follow-up 7.11, with EPIC B).
  - S4-L5-3, S4-L5-4 a page read through the kit repeats its session shape; the lookup's label
    could come from its first query for a single-label class.
  - The stage check (verdict pass, 2 notes): the Zitadel re-run's output saved with the gate logs;
    "the targets are missed" reworded at archive to the guard D-22 built.
- **D-50 Acceptance and the close** (the developer, 2026-12-03, each as recommended). 6.1: the
  first consumer's demo runs rdf-persistence 0.22.0, so the change is archived on the perf guard's
  numbers (`evidence/acceptance.md`) and the demo measurement is owed (follow-up 7.12). 6.2: signed
  off. S4-L2-3: the scenario "the IRI in full or compact" now says a compact IRI is matched as the
  full IRI the generated context expands it to, which the candidates test proves. D-42 kept: the
  tenant listing answers JSON to an `Accept` admitting JSON or JSON-LD and 406 otherwise, synced into
  `rp-service-api` at archive (S3-3). "The reads meet their targets" now reads per target: the guard
  asserts the recorded median × 1.2 only for the target the spike missed (D-22).

## Open Questions

None open. Resolved: the lookup default (OQ-1, Q-13, D-5, D-14), the `rp-lookup` route (OQ-2,
Q-14, D-14), the empty `fields=` (OQ-3, Q-15, D-8), the aborted stream (OQ-4, lead, D-13), the
lookup label's languages (OQ-5, Q-16, D-17: every value as the body shows it, no `lang`). Round 5:
D-15 checked (Q-17), cursors on summaries only (Q-18), the readable-slot seam (Q-19), DEC-10
unchanged (Q-20). Round 7: jena-text timed by the spike only (Q-23). Round 8 ([D-21](#d-21), #493): the slice
read through the port (Q-24), with the caller's hidden graphs (Q-25), each member keeping its
whole graph (Q-26).
