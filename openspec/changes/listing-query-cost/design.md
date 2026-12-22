> Derives from: EPIC `listing-query-cost` (proposal.md), DEC-1 to DEC-6; issues #963, #252, #971.

## Context

Read on `develop` at `17cbe10a5` by three read-only readers on 2026-12-22; nothing was run. Each
row is re-read on the stage's branch by task 1.1, 2.1 or 3.1 before a builder starts.

| Path | Where the cost is, as read | Anchor |
|---|---|---|
| held listing | `held_plan` resolves every readable member in Python (`Collaboration.members`: the whole collection graph decoded, `policy.may` per member); `_membership_parts` writes the list as `VALUES ?root` or `NOT IN` into `$patterns`, which `MATCHING` embeds 2 times per query, 3 with a cursor | `api/entrypoints/listing_membership.py:21-54`, `persistence/services/listing_query.py:32-36, 72-80`, `collaboration/services/collection_reads.py:93-209` |
| referrers page | one unordered read of all rows, then for every referrer: judge, name, sort, build a `Referrer` with `located`; the route slices the page last; `total` and `hidden_count` cover the whole answer | `collaboration/services/referrer_reads.py:45-123`, `api/entrypoints/reach_api.py:103-139` |
| refused cascade | `_still_referenced` runs the full `READ_REFERRERS` once per refusing removed root; `InUse` takes rows from the first root only and the IRIs of all | `persistence/services/commit_refusals.py:100-117`, `persistence/services/referrers.py:39-49` |
| stream | no sort, so the IRI-keyed page (no `MIN`, no `GROUP BY`). `25291d760` stopped projecting `?graph` from the page; the summary finds it again by a registry join that already sits in one group with the page sub-select (`catalogue_queries.py:49-52`). `COUNT`, `BEFORE` and the page each repeat `MATCHING`; which of them carries the cost is not known. 7 pages for 1,226 items, 1 request per page before and after | `persistence/services/catalogue_queries.py:47-53, 139-163`, `persistence/services/keyset_query.py:26-46` |

Facts the design rests on:

- **The listing already hides what the caller may not read.** `MATCHING` keeps a row only when
  `?graph NOT IN ($hidden)`, and `GuardedCatalogue._hiding` requires a readable tenant
  (`require_listing`) for a membership plan. `hidden` is the READ prohibitions, the same set
  `policy.may(member, READ)` judges by (`policy.py:246-254`, `role_permissions.py:181-186`).
- **But the two judge different graphs.** `policy.may(member, READ)` has the scope
  `{tenant, graph_iri(member)}` (`role_permissions.py:100-106`): the member's own graph only.
  `MATCHING` tests whichever registered graph matched, and a root may own two typed graphs
  (INV-5, `25291d760`). `graph_iri(root)` is the root's IRI with the suffix `/graph`
  (`iris/domain/layout.py:55-57`), so a query can name it. D-1 uses that.
- **Layers.** Theme order `api > collaboration > persistence` (`.importlinter:51-62`):
  `persistence` never imports `collaboration`, so the plan carries plain data.
- **`ListPlan` is generated** from `model/technical/persistence/rp_persistence_services.yaml`.

Where the time goes in each path was read, not measured. Tasks 1.1, 2.1 and 3.1 profile first.

## Goals / Non-Goals

**Goals.** The four targets of the EPIC's success measure, with every answer unchanged (DEC-3).

**Non-Goals.** The EPIC's no-gos. Added by this PLAN: a `deep` request and a collection with a
membership rule keep today's member-list path (D-2, OQ-1); `Collaboration.referrers` and
`Collaboration.members` keep their signatures and results.

## Decisions

### D-1 The plan carries a member source, and the query joins it

DEC-2. `ListPlan` gains `held_source` and `excluded_source`, each a `MemberSource` with two IRIs:
`source_collection` and `source_graph` (the named graph that holds the collection). Because:
`persistence` may not call `collaboration`, and two IRIs do not grow with the collection. So
`_membership_parts` renders, inside `$patterns`:

```sparql
# held_source: a readable member
GRAPH <source_graph> { <source_collection> dct:hasPart ?root }
FILTER (IRI(CONCAT(STR(?root), "/graph")) NOT IN ($hidden))
# excluded_source: only a readable member is left out
FILTER NOT EXISTS {
  GRAPH <source_graph> { <source_collection> dct:hasPart ?root }
  FILTER (IRI(CONCAT(STR(?root), "/graph")) NOT IN ($hidden)) }
```

The second line is the member-list path's `policy.may(member, READ)`, said in the query: a member
counts when its own graph is not hidden, whichever of its graphs the listing matched. Because:
without it a root with two typed graphs and a prohibition on its own graph is listed by the join
and hidden by the member list, and the reverse under `not_held_by` (the attack's first finding).
So `_membership_parts` takes the hidden terms it is rendered with, and the suffix comes from
`layout.GRAPH_SUFFIX`, never typed. The predicate is `vocabulary.HAS_PART`.

`held_iris` and `excluded_iris` stay and render as today. `held_plan` is the only producer of
these slots and sets one form per filter. `GuardedCatalogue._hiding` already applies
`require_listing` to every plan that names no `iris` (`scope_guard.py:149-153`), so the guard
does not change. The cursor fingerprint is an explicit field list (`cursor.py:154-169`): the new
slots do not enter it.

### D-2 Only a plain, shallow collection is joined

`ReferenceCollections.member_source(iri, deep)` returns a `MemberSource` when all three hold:
`deep` is false, the collection as the caller sees it has no `membership_rule`, and it has at
least one `has_part` value the caller sees. Otherwise it returns the `MemberList` of today's
`members(iri, deep=deep)`, and `held_plan` sets `held_iris` or `excluded_iris` as today. Because:
a rule is matched by `Session.find` and the `deep` walk decides per sub-collection what is entered
and what is structure; both are Python today and neither was measured. So their answers cannot
change, and task 1.8 adds a profile run for each so a figure exists. A shelf with a rule pays
one more read than today (`head_graph`, then `members`); a `deep` request is known up front and
pays none. This narrows DEC-2; it is OQ-1 for the owner.

### D-3 The collection is read without its members

`member_source` needs the rule and the visibility of `has_part`, not the members. A new read
`Session.head_graph(iri, sample=<predicate>)` returns `(graph, graph_iri, version)` like
`get_graph`, through the same `guard.visible`, where the graph holds every statement of the
aggregate's graph except those of `sample`, and at most one statement of `sample`:

```sparql
CONSTRUCT { ?s ?p ?o } WHERE { GRAPH $graph {
  { ?s ?p ?o FILTER (?p != $sample) }
  UNION { SELECT ?s ?p ?o WHERE { ?s ?p ?o FILTER (?p = $sample) } LIMIT 1 } } }
```

Because: decoding 10,000 `has_part` statements is a cost that grows with the collection. So the
one sampled statement tells, after `guard.visible`, whether the caller sees the slot and whether
it is empty. It raises as `get_graph` does. `member_source` runs the checks `members` runs
(`require_collections`, `require_aggregate`, `policy.decide(collection, READ)`), in that order.

### D-4 The old path is the oracle

DEC-3. One property test builds a tenant, lists with the join, lists again with `member_source`
patched to return today's `MemberList`, and asserts the same items, order, total and refusals.
Its cases: a member with a READ prohibition; a member that is not of the listed class; a root
with two typed aggregate graphs, one hidden; a caller under an agent ceiling; an empty
collection; a hidden `has_part` slot; both filters at once; a cursor across a membership change;
a collection replaced; a member deleted, and the collection deleted, before the listing; members
loaded by `import_quads`; the JSON page, the summary page and the stream. A failing case is OQ-2,
never a patched test.

### D-5 The referrers page builds only its own items

`ReferrerReads` gains `referrer_page(iri, *, class_name, slot, offset, limit)` returning the
`ReferrerList` of the page and the total. It reads, judges and names all rows as today, sorts the
`(referrer, class, slot)` triples, counts them, and calls `referrer_item` and `locate` for the
slice only. `Collaboration.referrer_page` delegates; `ReachApi.referrers` calls it and no longer
slices. `Collaboration.referrers` is unchanged. Because: `total` and `hidden_count` are the whole
answer's (`rp-service-api`, "Every page tells the same counts"), so the scan and the judgement
cannot be cut without redefining them. The EPIC's outline said the route "reads and judges only
the referrers of the page"; DEC-3 forbids that, and the outline is corrected (decisions log,
2026-12-22). `policy.may` per referrer and `discussion.judged` stay (`referrer_reads.py:66-67,
76-91`), and their cost over 10,000 referrers is not measured. So task 2.1's profile decides:
task 2.3 is built only when item building (`referrer_item`, `locate`) is the largest share of
the page's time. Otherwise the stage stops at task 2.2 for the page and the shares go to the
owner as OQ-3.

### D-6 The diagnosis reads rows once

`_still_referenced` starts, as today, from the roots `_refusing_among` returns
(`commit_refusals.py:94`; it reads through `heads`, which drops the roots the caller cannot
read, `aggregate_reads.py:239`), never from all removed roots. It asks one query
for those of them that still have a referrer outside the removed set (`VALUES ?target { … }` over
the pattern of `READ_REFERRERS`, selecting `DISTINCT ?target`), sorts the answer by IRI in
Python (the query has no order), then runs `READ_REFERRERS` for the first. Two reads, whatever
the number of roots. `InUse` is built from the same values as today: all still-referenced
IRIs, the first one's rows. Not: one `ASK` per root, which is 498 requests at 499.

### D-7 The stream: measure the parts, then two reads per page

DEC-4. The registry join is already nested with the page sub-select, so no rewrite of it is
planned. In order:

1. Task 3.1 times the parts of one summary request on Fuseki, each sent alone: the count, the
   `BEFORE` part, the page sub-select, and the whole request. The shares go to
   `evidence/figures.md`.
2. Task 3.2, only if the summary join (the whole request less its three parts) is the largest
   share: two reads per page, as the body projection does: the page's roots, then their summary
   statements by `VALUES ?root`. 7 more requests per stream. A root deleted or hidden between
   the two reads is left out of the page and `next_after` is kept, as `_bodies` and `_graphs` do
   (`rp-catalogue` RISK-12); `_summaries` never indexes a root the second read did not return.
3. Task 3.3, the re-baseline of DEC-4: when step 2 is not taken, or leaves the median of three
   runs over 1,045 ms.

`25291d760` is never reverted; the IRI-keyed page keeps selecting roots only. If the largest
share is the count, the `BEFORE` part or the page, the cost is the correct answer's (DEC-4) and
step 3 applies; a cheaper form of those parts is not planned here. The living spec's target
(`rp-catalogue`, "The reads meet their targets": 1 s, or the measured median times 1.2) already
allows the budget of 1,045 ms and a re-baseline, so no delta is needed.

## Algorithm / approach

Every operation here is a read; a retry or a replay repeats it with no effect.

**Held listing, joined case.** `GET /books?held_by=<shelf>`: `held_plan` → `authorise_related`
(as today) → `collaboration.member_source(shelf, deep=False)` → `head_graph(shelf,
sample=HAS_PART)` → decoded collection with no rule and one `has_part` → `MemberSource(shelf,
graph)` → `plan.held_source`. The query's `$patterns` hold one `GRAPH` pattern of two IRIs and
the own-graph filter. A book whose own graph is hidden is dropped by that filter, as
`policy.may` drops it today; a hidden second graph is dropped by `?graph NOT IN ($hidden)`.

**Held listing, kept case.** The same request with `deep=true`, or on a shelf with a rule, or on
a shelf whose `has_part` the caller does not see: `member_source` returns the `MemberList`;
`held_plan` sets `held_iris`; the query is today's.

**Referrers.** `GET /authors/a/referrers?limit=50&offset=100` on 10,000 referrers: 1 read,
10,000 judged and named, 10,000 triples sorted, 50 `Referrer` models built. `total` 10,000.

**Refused cascade.** A shelf of 499 authors, each referenced: 1 query naming the 499
still-referenced roots, 1 `READ_REFERRERS` for the first. `InUse.iris` has 499, `referrers` the
first author's.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| cap the members or refuse a large collection | join in the query (D-1) | no-go; DEC-2 |
| call collaboration code from `listing_query.py` | carry `MemberSource` in the plan | the theme order |
| cut the referrers read with `LIMIT` | keep the scan, build the page's items only (D-5) | `total` and `hidden_count` |
| edit `rp_persistence_services.py` by hand | change the YAML, `make generate` | principle 2 |
| change a test's expected answer to pass | return the case to the planner (OQ-2) | DEC-3 |
| raise a budget, shrink a fixture, add a cache | the steps of D-7; OQ-3 | the EPIC's success measure |
| revert `25291d760` | D-7 | DEC-4 |

## Invariants

Write paths, shared by every row: **create** a member, referrer or prohibition; **update** a
collection's `has_part`, a rule, a grant or a prohibition; **replace** a collection or an
aggregate; **delete** a member, a referrer or a collection; **bulk or import** `import_quads` and
the tenant restore; **internal** none.

Each property below is one stateful test whose steps are the five paths; a step is named after
its path, so a failure names the path. After every step the property asserts the invariant.

| Id | Invariant | Example (holds; breaks) | Write paths that can break it | Test |
|---|---|---|---|---|
| INV-1 | A filtered listing returns the same items, order and total with the join as with the member list | holds: `held_by` a shelf of 3 lists the 3; breaks: a root with two graphs, its own hidden, is listed by a join that lacks the own-graph filter | create; update; replace; delete; bulk or import; internal: none | tester, `tests/unit/api/test_listing_membership_equivalence.py`, steps of `test_join_equals_member_list`: create: `add_member` (a new root put on the shelf); update: `change_has_part` (the shelf's members rewritten); replace: `replace_shelf`; delete: `delete_member`, `delete_shelf`; bulk or import: `import_members` (`import_quads`) |
| INV-2 | A caller never sees or counts a member or referrer it may not read | holds: a prohibited book is absent under both filters and counted in `hidden_count` of the referrers; breaks: the join lists a book through a hidden `has_part` slot | create; update; replace; delete; bulk or import; internal: none | tester, the same file, steps of `test_join_hides_what_the_member_list_hides`: create: `prohibit_member` (a READ prohibition on a member's own graph); update: `hide_has_part` (a rule hiding the slot), `lift_prohibition`; replace: `replace_member` (a prohibited member replaced); delete: `delete_prohibited_member`; bulk or import: `import_prohibited_member`. Referrers: the property of INV-3, whose steps each include a referrer the caller may not read |
| INV-3 | Every referrers page is the slice of the full answer, with the whole answer's `total` and `hidden_count` | holds: `offset=2&limit=2` gives items 3 and 4 of `Collaboration.referrers`; breaks: a page built before a referrer is judged shifts by one | create; update; replace; delete; bulk or import; internal: none | tester, `tests/unit/api/test_referrers_route.py`, steps of `test_every_page_is_a_slice_of_the_full_answer`: create: `add_referrer`; update: `repoint_referrer` (its reference moved to another target); replace: `replace_referrer`; delete: `delete_referrer`; bulk or import: `import_referrers` (`import_quads`) |
| INV-4 | A refused removal carries the same `InUse` as before: every still-referenced IRI, the first one's rows and counts | holds: two refused roots, rows of the first; breaks: a referrer removed in the same transaction is counted | create; update; replace; delete; bulk or import; internal: none | builder: `tests/unit/persistence/test_session_referenced_removal.py` (existing cases at :145, :158, :379 stay; new, each asserting `InUse`: a referrer created in the same transaction; one updated to point elsewhere; one replaced; one deleted in the same transaction; one loaded by `import_quads`) |
| INV-5 | A keyset walk reaches every root once, a root with two typed graphs included (`25291d760`) | holds: 1,226 lines for 1,226 books; breaks: the walk ends early at a two-graph root | create; update: none; replace: none; delete; bulk or import; internal: none | `tests/unit/persistence/test_catalogue.py`: create: the existing two-graph walk at :282-305 (a second typed graph created for a root) stays green; delete: new `test_a_walk_skips_a_root_deleted_between_its_reads` (task 3.2); bulk or import: new `test_a_walk_reaches_imported_roots_once` (roots loaded by `import_quads`, task 3.2). On Fuseki, `tests/integration/store/test_catalogue.py`: new `test_a_two_graph_root_is_reached_once` (task 3.2b) |

When task 3.2 is not taken the walk's code does not change: INV-5 then rests on the existing
tests and on task 3.2b, and its two new unit tests are not written.

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A root is deleted or hidden between the two reads of a summary page (D-7 step 2) | the second read returns no statement for it | left out of the page, `next_after` kept; no `KeyError` |
| A removed root the caller cannot read still has a referrer | not in `_refusing_among`'s answer | not asked about, as today (D-6) |
| The item building is not the largest share of the referrers page | task 2.1's profile | task 2.3 is not built; OQ-3 |
| The fake store or Fuseki refuses a `GRAPH` inside `GRAPH ?graph` | task 1.3's unit test, task 1.8's Fuseki test | the pattern moves to a second placeholder beside `$patterns` in `MATCHING`; back to the planner if `COUNT`, `BEFORE` or the summary differ |
| An equivalence case fails (D-4) | the property of INV-1 and INV-2 | the builder stops; the case goes to the owner as OQ-2. No fallback to a cap |
| A collection is deleted between `member_source` and the query | the join matches nothing | an empty page, as a deleted collection gives today after `held_plan`; no error |
| `head_graph` on an aggregate with no graph | `NotFound`, as `get_graph` | the route's existing 404; unchanged |
| The held page is over 300 ms after stage 1 | task 1.9, three runs | the profile shares go to the owner (OQ-3 form); no budget is raised |
| The referrers page is over 300 ms after task 2.3 | task 2.5 | OQ-3 |
| The cascade's before and after ranges overlap | task 2.5 | the fix is not accepted; the shares of task 2.1 go to the planner |
| The stream is over budget after task 3.2, or 3.2 is not taken | the lead's profile run | task 3.3, the recorded re-baseline (DEC-4) |
| The machine is loaded during a run | load average recorded beside each figure | compare before and after in one session; profile runs one at a time, never beside another stage's Fuseki lane; acceptance figures on an idle machine (DEC-6, `performance-assessment` DEC-12) |
| The setup of a 100,000 run times out | the fixture's `StoreUnavailable` | reported as not measured; not a criterion (DEC-5) |

## Risks / Trade-offs

- **RISK-1** (the EPIC): a loaded machine. Mitigation: three runs, non-overlapping ranges, DEC-6.
- **RISK-2** Two forms of one filter in `ListPlan`. Accepted: the member-list form is the oracle
  (D-4) and the path of D-2's kept cases. Mitigation: `held_plan` is the only producer, and
  task 1.6 tests that it sets one form per filter.
- **RISK-3** The engine may evaluate the join of D-1 in an order that does not help, or the
  `CONCAT` filter may cost more than it saves. Mitigation: stage 1 measures before and after.
- **RISK-4** The cost of the referrers page may sit in the scan and the judgement, where D-5
  gains nothing and the exits left are the owner's (OQ-3). Mitigation: task 2.1 profiles first
  and task 2.3 is built only on its result.
- **RISK-5** The stream may end with a re-baseline and no gain: D-7 plans one fix, and takes it
  only when the profile points at it. Accepted by DEC-4; the figures and the reason are logged.
- **RISK-6** The cascade's budget is set from its own after figure (the EPIC's success measure),
  so any gain passes. Accepted: no budget existed before; the before and after ranges are logged.

## Open Questions

- **OQ-1 (owner, closing round).** D-2 leaves `deep` requests and collections with a rule on
  today's path. Recommended: accept, and decide on a follow-up from the figures of task 1.8.
- **OQ-2 (only if D-4 fails).** A case where the join and the member list differ. The known one
  (a root with two graphs, a prohibition on its own graph) is answered by D-1's own-graph filter
  and is a case of the property; any other goes to the owner, and stage 1 waits for the answer.
- **OQ-3 (only if a 300 ms target is missed after its fix).** The owner chooses between a budget
  set from the measured figure and a deeper change; redefining `total` is a breaking change.
