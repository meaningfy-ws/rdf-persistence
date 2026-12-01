# Design: collections-of-route

> Derives from: EPIC `collections-of-route` (`proposal.md`, issue #567). Its DEC-1 to DEC-7 are
> cited, not restated. Planning decisions are D-n, each a heading (`design.md#d-1`, …).

## Context

The code facts, with line anchors on `develop` at `f3f2819b` (v0.22.0), are in
[`inputs/code-facts.md`](inputs/code-facts.md); the builder re-reads them after task 0.1.

## Goals / Non-Goals

**Goals:** the ADDED requirement of `specs/rp-service-api/spec.md`, the two MODIFIED requirements
of `specs/rp-reference-collections/spec.md`, and the scenarios of
`features/collections_of_route.feature`, in one stage.

**Non-Goals:** the EPIC's No-gos; any change to which collections `collections_of` lists.

## Decisions

### D-1

**The models** (DEC-2, DEC-5). In `rp_api_entrypoints.yaml`, after `ReferrerPage`, two classes:

- `CollectionRef` (`class_uri: rp:CollectionRef`), slots `collection` (`range: uri`, required),
  `collection_class` (string, required), `collection_rp_path` and `collection_id` (string,
  optional, set together), `by_rule` (`range: boolean`, required).
- `CollectionPage` (`class_uri: rp:CollectionPage`), slots `collections` (`range: CollectionRef`,
  multivalued, `inlined_as_list`, required) and the existing `total`, `limit`, `offset`,
  `hidden_count`, each required, as `ReferrerPage` uses them.

New slots there: `collections`, `collection`, `collection_class`, `collection_rp_path`,
`collection_id`, `by_rule` (six). In `rp_collaboration_services.yaml`, one new slot `by_rule_iris`
(`range: uri`, multivalued, optional, "Of the listed IRIs, those held by a rule only, not named"),
added to `MemberList`. The lead runs `make generate`, then `make refresh-snapshot`,
`make refresh-surface` and `make refresh-served-golden`, and reads each diff: exactly these two
classes and seven slots, and nothing else.

### D-2

**The service** (DEC-4, DEC-5), `ReferenceCollections`:

```python
def _listed(self, named, ruled=frozenset(), *, count_ruled: bool = False) -> MemberList:
    readable = {i for i in named | ruled if self._may(i, Action.READ)}
    hidden = (named | ruled) - readable if count_ruled else named - readable
    by_rule = sorted((readable & ruled) - named)
    return MemberList(member_iris=sorted(readable) or None, hidden_count=len(hidden),
                      by_rule_iris=by_rule or None)
```

`collections_of` ends `ruled = await self._rule_holders(iri)` then `return self._listed(named,
ruled - named, count_ruled=True)`: `member_iris` and `hidden_count` stay as today (the union and the
hidden set are unchanged). `members` keeps `self._listed(named, ruled)`. The docstrings of
`collections_of` and `members` (here and in `Collaboration`) name `by_rule_iris`.

### D-3

**The route** (DEC-1 to DEC-4), `DocumentApi.collections` in `router.py`, beside `referrers`,
shaped as `members` (one session held open):

1. `paging = page_request(params, COLLECTIONS_REFUSAL)` (text: "the collections of an aggregate
   are listed by IRI; only limit and offset are taken"): 400 before any read.
2. `async with kit.session(tenant, principal) as session:` `_require_stored(session, iri)` (404);
   inside it, `async with kit.collaboration(checked) as collaboration:` `listed = await
   collaboration.collections_of(iri)`; after that block, still in the session, `heads = await
   session.heads(listed.member_iris or [])` (IRI order).
3. `items = collection_items(kit.view, kit.iris, listed, heads)`, a pure module function: one
   `CollectionRef` per head, in head order; `collection_class` is the first name, in name order,
   of the collection classes among `head_types`; `by_rule` is `head_iri in listed.by_rule_iris`;
   `located(view, iris, name, iri)` sets `collection_rp_path` and `collection_id`, or neither. An
   IRI of `member_iris` with no head (deleted since), or a head with no collection class, gives no
   item.
4. `CollectionPage(collections=items[offset:offset + limit], total=len(items), limit=…,
   offset=…, hidden_count=listed.hidden_count)`, `model_response` (JSON).

Registration: `build_router` computes once `has_collections = any(cls.name in
collection_classes(kit.view).values() for cls in kit.documents.aggregates.values())`: some
**served** class is a collection (the mixin itself, which `collection_classes` also returns, never
is). It passes the flag to `add_aggregate_routes`, as `stored_file`; when true,
`docs.collections().add_to(router, f"{member}/collections", HTTPMethod.GET, collections)` beside
`referrers`, before the service-written return, the closure taking `checked = may_read`.

### D-4

**The OpenAPI operation**, `AggregateOpenApi.collections()`: as `referrers()`, answering
`CollectionPage`, `(*_READS, problems.BAD_QUERY)`, `_PAGING`, summary "List the collections that
hold a {class}".

### D-5

**Docs.** `reference/http-api.adoc`, *The routes*: the row `…/{id}/collections` (`GET`, `read` on
it, linking the how-to); *Listings and paging*: `CollectionPage`. `howto/reference-collections.adoc`:
*Find the collections of a resource* names `by_rule_iris`; a new section `[#collections-over-http]
== Find the collections over HTTP` (request, page, `by_rule`); *Members and collections the caller
may not read* says a hidden ruled holder is counted. `CHANGELOG.md` *Unreleased*: the route on every
served root (a consumer route at that path is now shadowed), `CollectionPage`, `by_rule_iris`. No
new page, so `questions.adoc` is unchanged.

### D-6

**Build order and rebase.** Task 0.1 waits for `toy-service-without-workarounds` to merge (it adds
`…/{id}/transitions` and two classes to `rp_api_entrypoints.yaml`). Shared with it: `router.py`,
`openapi.py`, `rp_api_entrypoints.yaml` and all that `make generate` and the refresh targets write
from it, `test_openapi.py`, `http-api.adoc`, `CHANGELOG.md`, `scenario-map.csv`;
`batch-class-reads` shares only the last two. **Rebase rule:** a conflict in a generated file or
golden is never merged by hand: take `develop`'s side, run `make generate` and the refresh targets
of D-1 again, commit the result; a hand-written file keeps both sides.

## Algorithm / approach

Worked example. Toy tenant T; poetry book b3; shelf s1 names b3; shelf s2's rule is `genre =
poetry`; shelf s3 names b3 and its rule also selects it; shelf s9 collects `Shelf` with an empty
rule (every shelf), so its member class is not `Book`. Ada reads all; Bob may not read s2.

- Ada: `GET /…/T/books/b3/collections` → 200 `{"collections": [{s1, Shelf, shelves, id1,
  by_rule: false}, {s2, …, by_rule: true}, {s3, …, by_rule: false}], "total": 3, "limit": 50,
  "offset": 0, "hidden_count": 0}`; s9 is not asked (its member class is not `Book`).
- Bob: the same request → `[s1, s3]`, `total` 2, `hidden_count` 1; "s2" is nowhere in the body.
- Ada with `limit=1&offset=1` → `[s2]`, `total` 3. With `sort=label` → 400 `bad-query`.
- Cost: `_require_stored`'s `heads`, `referrer_rows`, `heads`, `graphs_with`, one `ASK` for each of
  s2 and s3 (k = 2), the route's `heads`: 5 + 2. Another ruled shelf like s9 adds no query.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Read `has_part` or rules in the route | `collaboration.collections_of` once | One place decides holders and access |
| Compute `by_rule` as "not in `referrers`" | `listed.by_rule_iris` | A collection that names and selects is named |
| Count hidden holders in the route | `listed.hidden_count` | DEC-4: the service's own count |
| Merge the two hidden-count rules in `_listed` | `count_ruled` | `members` must not count rule-only hidden members |
| Register on `bool(collection_classes(view))` | a served class is a collection (D-3) | the mixin is always in that map |
| Hand-merge a generated file on rebase | `develop`'s side, `make generate` | D-6 |

## Error matrix

| Failure mode | How it is detected | Expected handling | Test |
|---|---|---|---|
| The caller sees nothing of the aggregate | `gate.aggregate` | 404 `not-found` | T2 |
| The caller sees it but may not read it | `gate.aggregate` | 403 `forbidden` | T2 |
| No stored aggregate at the id, or one of another class | `_require_stored` | 404 `not-found` | T2 |
| A parameter other than `limit`/`offset`, or one out of range | `page_request` | 400 `bad-query`, before any read | T2 |
| No served class is a collection (with or without `rp_collections` imported) | `has_collections` false | no route: 404; no OpenAPI operation | T3 |
| A holder the caller may not read | `_listed` | counted in `hidden_count`, never named (DEC-4) | T1, T2 |
| A holder that names and selects | `_listed` | listed once, `by_rule` false | T1, T2 |
| A listed holder with no head (deleted since) | `collection_items` | no item; `total` counts the items | T6 |
| A holder whose class is not a served root | `located` | `collection_rp_path`, `collection_id` absent | T6; `located`: `tests/unit/collaboration/test_referrer_location.py` |
| A ruled collection the schema no longer accepts | `_require_served`, `_stored_valid` | 500 `internal-error`, the collection named only if readable (RISK-3) | T2 |
| A parent-class rule and a stored subclass | `matches` is exact | not a holder (as `members`); unchanged | `collections_of`'s tests |
| The aggregate is itself a nested collection | `referrer_rows` | its direct holders only (No-gos) | `collections_of`'s tests |
| The tenant is set aside | `kit.collaboration` | 503 `tenant-behind`, as the other routes | not re-tested: `kit.collaboration` is unchanged and the route adds no branch for it |

## Risks / Trade-offs

All proposed by the planner and **accepted by the owner on 2026-12-01**, as written.

- **RISK-1** `toy-service-without-workarounds` is not merged when the stage starts and edits the
  same files and goldens. Likelihood high if started early; impact: a second regeneration and golden
  conflicts. We do: D-6 and task 0.1.
- **RISK-2** A reader learns that a collection it may not read selects an aggregate it may read
  (DEC-4). Who: a rule's author whose collection is hidden. Likelihood medium; impact low (no IRI,
  rule or content). We accept; the how-to says so. The owner may choose `inputs/qa.md` Q-4 b.
- **RISK-3** One stored ruled collection the schema no longer accepts makes the route 500 for every
  aggregate of its member class (today's `collections_of`, documented under *Limits*). We accept,
  as for the Python call.
- **RISK-4** A consumer serves its own route at `…/{id}/collections`: the generic route now answers
  first. Likelihood low; impact medium. We do: the CHANGELOG and the #567 comment name the path.
- **RISK-5** Many ruled collections of one class: k `ASK`s per request and every ruled graph loaded.
  We accept (DEC-6); T4 pins k, IT-05 the timing.
- **RISK-6** A consumer compares a whole `MemberList` with `==`: the new field differs when a rule
  holds. Likelihood low, impact low. We do: the CHANGELOG names the field.

## Tests

Tier unit unless named; each written first and seen red.

| Id | Proves | File |
|---|---|---|
| T1 | `by_rule_iris` of `collections_of` (named, ruled, both ways, none → absent) and of `members` (named and ruled, and `deep`); `member_iris` and `hidden_count` unchanged; a hidden ruled holder counted, a hidden rule-only member not | `tests/unit/collaboration/test_collaboration_collections.py` |
| T2 | the route on the worked example (Ada, Bob, paging, the same counts on every page); 400 for `sort=label`, `by_rule=true`, `limit=0`; 404 for no aggregate, one of another class, a caller who sees nothing; 403 for a caller who sees but may not read; a service-written root has the route; 500 `internal-error` for a bad rule collection stored past the guard (as `test_collaboration_collections_adversarial.py` l.1160) | `tests/unit/api/test_collections_route.py` (new; set up as `test_referrers_route.py`) |
| T3 | the operation under every path `add_aggregate_routes` serves for the toy, answering `CollectionPage`; no operation and 404 for the `PARTIAL` fixture and for a copy of it in `tmp_path` that also imports `rp_collections` | `tests/unit/api/test_openapi.py`, `tests/unit/api/test_collections_route.py` |
| T4 | the cost: the `query` calls of one request (a counting wrapper on the fake store, as IT-05 wraps `update`) grow by exactly k for k ruled collections of `Book`, by 0 for ruled collections of `Shelf` | `tests/unit/api/test_collections_route.py` |
| T5 | the scenarios of `features/collections_of_route.feature` | feature: `tests/feature/collections_of_route.feature`, `tests/feature/test_collections_of_route.py` (new) |
| T6 | `collection_items`: a `member_iris` IRI with no head gives no item; a head of an unserved collection class gives an item without `collection_rp_path`/`collection_id`; `by_rule` from `by_rule_iris` | `tests/unit/api/test_collections_route.py` |

IT-05 is kept as is. No test is moved or rewritten. `tests/audit/scenario-map.csv` is strict: each
new test gets its row, and each new or modified spec scenario is named by a row.

## Delivery decisions

Taken by the lead during delivery (R-0007), for the owner's validation at the end.

- **DD-1 Builder gate.** `tasks.md` and the session prompt name `make test-changed
  check-quality` per task and a `make test-seed` at stage start; `AGENTS.md`, `develop/agents.adoc`
  (gates) and P-0049/P-0022 (newer) name `make lint check-quality` and no seed. The prompt asks
  for gates "as AGENTS.md", so builders run their edited test files and `make lint check-quality`
  once; the lead runs no seed. `make check-all` before the PR runs every test.
- **DD-2 Worktree.** `../rp-wt/collections-of-route`, as the session prompt says, not
  `.worktrees/` (P-0015); the main checkout is untouched (P-0017's purpose).
- **DD-3 `public-surface.json`.** D-1 lists it among the regenerated files; `make
  refresh-surface` leaves it unchanged (it does not list generated classes), so 1.1 commits no
  change to it.
- **DD-4 Golden.** The toy OpenAPI golden gains 13 `GET …/collections` operations (one per served
  root) and the `CollectionPage` and `CollectionRef` components, nothing else (checked as JSON).
- **DD-5 Tests.** T3's "PARTIAL fixture" cannot be served (no tenant root); 1.3 uses the toy
  library copied to `tmp_path` without its collection classes, with and without `rp_collections`.
  T2's 500 stores the bad rule past the write guard with an `# X3` mark. The feature tests of 1.4
  were written after the route, so their first red run was a step-pattern error, not a missing
  behaviour.

### Review findings (stage 1, one pass L2+L3)

No finding was labelled Critical. F-1 and F-2 are re-labelled Critical by the lead: each breaks a
written project rule (the testing checklist's "never patch toolkit code except the five marked
kinds"), not a preference, and each fix is a test-only change of a few lines. Accepted:

- **F-1** (W1) T4 patches `FakeStore.query` with `monkeypatch`, unmarked, where the testkit already
  counts calls (`FakeStore.sent("query")`): the testing checklist forbids patching toolkit code
  outside `# X1`–`# X5`. Fix: count with `store.sent("query")`, no patch.
- **F-2** (W2) T2's 500 writes the private `session._write_guards` under `# X3`, but a real seam
  exists (`fake_session(store, guards=None)`, as the adversarial precedent does). Fix: store the
  bad rule through that seam, no mark. Done with the public `open_session(store, database=…,
  guards=None)`: `fake_session` always writes to its own `"fake"` database, which the route does
  not read (follow-up in `tasks.md`).
- **F-9** (S9) `tasks.md` 0.1 and the roadmap unticked: lead-fixed.

Under the floor (not fixed in this stage, each for the reason given):

- **W3** The unit route tests repeat the feature scenarios over the same fakes (P-0048). T2 is in
  the gated PLAN; trimming it is a re-plan, so it is the owner's call (follow-up below).
- **S4** The three model tests of 1.1 test generated fields; they are 1.1's planned tests.
- **S5** Tuple asserts and a branch on `who` in one parametrised test: style.
- **S6** T6's "no address" case uses a foreign IRI, not an unserved class; `located`'s class
  branch is tested in `test_referrer_location.py`.
- **S7** `collection_items` names the class in the entrypoint by name order (D-3 placed it there);
  a subclass may lose to its parent's name. Follow-up: name by the services' most-specific rule.
- **S8** `CollectionPage` joins `MemberPage` in the components whenever `rp_collections` is
  imported, as `MemberPage` already does; no operation refers to it then. Harmless.

## Open Questions

None. The owner accepted DEC-1 to DEC-7, RISK-1 to RISK-6, the scenarios and the byte overrun
of this file on 2026-12-01 (`inputs/qa.md`, *The owner's answers*).
