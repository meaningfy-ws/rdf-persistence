<!-- PLAN (design half) of collection-members-route. PLAN = this file + tasks.md.
     Read against branch docs/plan-mwb-upstream-gaps at a9907a2f (toolkit v0.18.0). -->

# Design: collection-members-route

> Derives from: EPIC `collection-members-route` (proposal.md), DEC-1 to DEC-7; issue #419.

## Context

Facts that shape this PLAN (file and symbol named so a builder can check each):

- **F-1** `Collaboration.members(collection, *, deep=False) -> MemberList`
  (`collaboration/services/reference_collections.py`) checks `read` on the collection, walks
  (`_gather`, breadth first, each collection once) and answers the readable members sorted by IRI
  in `member_iris` (`None` when empty) and `hidden_count` (named members the caller may not read;
  a member that only meets a rule is dropped uncounted). For a nesting collection, `deep=True`
  lists items only; for a collection whose member class is a collection class, it lists the
  sub-collections and their members (spec "Collections can contain collections").
- **F-2** `members` lists a named member whose aggregate was deleted (how-to *Limits*: "No
  referential integrity"). It has no graph to render.
- **F-3** `Session.heads(iris)` answers, in one query, the head (IRI, types, version) of each IRI
  that is a stored aggregate, in IRI order; an IRI with no aggregate has no head.
- **F-4** The generic router (`api/entrypoints/router.py`) registers, per aggregate class, the
  listing and the read on `…/{rp_path}` and `…/{rp_path}/{aggregate_id}`. `Gate.aggregate(rp_path,
  Action.READ)` checks the action on the IRI the path names and answers `Authorised` (404 when the
  caller can see nothing of it, 403 when it may see but not read). `AggregateService.read` answers
  404 when the stored aggregate is not of the route's class.
- **F-5** `DocumentApi.listing` negotiates with `accepted_listing_type` (JSON or JSON-LD, else 406),
  renders each item with `Documents.render(graph, graph_iri, cls, media_type)` and answers
  `page_response(context_url, Page, media_type)`. `TenantApi.listing` reuses `list_request` and
  refuses `filters` and `sort` with `BadQuery`.
- **F-6** `list_request` takes `limit` (1 to `PAGE` = 200, default 50) and `offset` (0 to
  `MAX_OFFSET`, default 0), `400 bad-query` out of range; every other parameter but `sort` and
  `absent` is a filter.
- **F-7** The OpenAPI document is built at run time (`api/entrypoints/openapi.py`): route docs per
  class (`AggregateOpenApi`), and component schemas that `rp-generate` wrote
  (`component_roots` names which). `rp_api_entrypoints.yaml` already imports the persistence and
  collaboration service modules (it holds `InUseProblem` with `hidden_count`). The toy service's
  OpenAPI document and served TypeScript have golden files (`tests/unit/api/test_openapi_served.py`,
  `make refresh-served-golden`).
- **F-8** In the toy schema `Shelf` (`shelves`) and `BookCollection` (`book-collections`) mix in
  `ReferenceCollection`; `Book` (`books`) does not. A shelf's member class is open, so a shelf may
  hold shelves (a collection of collections) or nest shelves (`nests: true`).
- **F-9** The consumer's waiting step (MWB2 `tests/feature/test_collections.py`, `reads_deeply`,
  `lists_files`) calls `GET …/{rp_path}/{id}/members?deep=true` and reads `items[].id`.

## Goals / Non-Goals

**Goals**
- G-1: every collection class serves `GET …/{rp_path}/{id}/members` (DEC-1, DEC-4).
- G-2: the answer is the page of member documents of DEC-2, paged after the walk (DEC-3), with the
  members, order and `hidden_count` of `Collaboration.members` (DEC-5), less the members with no
  stored aggregate (DEC-6).
- G-3: the OpenAPI document and the served TypeScript describe the route and its answer.

**Non-Goals**
- Filters, `sort`, writes, a `collections_of` route, RDF serialisations (EPIC no-gos); any
  change to `Collaboration.members` or to the walk (DEC-5).

**How the work succeeds, fails and is checked (R-0003)**
- Succeeds when: every scenario of the spec delta passes on the fakes (unit and feature tiers) and
  the three-level deep read passes on Fuseki; the contract test passes with the new operation in
  it; the goldens change only by the route and `MemberPage`; MWB2's strict xfail would turn green
  against a build of this branch (checked once by the lead, by hand, task 1.9).
- Fails when: a member the caller may not read appears on any page, or its IRI shows in an
  answer; `total` or `hidden_count` changes between pages of one unchanged collection; a class
  without the mixin gets the route; `members()` answers differently from before.
- Checked by: the tests named in tasks.md, `make check-all`, `make test-containers`, and
  `openspec validate collection-members-route --strict`.

## Decisions

- **PD-1 Answer model.** `MemberPage` in `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`:
  `is_a: Page`, `class_uri: rp:MemberPage`, slot `hidden_count` (required), title "Member page",
  description "One page of the members of a collection that the caller may read, and the number of
  members left out because the caller may not read them". It goes there, not in the collaboration
  module, because that module does not import `Page` (F-7) and a page of documents is an HTTP
  answer. `make generate` (the lead) writes `MemberPage` into
  `rdf_persistence/api/entrypoints/generated/rp_api_entrypoints.py`, the components file and the
  served TypeScript. `rdf_persistence/__init__.py` exports it beside `MemberList`; the public
  surface fixture is refreshed by its own check.
- **PD-2 Which classes.** `add_aggregate_routes` registers the route when
  `cls.name in collection_classes(kit.view).values()` (`reference_collections.collection_classes`,
  the classes that mix in `ReferenceCollection`), before the `is_service_written` early return, so
  a service-written collection class gets it too (DEC-4). Path `f"{member}/members"`, method `GET`,
  dependency `may_read` (the same `gate.aggregate(rp_path, Action.READ)` as the read).
- **PD-3 The handler, `DocumentApi.members(request, caller, checked)`**, in this order:
  1. `media_type = accepted_listing_type(Accept)` (406 before any read).
  2. `deep, limit, offset = member_query(request.query_params.multi_items())` (PD-4).
  3. Open one `kit.session(tenant, principal)`; it stays open over steps 3 to 6 (the
     collaboration of step 4 opens its own session inside it, as `remove` does).
     `session.heads([iri])`. No head, or no type of the
     head is the route's class or a descendant: `NotFound` (404), as the read route (F-4).
  4. `async with kit.collaboration(checked) as collaboration:`
     `listed = await collaboration.members(iri, deep=deep)` (DEC-5).
  5. `stored = await session.heads(listed.member_iris or [])`: the members with an aggregate, in
     IRI order (F-3, DEC-6). `total = len(stored)`.
  6. For each head of `stored[offset : offset + limit]`: `session.get_graph(iri)`; `NotFound`
     (deleted since step 5) skips it. Render with `Documents.render(graph, graph_iri, item_cls,
     media_type)` where `item_cls = kit.documents.served_class(head.head_types)` (PD-5).
  7. `page_response(context_url, MemberPage(items, total, limit, offset,
     hidden_count=listed.hidden_count), media_type)`. `page_response` takes a `Page`;
     `MemberPage` is one (PD-1), so its signature stays.
- **PD-4 The query, `member_query(params) -> tuple[bool, int, int]`** in `router.py`, beside
  `limited_body`. `deep` is taken out first: absent is `false`; exactly one value `true` or
  `false` (lower case) is taken; any other value, or `deep` given twice, is
  `BadQuery("deep is true or false")`. The rest goes to `list_request` (F-6, so the bounds and
  their message are the listings' own); a `filters` or `sort` in its answer is
  `BadQuery("the members of a collection are listed by IRI; only deep, limit and offset are taken")`,
  as `TenantApi.listing` does (EPIC no-go). `list_request` turns `absent=<slot>` into a filter
  (`Filter(absent=True)`), so `absent` is refused by the same test; a test pins it
  (`?absent=label` is 400).
- **PD-5 An item's class, `Documents.served_class(types) -> ClassDefinition`** in
  `api/services/documents.py`: among `self.aggregates.values()`, the classes whose class IRI is in
  `types`; of those, the one none of the others descends from (the most specific); when two or
  more are left, unrelated, the first by schema name, so the answer is the same on every read. None found:
  `StoredDataInvalid(f"the member {iri} is of no class the service serves")`, answered as the
  toolkit answers that error today (500 `internal-error`, the message logged, not sent). A deep
  read of a collection of collections thus renders a shelf as a `Shelf` and a book as a `Book`
  (F-8); a member of a descendant of the member class renders with its own class.
- **PD-6 What `total` and `hidden_count` mean.** `total` is the number of readable members with a
  stored aggregate in the whole walk; `hidden_count` is `members()`'s own (DEC-3, DEC-5). Both
  are computed before the slice, so they are the same on every page of an unchanged collection,
  and a page past the end is `items: []` with the same `total` (as listings).
- **PD-7 (developer, Q-5) OpenAPI.** `AggregateOpenApi.members()`: summary
  `f"List the members of a {cls.name}"`, tag `rp_path`, parameters `deep` (boolean, "Also the
  members of the collections it holds, each collection once; for a collection that nests, its
  sub-collections are entered and not listed."), then `_PAGING`; success 200 with
  `_document_media(_member_page_of(item), rdf=False)` where
  `_member_page_of(item) = Schema(allOf=[_ref("MemberPage")], properties={"items": array of item})`
  and `item = Schema(type="object", properties={"id": string}, required=["id"])`; problems
  `(*_READS, problems.BAD_QUERY)`. `component_roots` adds `MemberPage` when
  `collection_classes(kit.view)` is not empty, as it adds `InUseProblem` only when a class refuses
  deletion. The `deep` parameter is declared `boolean`; the handler still refuses `1` or `TRUE`
  (PD-4), which the contract test's generated booleans (`true`/`false`) never send.
- **PD-8 Docs.** `howto/reference-collections.adoc` gains *Read the members over HTTP* (the route,
  `deep`, paging after the walk, the counts, the deleted member left out unless the caller may
  not read it (then it stays in `hidden_count`), the cost of a page (RISK-1), no filters), and its
  *Limits* "No paging yet" says the HTTP route pages, the Python call does not. No new page, so
  `questions.adoc` is unchanged.

## Algorithm / approach

Worked example, toy schema, tenant `t`, all shelves `nests: true`, member class `Book`:
`root ⊇ {b1, mid}`, `mid ⊇ {b2, b3, leaf}`, `leaf ⊇ {b4, b5}`; `b6` was named in `root` and
deleted; Bob may not read `b3`.

- `GET /libraries/t/shelves/root/members` as Ada: `members(root)` → `[b1, b6, mid]`; heads drop
  `b6`; answer `items` = documents of `b1` (a `Book`) and `mid` (a `Shelf`), `total 2`,
  `hidden_count 0`, `limit 50`, `offset 0`.
- `…/members?deep=true` as Ada: `members(root, deep=True)` → `[b1, b2, b3, b4, b5, b6]`
  (sub-shelves are structure); heads drop `b6`; `total 5`.
- Same as Bob: `members` → `[b1, b2, b4, b5, b6]`, `hidden_count 1` (`b3`); `total 4`.
- Bob with `limit=2&offset=2`: items `b4`, `b5`; `total 4`, `hidden_count 1` on every page.
- `…/members?deep=yes` → 400 `bad-query`; `…/members?label=x` → 400; `Accept: text/turtle` → 406.
- `GET /libraries/t/books/b1/members` → 404 (no such route: `Book` is no collection class).
- Collection of collections: shelf `all` (member class `Shelf`, not nesting) ⊇ `{s1}`, `s1 ⊇ {b1}`:
  `?deep=true` lists `s1` as a `Shelf` document and `b1` as a `Book` document, `total 2`.

Idempotency: a read; it writes nothing, so retrying it is safe. Two pages read at different times
may disagree if the collection changed between them, as listings do.

### Anti-patterns
| Don't | Do instead | Why |
|---|---|---|
| Walk the tree in the router, or page inside `_gather` | Call `Collaboration.members` and slice its answer | DEC-5: one walk, one visibility rule |
| Count `hidden_count` per page | Take `members()`'s count of the whole walk | DEC-3: stable across pages, no leak by `limit` |
| Render every item with the route's class or the member class | `Documents.served_class` of the item's own types (PD-5) | a collection of collections mixes classes |
| Pass the query string to `list_request` as it is | Take `deep` out first, then refuse filters and `sort` | `deep` would read as a filter; filters are a no-go |
| Read every member's graph before paging | `heads` for all, `get_graph` for the page only | a page needs at most `limit` graphs |
| Edit a generated file or a golden by hand | `make generate`, `make refresh-served-golden` (the lead) | AGENTS.md principle 2 |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| No or bad token | `Gate.caller` | 401 `invalid-token` |
| Caller can see nothing of the collection, or it is not stored | `Gate.aggregate` / heads step 3 | 404 `not-found` |
| Caller may see but not read the collection | `Gate.aggregate` | 403 `forbidden` |
| The IRI at this `rp_path` holds an aggregate of another class | heads step 3, no type of the route's class | 404 `not-found`, as the read route |
| `Accept` neither JSON nor JSON-LD | `accepted_listing_type` | 406 `not-acceptable`, before any read |
| `deep` not `true`/`false`, or given twice | `member_query` | 400 `bad-query` |
| `limit` or `offset` out of range, or not a whole number | `list_request` | 400 `bad-query` (the listings' text) |
| A filter, `absent` or `sort` parameter | `member_query` | 400 `bad-query` |
| A member the caller may not read | `members()` | not listed; counted in `hidden_count` if named |
| A member that only meets a rule and is unreadable | `members()` | neither listed nor counted (spec, rule requirement) |
| A named member whose aggregate was deleted, that the caller may read | no head in step 5 | not listed, not in `total`, not hidden (DEC-6) |
| A named member whose aggregate was deleted, that the caller may not read (a Prohibition on its IRI) | `members()` counts it before step 5 | stays in `hidden_count`, `members()`'s count (DEC-5); the route cannot tell it from a stored one without looking past the caller's access; the how-to says so |
| A member deleted between step 5 and step 6 | `get_graph` raises `NotFound` | skipped; that page has one item fewer, `total` unchanged |
| A member typed with no served class | `Documents.served_class` | `StoredDataInvalid`, 500 `internal-error` |
| A cycle in a collection of collections | `_gather` visits each collection once | the read ends; each member once |
| An unreadable sub-collection in a deep read | `members()` | counted once, not entered |
| A stored collection that does not decode, or whose member class or rule the schema no longer accepts | `members()` | `StoredDataInvalid`, 500 `internal-error` |
| `offset` past the end | slice | 200, `items: []`, same `total` |
| Tenant database gone | the session | `DatabaseGone`, answered as every route answers it |
| A consumer registers its own route at the same path | FastAPI takes the first registered | documented in the how-to; the generic router is built at install, before the consumer's routes |

## Risks / Trade-offs

General risk questions (R-0002): what outside could change, who is hurt, what we do.

- **RISK-1 Page cost grows with the tree.** Each page walks the whole tree (one read per readable
  nested collection, F-1 of nested-collections) and asks `heads` for every readable member
  (one query). Then it reads each item's graph with its own `get_graph`, one after the other:
  up to `limit` queries per page (50 by default, 200 at most), where a listing reads its page in
  one `session.page` query. A page of members therefore costs 2 + `limit` queries plus the walk.
  A tenant with thousands of members in one tree gets slow pages. Likelihood low (the consumer's
  collections hold tens to hundreds), impact a slow read for that collection's readers.
  Accepted at MEDIUM; the how-to states the bound. If measured slow, a follow-up caches the walk
  or pages it by IRI, and adds a `Session` read of several graphs in one query.
- **RISK-2 The consumer's shape changes.** Closed: the developer chose a page of documents (Q-1),
  the shape MWB2's step already reads (`items[].id`).
- **RISK-3 Overlap with `listing-curie-filter`.** That change leaves `list_request` as it is (it
  expands values in `Listings.plan`, its PD-2) and edits one call in `DocumentApi.listing` (its
  PD-3); it adds `Documents.expand_iri` to `api/services/documents.py` and tests to
  `tests/unit/api/test_documents.py` and `tests/integration/api/test_router.py`, the files this
  change edits too (PD-3, PD-5, tasks 1.2, 1.6). The overlap is textual, never semantic: this
  route calls no `Listings.plan`. Likelihood certain if both are open at once, impact a rebase.
  Mitigation: whoever merges second rebases; the tests here check the status and slug of a
  refused filter, not its text. (Delivery, L2+L3 W5:) it also touches `openapi.py`,
  `test_openapi.py`, the served OpenAPI golden and the toy's generated manifests: those are
  regenerated on the rebase (`make generate`, `make refresh-served-golden`), never hand-merged.
- **RISK-4 A new served model changes the toy's goldens.** The OpenAPI and TypeScript goldens
  change by `MemberPage` and the new operations. Likelihood certain, impact none if deliberate.
  Mitigation: task 1.5 refreshes them through the make target and the reviewer reads the diff.
- **RISK-5 Untyped items in the generated TypeScript.** A client gets `{ id: string } & Record<…>`
  items and must narrow them itself. Accepted (Q-5); a typed item is a follow-up.
- **RISK-6 A deleted member drops silently.** A client cannot tell from the HTTP answer that the
  collection names a member that is gone; `GET …/{id}` still shows it in `has_part`. Accepted
  (DEC-6); the how-to says so.

## Delivery decisions

Taken by the lead in the epic session (R-0007); shown to the developer for validation at the end.

- **D-1 Serena reads only.** The session's Serena exposes no project activation, and its active
  project is the main checkout; a Serena edit would land there (P-0017). Builders read with Serena
  where its paths are the worktree's, and edit only with Edit/Write on absolute worktree paths
  (P-0018). The worktree is at `../rp-wt/collection-members-route`, as the developer named it,
  not `.worktrees/` (P-0015, P-0017): the developer's instruction for this epic.
- **D-2 The adversarial tester** runs right after task 1.3 (the handler, PD-3: the visibility
  boundary and the paging of DEC-3), per `develop/agents.adoc#challenge`, on 1.3's diff only. It
  writes only its own test file, so it runs in parallel with tasks 1.4 and 1.5.
- **D-3 Tasks 1.4 and 1.5 in one brief.** A route is registered only through
  `AggregateOpenApi.<op>().add_to` (F-4, F-7), so the registration of 1.4 needs the
  `AggregateOpenApi.members` of 1.5. One builder does 1.4 then 1.5, test-first each; one commit
  each.
- **D-4 Task 1.1's builder part and 1.2 in one brief.** 1.1 leaves two tests and one export; 1.2
  follows on it. One builder does both, one commit each.
- **D-5 Parallel builders ahead of the roadmap.** Task 1.8 (docs, one page) ran beside 1.3, and
  tasks 1.6 and 1.7 (tests only) beside 1.4 and 1.5, once the route was registered in the working
  tree: their files are disjoint, and they describe or exercise behaviour the PLAN fixes. A gate
  run that one builder's file broke for another is trigger T2; the lead re-runs the narrow gate.
- **D-6 Authority (developer, 2026-11-28).** For this epic only: the lead pushes, opens the PR,
  merges without waiting for CI using admin rights, and closes the epic (archive); the acceptance
  demo is skipped (`evidence/acceptance.md`). The local full gates (`make check-all`,
  `make test-containers`) still run before the merge (R-0001).
- **D-7 Impact before the stage commit.** GitNexus `detect_changes` against `origin/develop` rates
  the diff critical (38 symbols, 63 affected). In hand-written code the only removed lines are four
  imports and `component_roots`' return line; every other change is an addition, so the listed
  `replace`, `remove`, `_version_of`, `ProblemKind` and `TenantOpenApi` are attributed by line
  shift, not edited. Reported to the developer in the PR; not blocking.
- **D-8 Gates stopped in the shared queue.** Several builders' `make test-changed` runs were
  stopped at the 30-minute background limit while queued behind other sessions' lanes. Each builder
  ran its narrow tests and `make check-quality`; the lead's `make check-all` is the lane run for all
  of them (recorded per commit as `Re-run: T1`).
- **D-9 A rendered sub-collection shows its own `has_part`** (L1 W1). On a plain read, a readable
  sub-collection is an item rendered as `GET …/{id}` renders it, so its `has_part` may name members
  the caller may not read. The route adds no exposure the read route does not have; filtering
  `has_part` would be a second visibility rule (DEC-5 rejects one). "Fails when … its IRI shows in
  an answer" means as an item or through the counts. The how-to says so.
- **D-10 Findings of the review set, decided (P-0005: L2+L3 stage pass, L1, L2, L3, L4+L5).** No
  Critical finding was raised. Accepted for the one fix pass:
  - **F-1 (re-labelled Critical: hard rule P-0007, carried by every brief)** — request bodies built
    as bare dicts in the new tests (`test_collection_members_route.py`, the attack file, the
    feature steps, `tests/integration/api/test_router.py`); build them through the toy's model
    builders (`tests/toy.py` `shelf()`, `body_of`).
  - **F-2 the sort of the tester's tests** (stage loop step 4): keep the tests that alone cover a
    scenario or an error-matrix row (L2's keep list), reduce the hidden-walk matrix, delete the
    duplicates and the vacuous ones (L2 W4, L2+L3 W1), move the shared `Library` fixture into one
    helper module both files import (L4+L5 W1).
  - **F-3 docs owed** — the route table of `reference/http-api.adoc` lists the members route (L2
    W2); the how-to states D-9.
  - Under the floor (not fixed here): L3 W1/L2+L3 W3 handler logic in the edge (PD-3 chose it; a
    services function is a follow-up if Python callers need paging); L3 W2 and L4+L5 W2 duplicated
    head check and paging-only parse; L3 items 3, 4, 6, 7 and L4+L5 items 4–6 (`_item` reuse, `DEEP`
    home, `URIRef`/`str` idioms, `served_class` lookup, `collection_classes` called per class);
    L1 2–4 (unbounded `heads` list — RISK-1 and #493; a debug log of the skipped race; the
    `StoredDataInvalid` text); L2 W1/L2+L3 S1 the spec scenario "a shelf's own members" uses other
    data than the signed-off feature (both tested, same behaviour); L2 W3/L2+L3 S3 no route-level
    test of the 500 for an unserved type (the function is tested); L2 suggestions on
    `test_member_page.py` and the `# X3` marker's line; L2+L3 W5 RISK-3's file list (corrected
    below). L3 item 5 / L2+L3 W4, the `cast` over the generated optional `limit`/`offset` and
    `head_iri`, is a workaround of our own typing: follow-up issue, not fixed here.
    The attack file keeps its name (a rename needs a shell move); its docstring says what it holds.
  Follow-ups filed: #493 (one query for a page's graphs, RISK-1), #494 (required paging and head
  slots, one paging-only parse).
- **D-11 One full-gates run, after the fix pass.** The pre-PR `make check-all` on `ff3d14a6` passed
  its quality half (spec, docs, architecture, lint, types) and then waited in the shared test queue
  behind another session's lane; the developer asked for the shortest path to the merge. The lead
  stopped it before its test lane and ran the full gates once on the post-fix head (T3), which
  covers every commit the first run would have. A departure from "once before the PR and once
  after the fix pass", reported to the developer.
- **D-12 Targeted test runs instead of the full lanes (developer, 2026-11-28).** The developer asked
  to minimise test runs and skip the expensive ones where the result is certain. The queued
  `make check-all` on `e3666262` was stopped after its quality half passed (spec, docs,
  architecture, lint, types, generated code fresh). In its place: the one Fuseki test of task 1.6
  alone (passed), and one pytest run of every test file the branch touches plus the guards it can
  reach (goldens, contract, public surface, snapshot, tooling). The rest of the suite ran green on
  this branch's earlier seed runs, and no production code changed after them except the route's
  registration and OpenAPI, whose tests are in that run. `make test-containers` is not run whole:
  no adapter changed. The two spec scenarios "a shelf's own members" and "a deleted member" are
  now tested with the spec's own data (the EPIC's shape), the feature file keeping its signed-off
  data.

## Open Questions

None. The developer answered Q-1 to Q-5 on 2026-11-28 as recommended (`inputs/qa.md`): DEC-2,
DEC-3, DEC-4, DEC-6, PD-7.
