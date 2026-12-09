# Design: listing-queries

Derives from: EPIC `listing-queries` (proposal.md), DEC-1 to DEC-10. Anchors were `develop` at
833c95d93; task 0.1 re-read them at 05e3f4503 (B7 stage 2b merged, task 2.6 included):
§ Anchors re-read at 0.1 below wins where it differs from the text before it.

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

## Anchors re-read at 0.1 (develop 05e3f4503)

B7 2.6 gave the full listing a keyset page and moved the keyset templates out of the catalogue
(39742f786). What changed for this design, and the lead's decisions on it (the owner may overrule):

- **Full page path.** `DocumentApi.listing` (l.104) is unchanged in shape: plan, then stream,
  summary or full page. The full page is now `SparqlCatalogue._bodies` → `_BODY_PAGE`, a keyset
  page like the summary (`_summaries` → `_SUMMARY`) and the stream. All three order through
  `KEYED_BY_SLOT` (`keyset_query.py`, not `sparql_catalogue._KEYED_BY_SLOT`). `PAGE_BY_SLOT`
  (`listing_query.py`) now serves only the IRI and graph projections and `construct`.
- **`items_of` has no production caller** (tests and `construct` readers only). D-2's
  `_order_key` change stays (it keeps `construct` + `items_of` consistent), at its size.
- **D-4 (new) The sort value is one listing term.** Both `KEYED_BY_SLOT` and `PAGE_BY_SLOT` hold
  `OPTIONAL { GRAPH ?graph { ?root $p_sort ?value } }`, and `$p_sort` has no other use. A stamp sort
  needs another subject (`?graph`) and, for `modified`, the `COALESCE`. So `ListingTerms.p_sort`
  is replaced by `sort_value` (a `SparqlTerm`, the pattern that binds `?value`), built by
  `plan_terms`: for a slot `OPTIONAL { GRAPH ?graph { ?root <p> ?value } }`, for `created`
  `OPTIONAL { GRAPH ?graph { ?graph <created> ?value } }`, for `modified`
  `OPTIONAL { GRAPH ?graph { ?graph <modified> ?m } } OPTIONAL { GRAPH ?graph { ?graph <created> ?c } } BIND (COALESCE(?m, ?c) AS ?value)`.
  The two templates read `$sort_value`; no `sort_subject` term. `rp_schema_templates.yaml` is a
  manifest input (the `schema/services/generated/templates` manifest), so task 1.1 edits it with
  the four slots: 1.1's regenerated diff is the four slots plus `p_sort` → `sort_value`.
  `vocabulary.listing_terms` takes `sort_value` in place of `sort`. Rejected: keep `p_sort` and add
  `sort_subject` (two terms for one pattern, and no place for the `COALESCE`).
- **D-5 (new) `listing.py` is split before it grows.** It is at 352 of its ceiling 353
  (`test_module_size.CEILINGS`, "a listed module may not grow"), and D-1 and D-2 add code to it.
  Task 1.2 first moves the condition functions (`_refuse_lang_string`, `typed_value`, `_condition`,
  `_term`, `condition_pairs`, `_path_patterns`, `condition_patterns`, `_root_patterns`, l.51 to
  l.161) to a new `persistence/services/listing_conditions.py`, bodies unchanged, its importers
  (`listing_query`, `aggregate_reads`, `commit_state`, the tests) updated, a `layout_table.py` row
  added, and `listing.py` removed from `CEILINGS` (about 240 lines); then the behaviour. Rejected:
  raising the ceiling (the guard forbids it).
- **`cursor._condition_order`** sorts conditions without `any_of`; two conditions equal but for
  `any_of` would keep the query's order. Task 1.2 adds `any_of` to the order key; `fingerprint`
  already dumps it (`model_dump`, `exclude_none`).
- **`_SUMMARY`** is in `sparql_catalogue.py` (l.53, 274 lines: the stamp branch fits under 300);
  `_SummaryRead` sets `summary_predicates` at `catalogue_routes.py` l.92; `MAX_IRIS` is
  `list_parameters.py` l.21. Unchanged otherwise.
- **D-6 (owner, 2026-12-07, re-plan) Repeats are grouped in `http_list_request`**, not in
  `list_request`. `list_request` is CRITICAL only because `page_request` reuses it for seven routes
  that refuse every filter; the class listing (`DocumentApi.listing` → `http_list_request`) is the
  one HTTP path with filters. So `list_request` and `page_request` keep today's code: after
  `list_request(rest)`, `http_list_request` replaces the equality filters of a name with more than
  one distinct value by one `Filter` with `any_of` (sorted, `value = any_of[0]`), refusing more than
  `MAX_VALUES`; contains and `absent` are not grouped. This supersedes D-1's first paragraph's
  place (not its rules). `list_parameters.py` is a manifest input, so task 1.2 runs `make generate`
  in the stage worktree (it builds alone, wave B).
- **D-7 (owner, 2026-12-07, re-plan) Any-of conditions have their own plan slot.**
  `Listings._filtered` gives a filter with `any_of` a `Condition` with `any_of` (typed as D-1
  says), and `Listings.plan` puts it in `ListPlan.any_of` (`plan_any_of`), never in `conditions`.
  A new function `any_of_patterns(variable, conditions, hidden)` in a new module
  `persistence/services/any_of_patterns.py` renders each as
  `FILTER EXISTS { ?root <p> ?v_n . VALUES ?v_n { … } }`, for a path inside the hop nesting
  (`hop_patterns`, as `_path_patterns` builds it, repeated there). `plan_terms` joins it after the
  condition patterns. So `condition_patterns`, `condition_pairs`, `_path_patterns`, the commit guard
  (`commit_state`), `aggregate_reads` and the rule reader do not change and cannot receive an any-of
  condition: DEC-2 holds by construction, and D-1's `ValueError` in `condition_pairs` is dropped.
  `fingerprint` adds `any_of` (sorted as the conditions are). `plan_terms` changes only by addition:
  the query-text golden (`tests/unit/migrations/golden/term_models_sparql.json`) must stay
  unchanged through the stage, which proves no existing query moved. Rejected: the `any_of` branch
  inside `condition_patterns` (touches the HIGH symbol the commit guard shares).
- **D-5 amended by D-7:** room in `listing.py` is made by moving `_refuse_lang_string` and
  `typed_value` (l.51 to l.83) to a new `persistence/services/typed_values.py` (bodies unchanged,
  importers and a `layout_table.py` row updated), not the condition functions, so
  `condition_patterns` is not moved either. If that does not bring `listing.py` under 300, it stays
  in `CEILINGS` at its new, lower count.
- **Impact at 0.1** (worktree index): `list_request` CRITICAL (2 direct, 7 flows: every listing,
  members, referrers, transitions, threads); `condition_patterns` HIGH (3 direct: `plan_terms`,
  `aggregate_reads`, `commit_state`); `plan_terms` HIGH (2 direct: catalogue `page`, `walk`);
  `Listings.plan` LOW (lower bound: 3 untyped call sites); `fingerprint` LOW; `checked_fields` LOW;
  `items_of` no production caller.

## Anchors re-read at 2.0 (develop b552fd2cf)

Stage 1 merged (#962). What stage 2 rests on, and the lead's decisions (the owner may overrule):

- **Paths.** `http_list_request` (`list_parameters.py` l.150; `ID, FIELDS, CURSOR` l.21, `_absolute`
  l.27, `_split` l.76) takes the three new reserved names. `DocumentApi.listing` (l.104) builds the
  plan at l.123; `held_plan` goes right after it, before the stream, summary and full branches, so
  all three answer the resolved plan. `has_collections` is computed once in
  `route_assembly.py` l.194 and passed to `add_aggregate_routes`; the listing's query parameters
  are declared through `catalogue_openapi.py` / `filter_openapi.py`. `fingerprint` (`cursor.py`
  l.125) adds a key only when set (stage 1's rule): `held_by`, `not_held_by` when given,
  `held_deep` only when true, `held_iris` and `excluded_iris` never.
- **Impact at 2.0** (worktree index): `plan_terms` HIGH (2 direct: catalogue `page`, `walk`; as at
  0.1, edited by addition only, inside the plan); `Listings.plan` LOW (lower bound: 3 untyped call
  sites); `fingerprint`, `http_list_request`, `DocumentApi.listing`, `_asked_predicates`,
  `_path_patterns` LOW.
- **D-8 (new) Room in `listing.py`** (334, at its ceiling): the hop-nesting loop of F8 is lifted
  into one helper, `nested_hops`, the public form of `any_of_patterns._nested` taking the hop
  variables' prefix; `listing._path_patterns` calls it (prefix `{variable}_p{n}`), `any_of_patterns`
  too (`{variable}_a{n}`). The query text does not move (`term_models_sparql.json`,
  `test_listing.py` and `test_any_of_patterns.py` unchanged). Then 2.2 adds the three plan slots;
  `listing.py` ends at or under 334 and its `CEILINGS` entry is set to its final count, never
  raised. Not beside `core.domain.sparql.hop_patterns` as F8 proposed: that module is a manifest
  input (`library_interface.READING`) and over the limit itself. `split_any_of` stays in
  `any_of_patterns.py` (moving it back costs `listing.py` lines); F8's second half stays a
  follow-up.
- **D-9 (new) The scope guard reads no membership slot.** F1's rule is for a plan slot that names
  predicates; `held_by`, `not_held_by`, `held_iris` and `excluded_iris` name aggregates, and the
  members are already those the caller may read (`Collaboration.members`). A held listing still
  enumerates the tenant (`require_listing`) and still gets the hidden graphs (`_hiding`), which
  2.2 asserts in `test_guarded_catalogue_slots.py`; `_asked_predicates` is unchanged.
- **2.1 is built by a builder**, alone in the stage worktree (P-0063, as 1.1 was); it runs
  `make generate` there. The stage starts with `make reindex-graph`, not `make reindex`.

## D-1 Any of several values (DEC-1, DEC-2)

(Where it happens is superseded by D-6 and D-7 in § Anchors: `http_list_request` groups, the plan
keeps any-of conditions in `ListPlan.any_of`, `any_of_patterns` renders them, `condition_pairs`
is unchanged. The rules below hold.) `list_request` groups equality filters by parameter name: a name whose distinct values are one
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
`any_of` (DEC-2): by construction, since D-7 keeps any-of conditions out of `conditions`, so no
`ValueError` guard in `condition_pairs` is needed (superseded).

`fingerprint` includes `any_of` (already sorted).

## D-2 The stamps as sort keys and fields (DEC-3, DEC-4)

`STAMPS = {"created": v.CREATED, "modified": v.MODIFIED}` (one constant, in `list_request.py`,
beside `sort_keys`, which needs it; `listing.py` and `summaries.py` import it).

- **Sort.** `Listings._sort`: a key whose name is a listable slot resolves as today (the slot wins,
  spec); else a name in `STAMPS` gives that predicate and `ListPlan.sort_on_graph = True` (new
  boolean slot `plan_sort_on_graph`). (Superseded by D-4: `plan_terms` builds one `sort_value`
  term; no `sort_subject`.) `plan_terms` passes `sort_subject` (`?graph` or `?root`),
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
| Read the stamps on `?root` | they are about the graph IRI | `sort_value` (D-4) / the stamp branch on `?graph` |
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
| an any-of condition reaching `condition_pairs` or `condition_patterns` | cannot happen: `ListPlan.any_of`, never `conditions` (D-7) | TC-2 |
| an any-of filter on a protected slot, caller without the right | refused as a plain filter is (review F1) | `test_guarded_catalogue_slots.py` |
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
| TC-2 | unit, `tests/unit/persistence/test_any_of_patterns.py` (D-7; was `test_listing.py`) | `any_of` typed per value (one bad → `BadQuery`), the `EXISTS … VALUES` pattern, on a path's last hop; `condition_pairs` refuses `any_of` |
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

Existing tests changed: only TC-3's row (a deliberate break). No test is moved. Stage 1 changed
more, each because the contract changed by design (§ Delivery decisions): the `sort_keys` count
(the stamps are sort keys), `test_term_models` (`p_sort` → `sort_value`, D-4), the typed filters
test and one TS client line (filters are arrays), and the TC-3 row gained `&sort=label` (random
IRIs made its order unstable).

## Delivery decisions (stage 1)

Lead's decisions while delivering; the owner may overrule any.

- **1.1 was built by a builder, not the lead** (tasks.md said "lead, alone"): P-0063 and the
  session brief take precedence; the builder worked alone in the stage worktree, so the
  manifest-input guard held.
- **Serena not used**: it serves the main checkout; builders read and edited the worktree by
  absolute paths with Read and Edit.
- **The impact gate went to the owner** (`list_request` CRITICAL, `condition_patterns` and
  `plan_terms` HIGH): the owner chose a re-plan; D-6 and D-7 are its result.
- **1.2's move is not its own commit**: the builder interleaved it with the behaviour in
  `listing.py`; the commit body names it. `listing.py` stays in `CEILINGS` at 334 (it could not
  reach 300); `Listings._sort` lost its docstring to stay within it.
- **Fingerprints keep their old value for an old listing**: every key this stage adds (`any_of`,
  `sort_on_graph`, `summary_stamps`) enters the hash only when set, so cursors given before the
  upgrade stay valid (1.3's first form hashed `sort_on_graph: false` always; returned and fixed).
- **1.4's tests were written after its code** (no red run): the stage review's L2 lens is asked to
  judge whether each 1.4 test would fail without the code it covers.
- **1.4's route tests order by the real clock** (the routes have no clock seam): sequential commits
  stamp microseconds apart; a tie would fall back to IRI order. Under the floor; a clock seam for the
  route tests is a follow-up if one ever flakes.
- **The typed TypeScript client's filters became arrays**: the OpenAPI marks equality parameters
  repeatable (the PLAN's What Changes); recorded as BREAKING in the CHANGELOG and upgrade notes.

### Stage 1 review (L2+L3, one pass), accepted findings

- **F1 (Critical, accepted)** `scope_guard._asked_predicates` walks `plan.conditions` and the sort,
  not `plan.any_of`: a caller without the right to a protected slot filters on it by repeating the
  parameter, and learns its values from what matches. D-7's own slot is the cause. Fix: the guard
  walks the any-of conditions too (their `via` hops included); a test in
  `test_guarded_catalogue_slots.py` (positive and negative). The other readers of `conditions`
  (`write_guards`, `reference_collections`) see rule plans only, which never hold `any_of`.
- **F2 (accepted)** 11 stage-1 scenarios are named by no test (the markers carry the requirement
  only): the six any-of, four stamp, and "a bookkeeping slot other than the stamps". Fix: name each
  scenario on the test that proves it (T-19 in `test_session_find.py` for "find still needs every
  value"); `make check-map CHANGE=listing-queries` green.
- **F3 (accepted)** `test_summaries.py` "fields naming only a stamp" passes on develop (Book marks
  no summary slot). Fix: assert it on `Loan`, which marks `lends` and `description`.
- **F6 (accepted in part)** the 50/51 bound and `fields=creator` are each tested twice: keep the
  unit case of each, drop the route repeat. The route tests that also cover 1.2 and 1.3 stay (route
  tier by design): under the floor.
- **F9 (accepted)** `listing.py` imports the private `_refuse_lang_string`: make it public.
- **F4, F5, F7 (accepted, lead)** the CHANGELOG and upgrade note said AND stays possible over HTTP
  by sending one value (false: AND of two values of one slot is gone over HTTP; `Session.find`
  keeps it); `architecture/api.adoc` still says sort takes a slot only and filters AND; this
  design's D-1, D-2 and TC-2 rows predate D-4, D-6, D-7.

Under the floor (not fixed in stage 1): **F8** `any_of_patterns` repeats the hop-nesting loop and
`_term` of `listing.py`, and `split_any_of` builds the plan from a query module; D-7 chose the
repetition to keep the HIGH symbols untouched. Follow-up: a shared nesting helper beside
`hop_patterns` and `split_any_of` back in `listing.py` once it has room (tasks.md Open issues).

## Delivery decisions (stage 2)

Lead's decisions while delivering; the owner may overrule any. D-8 and D-9 (§ Anchors re-read at
2.0) are this stage's: the hop loop moved to `any_of_patterns.nested_hops`, and the scope guard
reads no membership slot. The owner confirmed D-9 (2026-12-07): the guard stays unchanged.

- **The 404 comes from `Collaboration.members`**, not from a copy of the members route's
  `_require_stored`: `kit.authorise` checks policy only; `members` raises `NotFound` for a
  collection with no graph, the policy for one outside the tenant. TC-11 covers both.
- **RISK-1 measured** (TC-13, Fuseki, 1,000 books, 50 per page, 20 pages): `held_iris` median
  0.076 s per page (max 0.169 s), `excluded_iris` median 0.137 s (max 0.221 s); the query alone,
  without the membership walk. Under one second: no follow-up issue.
- **The served goldens carry 2.1's model slots**: 2.1 refreshed the snapshot but not the served
  OpenAPI and TypeScript goldens; 2.3 refreshed them with its three parameters.

### Stage 2 review (L1+L2, L3+L4+L5), findings

No Critical finding; nothing fixed. Under the floor:

- **S2-1 (L1, Warning)** the resolved members enter the query uncapped, re-resolved on each page:
  a collection of 100k aggregates makes a query of megabytes. Accepted under RISK-1 (DEC-6): the
  measured 1,000 is well under the threshold. A cap (`MAX_HELD`, a 400 above it) is a follow-up,
  #963 (the owner's choice, 2026-12-07).
- **S2-2 (L2, Warning)** "not in a collection" asserts `[Dune, c]`, total 2, where the spec's
  scenario shows c only: the scene's own book is in no collection. Same behaviour; a comment or a
  fixture without the book would mirror the spec.
- **S2-3 (L2, Warning)** no route test gives `held_by` and `not_held_by` together (the spec allows
  it); TC-10 builds both patterns, each alone.
- **S2-4 (L4, Warning)** `DEEP_VALUES` is a mutable module dict; `Mapping` / `Final` would match.
- **S2-5 (L1/L3, Note)** `except LookupError` in `listing_membership._members` wraps the
  `members()` call too: an unrelated `KeyError` there would read as "no collections" (400). Narrow
  it to the opening of the collaboration.
- **S2-6 (L5, Note)** three local `query` parameter helpers in the OpenAPI assembly
  (`held_parameters`, `lookup_parameters`, `aggregate_openapi`); one shared helper.
- **S2-7 (L4, Notes)** `_membership` names two private functions in two modules; the
  `list_parameters` docstring's first line is long; `aggregate_openapi.py` is at 295 of 300.
- **S2-8 (tests)** `test_listing_membership.py` imports a helper from `test_collections_route.py`
  and `test_guarded_catalogue_slots.py` imports `RecordingGuard` from `test_scope_guard.py`: test
  modules importing test modules; a shared helper module is a follow-up.

The review's other remarks checked and dismissed: `listing.py`'s ceiling of 331 is its real count
(the module-size test passes); `http-api.adoc` already carries `:page-checked: 2026-12-07`.
