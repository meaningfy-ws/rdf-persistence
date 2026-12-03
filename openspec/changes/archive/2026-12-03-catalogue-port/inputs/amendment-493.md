# Amendment #493: a members page reads its slice in one query (2026-12-01)

Detail behind [D-21](../design.md#d-21) and task 2.8; the issue is in
[seeds/rdf-persistence-493.md](seeds/rdf-persistence-493.md); the owner's questions are round 8 of
[qa.md](qa.md). Read against `docs/catalogue-port-epic` on 2026-12-01.

## What the route does today (checked in the code)

`DocumentApi.members` (`api/entrypoints/router.py:286-326`), inside one `kit.session`:

1. `_require_stored(session, iri)`: one `heads` query for the collection (404 when it is not of the
   route's class).
2. `collaboration.members(iri, deep=deep)`: the walk (one read per readable nested collection) and
   the access decision. Each member is kept only when `AccessRules.may(…, READ)` lets the caller
   read it (`reference_collections.py:382`); `may` is `require`, so a read Prohibition already
   removes a member here. `member_iris` is sorted by IRI; `hidden_count` counts the named members
   left out.
3. `session.heads(member_iris)`: one query; the members with a stored aggregate, **in IRI order**
   (`session.py:876`). `total = len(stored)`.
4. For each head of `stored[offset : offset + limit]`: `session.get_graph(head_iri)`, one query
   each; `NotFound` (deleted since step 3) skips the item; the item is rendered with
   `documents.rendered_class(head.head_types)` and the graph IRI `get_graph` gives, which is
   `graph_iri(root)` (`session.py:700-706`).

Cost: 2 + `limit` queries beyond the walk (50 by default, 200 at most). The order the route promises
is IRI order (`rp-service-api` "The router serves a collection's members": "ordered by IRI";
archived design F-1, F-3). Access is the walk's; `get_graph` checks none. No tenant `read` is
needed: the gate checks `read` on the collection, so a caller whose grants are on the collection
and its members only gets its page.

## What changes (D-21)

Step 4 becomes one read through the Catalogue, after stage 1 has `ListPlan.iris` (task 2.1),
`VALUES ?root` in `_MATCHING` (D-9, task 2.4) and `Session.page` running through the port (task
2.3):

- `members_plan(heads, hidden) -> ListPlan`, a function in the new `persistence/services/catalogue.py`
  (D-16): `iris` = the slice's IRIs; `targets` = the sorted union of the slice's `head_types` (every
  type, served or not, so an item of no served class still reaches `rendered_class` and its 500
  `StoredDataInvalid` as today); `target` = the first of them; `limit` = the slice's length;
  `offset` = 0; no sort (IRI order); `hidden_graphs` = `rules.hidden_graphs(caller, access)` (Q-25);
  `projection` = `graph` (D-4, Q-26).
- The `graph` projection (in `SparqlCatalogue`, task 2.8): the page's roots are matched as for a
  body page (`_MATCHING` with `VALUES ?root`), then
  `SELECT DISTINCT ?root ?s ?p ?o WHERE { { <page subquery> } GRAPH ?graph { ?s ?p ?o } }`, one row
  per graph and triple, decoded into one rdflib `Graph` per root. It sends no count. This is the
  shape `READ_GRAPHS_WITH` (`session.py:249-255`) already uses, and it gives each root exactly what
  `READ_GRAPH` (`session.py:151`, `get_graph`) gives: every triple of its named graph.
- The route calls the session's Catalogue (the one `Session.page` delegates to, D-2) once, keys the
  items by root, then walks the slice **in the heads' order**, as today: an IRI with no item (deleted
  since the heads were read, or hidden) is skipped, exactly as `NotFound` is skipped today. Each item
  renders with `graph_iri(root)` and `rendered_class(head.head_types)`, as today.
- An empty slice (a page past the end) sends no page query, as it sends no `get_graph` today.
- `total`, `limit`, `offset` and `hidden_count` stay those of steps 2 and 3. The read counts nothing
  (DEC-8 holds), and the route's `hidden_count` remains the walk's, as before.
- No tenant `read` check is added: the port has none (the checks live in the kit and the routes);
  the members route keeps its gate on the collection.
- The description of `ListPlan.targets` widens (D-4) so the members plan uses the model as
  described.

### Why not the body projection (gate run 3, gap A)

The body projection is the listing CONSTRUCT, decoded by `items_of`. `_by_listed_graph`
(`listing.py:580-587`) keeps one `listedIn` graph per subject, so a subject stated in two listed
graphs goes to one item only; `tests/unit/persistence/test_listing_query.py:378`
(`test_a_subject_stored_in_two_listed_graphs_goes_to_one_item_only`) pins it. Today's members route
gives each member its whole graph through `get_graph`. Through the body projection, a member whose
graph states a subject another member of the page also states would lose those triples.

How often two aggregates share a subject in this toolkit:

- Through the HTTP write path, never: a create may not name its parts (`aggregates.py:224-225`);
  a replace may name only parts its own stored graph already holds (`_require_own_parts`,
  `aggregates.py:424-426`); nested parts must sit inside the root (`documents.py:630-641`); every
  subject must be reached from the root through owned-part slots (`_refuse_strays`,
  `documents.py:643-648`); part IRIs and skolem IRIs are minted under the aggregate.
- Through the `Session` directly, yes: `add_graph` takes any triples whose root passes the type
  check (the test above writes one); so can a migration or a direct store load. So: rare, but
  possible, and the repository tests it.

Hence Q-26 recommends the `graph` projection: identical by construction, one query, no new
mapping, and the shape already exists in `READ_GRAPHS_WITH`.

Cost after: 4 queries beyond the walk (2 for a page past the end), whatever `limit` (corrected by
D-34; this input first said 3).

## Why the behaviour cannot change

| Property | Today | After | Why equal |
|---|---|---|---|
| Items | slice members with a graph | slice members in the answer | The plan matches every slice IRI with a registry entry and one of its own types; `heads` answered the same registry entries |
| Order | heads' order (IRI) | heads' order (IRI) | The route iterates the slice, not the answer |
| Bodies | every triple of the member's graph (`READ_GRAPH`), rendered | every triple of the member's graph (`graph` projection, rows per graph), rendered | Both read all of `GRAPH ?graph { ?s ?p ?o }` for that one graph; a subject shared with another member stays in both. Not so through the body projection (the listing CONSTRUCT gives a shared subject to one item only, `listing.py:580-587`): see "Why not the body projection". Task 2.8 asserts it per item, with a shared subject (RISK-11) |
| Access | the walk's (`may`, Prohibition included) | the walk's, then `hidden_graphs` (Prohibitions only) | `hidden_graphs` ⊆ what `may` already refused, from the same `CallerAccess` |
| `total`, `hidden_count` | heads, walk | heads, walk | unchanged |
| Deleted between heads and graph read | skipped | skipped | absent from the answer |

## How a test proves "one query for the page"

Tier `tests/unit` (`tests/unit/api/test_collection_members_route.py`, where the route's tests run on
the in-process app over the `FakeStore`, which records every query in `store.sent("query")`; the
precedent is `test_the_queries_of_a_request_grow_by_one_for_each_ruled_collection_of_the_class` in
`tests/unit/api/test_collections_route.py`). Positive: on the deep `root` of five books, the queries
a request sends are the same number for `limit=1` and `limit=5` (the walk's count does not depend on
`limit`, so any growth would be per-item reads). Negative: `offset=50` (empty slice) sends exactly
one query fewer than `limit=5` (no page read). A spy that counts `Session.get_graph` calls would
prove only that one method is gone; counting store queries proves the cost.

The tests task 2.8 names, each failing first:

| Test | Tier | Proves |
|---|---|---|
| `test_a_members_page_sends_as_many_queries_for_one_item_as_for_five` | unit | one query for the page, whatever `limit` |
| `test_a_page_past_the_end_reads_no_graphs` | unit | an empty slice sends no page query (one fewer) |
| `test_two_members_sharing_a_subject_each_keep_it` | unit | two books of one shelf, each graph written through the `Session` with the same extra subject (as `test_listing_query.py:378` does): both member items hold it, as their reads do. Fails on the body projection |
| `test_each_member_item_is_the_document_its_read_answers` | unit | each item equals `GET …/{rp_path}/{id}`'s JSON (RISK-11) |
| `test_a_reader_granted_only_the_collection_and_members_gets_its_page` | unit | no tenant `read` needed, as today |
| `test_the_graph_projection_gives_each_root_its_whole_graph` | integration (Fuseki) | the `graph` projection's SELECT on a real store, shared subject included |

## Tests the amendment moves or rewrites

- `test_a_member_deleted_between_the_heads_and_its_graph_is_skipped` (same file): its
  `DroppingSession` drops `b2` in `get_graph`, which the route no longer calls. Rewritten so the
  dropping session removes `b2` from the Catalogue's answer (or deletes `b2` from the store before
  the slice read runs). Lane: unit, as now; it still proves that a member deleted between the heads
  and the graph read is skipped and `total` stays the heads'.
- Every other test of the members route (unit `test_collection_members_route.py`,
  `test_member_page.py`, `test_collection_members_attack.py`; feature
  `test_collection_members.py`, `test_member_reads_for_jobs.py`; integration
  `tests/integration/api/test_router.py` deep paging on Fuseki) passes unchanged: that is the parity
  proof (items, order, totals, access).

## Attack (counterexamples)

- **A slice mixing classes** (a shelf's own members: two books and a shelf). A plan with one
  class's family would drop the shelf. `targets` is the union of the slice's types. Covered by
  `test_a_shelfs_own_members` unchanged.
- **A member of no served class.** A `targets` restricted to served classes would silently drop it
  where today it fails with 500. `targets` takes every head type.
- **An aggregate-only grantee.** A tenant `read` check inside the read would refuse a page it gets
  today. The port checks nothing; the route's gate stays. Task 2.8 adds the case.
- **Order of the answer.** `items_of` re-sorts in Python; if it ever disagreed with the heads'
  SPARQL IRI order, the page would reorder. The route iterates the slice, so it cannot.
- **A slice of 200 IRIs.** The `id=` cap of 50 (D-9) is in `list_parameters` (HTTP); the plan
  model has no cap, so 200 pass. The query body is POSTed to the store; no request-line limit.
- **Bodies differ.** Found by gate run 3: through the body projection a subject shared by two
  members goes to one item only. Answered by the `graph` projection (Q-26); RISK-11's test holds a
  shared subject.
- **Stage order.** The route needs 2.1, 2.3 and 2.4; task 2.8 comes after them.
