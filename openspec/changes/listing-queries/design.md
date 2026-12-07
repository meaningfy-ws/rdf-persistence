# Design: listing-queries

Derives from: EPIC `listing-queries` (proposal.md), DEC-1 to DEC-9. Anchors are `develop` at
833c95d93; B7 (`typed-ts-client`) stage 2b lands first (DEC-8), so task 0.1 re-reads every anchor.

## Context

A listing is one path for every answer (`document_api.py` `DocumentApi.listing`):
`http_list_request` (query string → `ListRequest`) → `Listings.plan` (→ `ListPlan` of typed
`Condition`s) → `plan_terms` (`listing_query.py`: `condition_patterns` and `_asked_roots`) →
one of the full page (`listing_query`, `PAGE_BY_IRI` / `PAGE_BY_SLOT`), the summary keyset page
(`catalogue_routes.summary_listing`, `sparql_catalogue.py` `_SUMMARY`, `_KEYED_BY_SLOT`) or the
stream (`catalogue_routes.stream_listing`, which pages by the summary keyset, never by `walk`:
`walk` refuses a sorted plan). The cursor's `fingerprint`
(`cursor.py`) hashes the plan's conditions, `iris` and sort. So a change in `list_request`,
`Listings` or `plan_terms` reaches every answer at once; the templates are the only per-answer
parts.

Facts the design rests on:
- `list_request` makes one `Filter` per value; `Listings.plan` makes one `Condition` per filter;
  `_root_patterns` renders each equality as its own triple pattern, so repeats AND today.
  `Session.find` builds its `ListRequest` from `find_filters.filters`, never from `list_request`.
- `_tracking_triples` writes `created` and `modified` about the graph IRI `<root>/graph`, inside
  the graph; a create writes `created` only, an update adds `modified` (`transaction.py:131`,
  `:180`); `listable_slots` drops bookkeeping slots, so `_sort` and `checked_fields` refuse them.
- The listing route receives a `CallerAccess` from `gate.tenant(Action.READ)`, not an
  `Authorised` (`aggregate_routes.py:86-94`); `Gate.authorised(caller, access, target)`
  (`auth.py:74`) is the one place an `Authorised` is built, and `kit.authorise(checked, iri,
  action)` checks a further aggregate (`NotFound`, `Forbidden`).
- `list_parameters` imports `list_request`, and `listing` imports `list_request`: shared
  constants live in `list_request.py` to avoid a cycle.
- `Collaboration.members(iri, deep)` decides `read` on the collection (`NotFound`, `Forbidden`),
  raises `BadQuery` for a non-collection and `LookupError` when the schema has no collections, and
  returns the readable members (named, by rule, deep).

## D-1 Any of several values (DEC-1, DEC-2)

`list_request` groups equality filters by parameter name: a name whose distinct values are one
gives a plain `Filter` as today (`genre=a&genre=a` included); more than one gives one `Filter`
with `any_of` = the distinct values, sorted, and `value = any_of[0]` (new multivalued slot
`filter_any_of`), so the same query in another order plans, and fingerprints, the same. More than
50 distinct → `BadQuery`. The bound `MAX_VALUES = 50` moves to `list_request.py`;
`list_parameters.MAX_IRIS` becomes an alias of it (no import cycle). Contains and `absent` names
are not grouped. `find_filters.filters` is untouched, so `find` keeps AND.

`Listings._filtered` types every value of `any_of` with `typed_value` (path and `expand_iri` as for
one value) and gives a `Condition` with `any_of` (new slot `condition_any_of`, the typed values'
lexical forms; `reference` and `datatype` shared, since one slot types them all).

`condition_patterns` renders a condition with `any_of` as
`FILTER EXISTS { ?root <p> ?v_n . VALUES ?v_n { <t1> <t2> } }` (for a path, on the last hop,
inside the hop nesting `_path_patterns` already builds). `VALUES` joins on RDF term equality, as a
single equality's triple pattern does (`IN` would compare values: `1` would match `1.0`); EXISTS
keeps one row per root (the `label~=` precedent). The rule reader and the commit guard never get
`any_of` (DEC-2); `condition_pairs` raises `ValueError` on a condition with `any_of`, so an AND
reader can never use only its first value.

`fingerprint` includes `any_of` (already sorted).

## D-2 The stamps as sort keys and fields (DEC-3, DEC-4)

`STAMPS = {"created": v.CREATED, "modified": v.MODIFIED}` (one constant, in `list_request.py`,
beside `sort_keys`, which needs it; `listing.py` and `summaries.py` import it).

- **Sort.** `Listings._sort`: a key whose name is a listable slot resolves as today (the slot wins,
  spec); else a name in `STAMPS` gives that predicate and `ListPlan.sort_on_graph = True` (new
  boolean slot `plan_sort_on_graph`). `plan_terms` passes `sort_subject` (`?graph` or `?root`),
  used in `PAGE_BY_SLOT` and `_KEYED_BY_SLOT` (`GRAPH ?graph { $sort_subject $p_sort ?value }`).
  A create writes no `modified`, so a `modified` sort reads
  `OPTIONAL { ?graph <modified> ?m } OPTIONAL { ?graph <created> ?c } BIND (COALESCE(?m, ?c) AS ?value)`:
  a never-changed aggregate is ordered by its creation time. `items_of`'s `_order_key` reads the
  same on `graph_iri(root)` (modified, else created) when `sort_on_graph`. `sort_keys` (the
  OpenAPI enum) adds the four keys. `checked_sort` needs no change: it already passes a name that
  is no listable slot (TC-5 proves it). `fingerprint` includes `sort_on_graph`.
- **Fields.** `checked_fields` accepts a name in `STAMPS` that is not a listable slot. The summary
  plan is built in `catalogue_routes.py` (`_SummaryRead`, `summary_predicates=` at l.93); it also
  sets the new plan slot `plan_summary_stamps` (the stamp predicates asked, sorted).
  `summary_predicates` keeps the model's predicates. `_SUMMARY` gets one more branch,
  `UNION { ?graph ?p ?o VALUES ?p { $stamps } }` inside `GRAPH ?graph`, its rows bound to the
  item's `?root`, rendered only when `summary_stamps` is non-empty (an empty `VALUES` is refused
  by some engines). `summaries.py` (`item_of`, `item_keys`) maps the two predicates to the keys
  `created` and `modified` as `xsd:dateTime` lexical forms; an item never changed has no
  `modified` key (only the sort falls back to `created`). `fingerprint` includes
  `summary_stamps` (another `fields` voids a cursor). The OpenAPI summary item gains two optional
  `date-time` properties.
- **Filters.** Nothing changes: a stamp is not listable, so `created=` stays `400 bad-query`.

## D-3 Held by a collection (DEC-5 to DEC-7)

- **Request.** `list_parameters` reserves `held_by`, `not_held_by`, `deep` (beside `id`,
  `fields`, `cursor`), refuses each given twice, `deep` other than `true`/`false`, `deep`
  without either filter, and a value that is not an absolute or compact IRI (`_absolute`, as for
  `id`). `ListRequest` gains `held_by`, `not_held_by` (expanded IRIs) and `held_deep`.
- **Plan.** `Listings.plan` copies the three to `ListPlan` (`plan_held_by`, `plan_not_held_by`,
  `plan_held_deep`) for the fingerprint (DEC-7), and leaves the resolved sets `held_iris` and
  `excluded_iris` (new, not fingerprinted) unset.
- **Resolution.** In `DocumentApi.listing`, after the plan and before the answer is chosen, a
  helper `held_plan(kit, caller, access, plan)` (new module
  `api/entrypoints/listing_membership.py`, so `document_api.py` stays under its size bound), per
  given filter: `checked = kit.authorise(Gate.authorised(caller, access, access.tenant), iri,
  Action.READ)` (the tenant `read` the route's gate already checked; `kit.authorise` answers
  `NotFound` or `Forbidden` for the collection, as the members route's gate does), then
  `kit.collaboration(checked)` and `members(iri, deep=…)`; it returns `plan.replaced(held_iris=…,
  excluded_iris=…)`. `LookupError` (no collections) → `BadQuery`; `BadQuery` (not a collection)
  and `StoredDataInvalid` pass through. No `Authorised` is built by hand.
- **Query.** `plan_terms` adds `_asked_roots(held_iris)` when `held_iris` is not `None` (an empty
  membership keeps nothing; with `id`, the two `VALUES` join, which intersects), and
  `FILTER (?root NOT IN (<e1>, …))` when `excluded_iris` is non-empty. Every answer gets them
  through `plan_terms`.
- **Cursor.** `fingerprint` hashes the three as sent, `held_deep` as a bool (`deep=false` and no
  `deep` hash the same); a later page re-resolves the membership, and
  the keyset position stays valid since it orders by key and IRI, not by membership.
- **OpenAPI.** The three parameters on every listing when a served class is a collection (the
  `has_collections` flag the router already computes).

## Worked example

Books a, b, c, d; shelf X names a and holds b by its rule `genre=poetry`; sub-shelf Y of X names
c; the caller may not read d.

| Query | Resolved | Page |
|---|---|---|
| `genre=fiction&genre=poetry` | one condition, `any_of` [fiction, poetry] | the books of either genre |
| `not_held_by=X` | `excluded_iris` = {a, b, Y} | c (Y is a shelf, not listed as a book; d hidden) |
| `not_held_by=X&deep=true` | {a, b, c} (Y is structure) | none |
| `held_by=X&sort=-created&fields=created` | `held_iris` {a, b, Y}, `sort_on_graph` | b, a (newest first) with their `created` |
| `sort=-modified`, b never changed | b ordered by its `created` | by `COALESCE(modified, created)` |

## Anti-patterns

| Do not | Because | Instead |
|---|---|---|
| Group repeats in `Listings.plan` or `find_filters` | `find` and rules would turn OR (DEC-2) | group in `list_request` only |
| Render `any_of` as `VALUES ?v` outside `EXISTS` | a root holding two values counts twice | `VALUES` inside `FILTER EXISTS` |
| Render `any_of` with `FILTER IN` | value equality: `1` matches `1.0`, unlike one equality | `VALUES` (term equality) |
| Build an `Authorised` by hand for `held_by` | the collaboration trusts it unchecked | `Gate.authorised` then `kit.authorise` |
| Read the stamps on `?root` | they are about the graph IRI | `sort_subject` / the stamp branch on `?graph` |
| Add the stamps to `summary_predicates` | the predicates are read on `?root` and checked against the model | a separate `summary_stamps` slot |
| Fingerprint `held_iris` | a membership change voids every open cursor | fingerprint the parameters as sent |
| Import `collaboration` in `persistence/services` | breaks the layer contract | resolve in the API entrypoint |
| Evaluate a rule in the listing | two meanings of a rule | `Collaboration.members` only |

## Error matrix

| Input | Answer | Test |
|---|---|---|
| 51 distinct values of one equality parameter | 400 `bad-query` | TC-1 |
| `genre=a&genre=a` | one plain filter, no `any_of` | TC-1 |
| `genre=b&genre=a` then a cursor sent with `genre=a&genre=b` | 200, next page | TC-8 |
| a `Condition` with `any_of` given to `condition_pairs` | `ValueError` | TC-2 |
| `sort=-modified`, an aggregate never changed | ordered by its `created` | TC-5, TC-6 |
| one of several values ill-typed | 400 `bad-query` | TC-2 |
| `created=…` as a filter | 400 `bad-query` | TC-6 |
| `fields=creator` | 400 `bad-query` naming it | TC-7 |
| `sort=created` on a class with a listable slot `created` | the slot's order | TC-5 |
| `held_by` given twice, or not an IRI | 400 `bad-query` | TC-9 |
| `deep=yes`, or `deep` alone | 400 `bad-query` | TC-9 |
| `held_by=<a book>` | 400 `bad-query` (`members` refuses) | TC-11 |
| `held_by` on a schema without collections | 400 `bad-query` | TC-11 |
| `held_by=<nothing>` / a collection the caller cannot see | 404 (DEC-10) | TC-11 |
| a collection the caller may see, not read | 403 (DEC-10) | TC-11 |
| `fields=isbn` cursor sent with `fields=isbn,created` | 400 `bad-query` | TC-8 |
| `deep=false` cursor sent with no `deep` | 200, next page | TC-8 |
| a member added between two cursor pages | 200, next page | TC-12 |
| an empty membership with `held_by` | 200, empty page, total 0 | TC-10 |
| a stored rule of the collection the schema no longer accepts | 500 `stored-data-invalid`, as the members route | TC-11 |

## Risks

- **RISK-1** A large collection makes a long `VALUES` / `NOT IN` and a slow walk on every page.
  Likelihood medium (test-data collections grow), impact a slow page, not a wrong one. Accepted
  (DEC-6); measured by TC-13 (about 1,000 members, Fuseki): the time is recorded in the stage PR;
  above one second per page, a follow-up issue for a cap or a SPARQL form goes to the owner.
- **RISK-2** B7 2b changes the listing route, `list_parameters.py` and the cursor before this
  starts (DEC-8). Likelihood high, impact rework of anchors only. Mitigation: task 0.1 re-reads
  the anchors and amends this design before any brief.
- **RISK-3** A client relied on AND of repeats (DEC-1). Likelihood low (the first consumer sends
  one value), impact silently wider pages. Mitigation: a **BREAKING** CHANGELOG entry with the
  migration (send one value, or use `Session.find` with a list).
- **RISK-4** A consumer slot named `held_by`, `not_held_by` or `deep` can no longer be filtered on
  over HTTP. Likelihood low; accepted as for `id`, `fields` and `cursor` (the spec says it).
- **RISK-5** `members` keeps the members the caller may `read` (`policy.may`), while the listing
  hides the graphs `visible_graphs` hides. If the two ever disagree (a relation role), a member
  the caller can list but `may` refuses would show under `not_held_by` and be missing under
  `held_by`. Likelihood low (one policy answers both), impact a wrong page, no leak (the caller
  can read the collection that names it). Mitigation: TC-11 asserts, on the toy policy, that the
  hidden member is absent from both listings; a divergence found later is a follow-up.
- **RISK-6** A naive and an aware stamp in one tenant (an injected clock) make the keyset `<`
  undefined between them. Likelihood very low (the session's clock is aware); accepted.

## Tests

Tiers per `develop/testing.adoc`; the toy schema's books and shelves.

| TC | Tier, file | Proves |
|---|---|---|
| TC-1 | unit, `tests/unit/persistence/test_list_parameters.py` (its `list_request` cases) | repeats grouped into `any_of`, sorted, `value = any_of[0]`; one distinct value stays plain; contains and `absent` not grouped; 51 refused |
| TC-2 | unit, `tests/unit/persistence/test_listing.py` | `any_of` typed per value (one bad → `BadQuery`), the `EXISTS … VALUES` pattern, on a path's last hop; `condition_pairs` refuses `any_of` |
| TC-3 | unit (routes), `tests/unit/api/test_listing_routes_read.py` | the spec's any-of scenarios; the row `authors=Herbert&authors=Joyce` now `["Dune", "Ulysses"]` |
| TC-4 | unit, `tests/unit/access/test_session_find.py` | T-19 unchanged (find keeps AND) |
| TC-5 | unit, `test_listing.py`, `test_summaries.py` | stamp sort keys, `sort_on_graph`, a listable `created` wins, `checked_sort` passes the stamps, the `COALESCE` template |
| TC-6 | unit (routes), `test_listing_routes_read.py`, `test_listing_cursor.py` | sort by `±created`, `±modified` (a never-changed aggregate by its `created`) on full, summary and stream (`stream_listing`); `created=` refused |
| TC-7 | unit, `tests/unit/api/test_summaries.py` | `fields` takes the stamps, refuses `creator`; a never-changed item has no `modified` |
| TC-8 | unit, `tests/unit/persistence/test_cursor.py` | fingerprint: repeats in either order equal, `sort_on_graph`, `summary_stamps`, the three membership parameters (`deep` absent = false), not `held_iris` / `excluded_iris` |
| TC-9 | unit, `tests/unit/persistence/test_list_parameters.py` | the membership parameters' refusals |
| TC-10 | unit, `test_listing_query.py` | `held_iris` and `excluded_iris` patterns, empty and with `id` |
| TC-11 | unit (routes), `tests/unit/api/test_listing_membership.py` (new) | the spec's held-by scenarios, 404, 403, 400, 500; RISK-5's hidden member absent under both filters |
| TC-12 | unit (routes), same file | a cursor across a membership change |
| TC-13 | integration, `tests/integration/store/test_listing_queries_fuseki.py` (new) | the templates on Fuseki (`VALUES` inside `EXISTS`, `NOT IN`, the stamp branch, the `COALESCE`), and RISK-1's timing |

Existing tests changed: only TC-3's row (a deliberate break). No test is moved.
