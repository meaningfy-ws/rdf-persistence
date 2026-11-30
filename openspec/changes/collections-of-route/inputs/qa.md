# Q&A record of collections-of-route (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the owner. Each question holds the options read
from the code, the answer the planner recommends, and its evidence; every answer is a `DEC-` of
`proposal.md`, **proposed, owner to confirm**. A different answer re-opens the PLAN, not the EPIC,
unless it is marked as a re-shape. Code facts were read on `develop` at `f3f2819b` (v0.22.0).

## Round 1 (2026-12-01)

**Q-1 Which path, and on which classes?**
- a. `GET …/{rp_path}/{id}/collections` on every served root, service-written ones included, when
  some served class mixes in `ReferenceCollection`; no such route when none does. (A schema that imports `rp_collections` and uses no
  collection class has nothing that could hold the aggregate.)
- b. The same path on every served root always: without the module `collections_of` raises
  `LookupError` (`reference_collections.py` l.380-382), which the problem table answers as a 500.
- c. Only on the classes some collection can hold: not decidable from the schema. `member_class`
  is a slot of each stored collection (`rp_collections.yaml`), fixed only where a class pins it
  with `equals_string` (the toy's `BookCollection`); a `Shelf` may hold any class.
- d. Another name: `…/held-by` (reads well, new vocabulary), `…/rp-collections` (the reserved
  prefix guards tenant-level paths from an `rp_path`; nothing can shadow a sub-path of `{id}`).
**Recommended: a.** The issue's own path; it sits beside `members`, `referrers` and `transitions`;
the condition is the one under which the service call can answer. → DEC-1.

**Q-2 What does the answer look like?**
- a. A generated `CollectionPage` (`collections`, `total`, `limit`, `offset`, `hidden_count`),
  each item a generated `CollectionRef`: the collection's IRI, its class, where it is served
  (`rp_path`, `id`) and `by_rule`; JSON only, as `ReferrerPage` (`router.py` l.284-310).
- b. A `MemberPage` of the collections' documents (as `members`): one graph read per item, JSON-LD
  too; the client wants names and links, and reads a document it opens.
- c. A paged list of bare IRIs: the client parses each IRI to find its route.
**Recommended: a.** Typed in the OpenAPI document and the served TypeScript, like every other page;
an item says where to read it, as a `Referrer` does ("A referrer says where to read it"). → DEC-2.

**Q-3 Paging and order?**
- a. `limit` and `offset` with the listings' bounds through `page_request` (`listing.py`
  l.159-169); any other parameter `400 bad-query`; ordered by IRI (`collections_of`'s order);
  `total` and `hidden_count` taken before the page is cut, the same on every page.
- b. Also `sort` or a `by_rule` / class filter.
**Recommended: a.** As `referrers`; a filter would change what `hidden_count` may reveal (DEC-5 of
`generic-api-collection-routes`: the hidden count ignores narrowing). → DEC-3.

**Q-4 Which access check, and what does `hidden_count` count?**
- a. `read` on the aggregate through `gate.aggregate(rp_path, READ)`, as `referrers`; 404 for an id
  with no stored aggregate of the route's class (`_require_stored`); `hidden_count` is
  `collections_of`'s own: every holding collection the caller may not read, **named or by rule**,
  each once (`_listed(named | rule_holders)`, l.223; unit test
  `test_a_hidden_holder_is_counted_and_not_named` counts a rule holder).
- b. Count only the hidden collections that *name* the aggregate, as `members` drops a hidden rule
  member uncounted.
**Recommended: a.** The counted thing is a collection, not an aggregate: the rule that keeps
`members` from counting what is hidden from a rule's author does not apply in this direction, and
the `rp-reference-collections` requirement says "counted as hidden, as for referrers". The route
mirrors the service, as `members` and `referrers` do. What a reader learns: that some collection it
may not read selects this aggregate (RISK-2). → DEC-4.

**Q-5 Is the "by rule" mark in scope, and where?**
- a. On the new route now: each item has `by_rule` (true when the collection holds it by its rule
  and does not name it). The service gives it through a new optional slot `by_rule_iris` of
  `MemberList`: the listed IRIs held only by rule, filled by `collections_of` **and** `members`.
  The `members` route does not expose it in this change.
- b. As a, and also a page-level `by_rule_ids` on `MemberPage` of the members route.
- c. No mark: the client cannot tell named from ruled without reading each collection.
- d. A new service method (`Collaboration.holders`) returning typed items, `collections_of` kept.
**Recommended: a.** The data is in hand inside `collections_of`; one optional slot keeps every
existing caller working; filling it in `members` too keeps the slot's meaning one; the members
route's mark saves the client a subtraction, not a read (the issue: "the same number of reads"),
so it waits for a need (No-go with its trigger). → DEC-5.

**Q-6 What does a request cost, and is it bounded?**
Read in the code: `collections_of` sends one `referrer_rows` query, one `heads` query, one
`graphs_with(MEMBERSHIP_RULE)` query that returns the graph of **every** ruled collection of the
tenant, decodes each, and one `matches` `ASK` per ruled collection whose member class is exactly
the aggregate's class (l.519-539). The route adds `_require_stored` (one `heads`) and the items'
classes (one `heads`). So 5 + k queries, k the ruled collections of the aggregate's exact class.
IT-05 measures 50 ruled shelves at ≈ 0.6 s on a real store (`develop/index.adoc` l.158).
- a. Accept as is; pin it with a unit test that counts the tenant queries (+k for k ruled
  collections of the class, +0 for ruled collections of another class) and keep IT-05.
- b. A cap: refuse past N ruled collections (a new problem and setting for a cost nobody measured
  as too high).
- c. One query that evaluates every rule at once (a new store query and template; a change of the
  service, not of the route).
**Recommended: a**, with c as the follow-up and its trigger: IT-05 above 1 s, or a consumer with
more than a few hundred ruled collections of one class. → DEC-6.

**Q-7 What changes in the OpenAPI document and the TypeScript?**
- a. One new operation per served root of a schema with collections; `CollectionPage` and
  `CollectionRef` components; `MemberList` gains the optional `by_rule_iris`; the served
  TypeScript gains the two types and the field. Additive, not breaking; the CHANGELOG names the
  new path, since a consumer's own route at that path is now shadowed.
- b. Opt in per class (an annotation): a new annotation for a read every root can answer.
**Recommended: a.** → DEC-7.

**Q-8 When is it built, beside the parallel work?**
`toy-service-without-workarounds` edits `router.py`, `openapi.py`, `rp_api_entrypoints.yaml`, the
generated API module and the goldens; `batch-class-reads` edits `aggregates.py`.
- a. Built after `toy-service-without-workarounds` merges, on `develop` as it then stands; a
  conflict in a generated file is never merged by hand: take `develop`'s side and run
  `make generate` again.
- b. Built now and rebased later: two regenerations, and the goldens conflict twice.
**Recommended: a.** → D-6 of `design.md` (a delivery order, not a bet).

## The owner's answers (2026-12-01, through the coordinator)

The owner accepted every recommendation: Q-1 to Q-7 as recommended (DEC-1 to DEC-7), Q-8 a (D-6);
RISK-1 to RISK-6 as written; the scenarios of `features/collections_of_route.feature` and the spec
deltas; and the overrun of `design.md` past the SMALL byte budget (`evidence/clarity-gate.md`,
run 2). No gate re-run (R-0005).
