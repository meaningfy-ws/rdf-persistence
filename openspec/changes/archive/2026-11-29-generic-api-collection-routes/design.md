<!-- PLAN (design half) of generic-api-collection-routes. PLAN = this file + tasks.md.
     Read against develop at 8d3a0b1a (after collection-members-route, PR #490). -->

# Design: generic-api-collection-routes

> Derives from: EPIC `generic-api-collection-routes` (proposal.md), DEC-1 to DEC-13; issues #494,
> #486, #488, #487. Every DEC and PD here was decided by the lead for the developer on 2026-11-28
> (DEC-12, DEC-13 on 2026-11-29, after gate run 1) (owner away); revisit at sign-off.

## Context

Facts that shape this PLAN (file and symbol named so a builder can check each):

- **F-1** `ListRequest.limit`/`offset` carry `ifabsent` 50 and 0 but are generated `_Optional[int]`
  (`persistence/services/generated/rp_persistence_services.py`). Callers work around it:
  `router.py` `member_query` (`cast(int, …)` twice), `TenantApi.listing` (two `assert … is not None`),
  `listing.py` `Listings.plan` (two asserts). A required slot with `ifabsent` generates
  `int = _Field(default=N)` (e.g. `max_roots` in `rp_persistence_settings.yaml`).
- **F-2** `AggregateHead` (`rp_persistence_services.yaml`) has `head_iri` (`uri`), `head_types`
  (`uri`, multivalued) and `head_version`, all optional; `Session.heads` always sets all three
  (`session.py` `heads`). Callers write `head_types or []` (`router.py` members,
  `write_guards.py` `_exact_heads`, `aggregate_validators.py`, `reference_collections.py` ×3,
  `session.py` near line 2067) and `cast(str, member.head_iri)` (`router.py`).
- **F-3** `Documents.family(cls) -> set[URIRef]` (`api/services/documents.py`) holds the IRIs of a
  class and its descendants; `DocumentApi.members` converts each head type with `URIRef(t)` to
  intersect it; `Aggregates._require_class` intersects it with `RDF.type` objects of a graph.
- **F-4** `Collaboration.referrers(iri, *, class_name=None, slot=None) -> ReferrerList`
  (`collaboration/services/collaboration.py`) checks `read` on `iri` and that it is an aggregate
  IRI, reads `session.referrer_rows(iri)`, keeps the referrers `readable_referrers` allows (the same
  callable the generic DELETE passes for its 409 body), and answers items sorted by
  (IRI, class, slot), each a `Referrer` with `referrer_rp_path`/`referrer_id` where located, plus
  `hidden_count` (unreadable referrer aggregates, each once). It reads no head: for an IRI with no
  aggregate it answers an empty list.
- **F-5** `Collaboration.delete_cascade(collection, if_version)` (`reference_collections.py`) checks
  `delete` on the collection and each member (`Forbidden`), refuses more than `max_roots`
  (`CommitTooLarge`), and removes the collection and its direct members in one
  `session.transaction(readable=…)`; a member of a refusing class referred to from outside raises
  `InUse` (filtered by `readable_referrers`). It raises `BadQuery` when `collection` is no reference
  collection, `NotFound`, `Conflict`, `StoredDataInvalid`. It removes graphs only, not blobs.
- **F-6** `DocumentApi.remove` (`router.py`) resolves `If-Match` with `matched_version` and calls
  `Aggregates.remove`; the problem handler turns `InUse` into the `in-use` problem with `locate`
  (`problems.py` `install_problem_handlers`, `in_use_problem`).
- **F-7** `Session.transaction(served=None, *, readable=None)` collects `add_graph`, `replace_graph`
  and `remove` and sends one update request on a clean exit; a second change of one aggregate is a
  `ValueError`; a failed guard is a `Conflict` whose `iris` names the roots. The write guards get a
  `GuardContext` whose `collected` holds the transaction's pending triples; the cycle check
  overlays them on stored state (`write_guards.py` `_check_no_cycle`, `_collected_or_stored`). One
  activity is recorded per commit.
- **F-8** `Aggregates.create`/`replace`/`remove` (`api/services/aggregates.py`) each open their own
  `tenant_session(tenant, principal, may_read=…)` and session-level change; `_triples` parses and
  validates a body; `replace` keeps `internal` values and refuses foreign parts; the tenant root's
  replace runs `vet_root`.
- **F-9** `Gate.tenant(action)` and `Gate.aggregate(rp_path, action)` (`auth.py`) are dependencies;
  `kit.rules.require(caller, access, iri, action)` raises `NotFound` (nothing visible) or
  `Forbidden`. A create needs `modify` on the tenant, a replace `modify` and a delete `delete` on
  the aggregate (`add_aggregate_routes`).
- **F-10** The problem handlers receive the `Request` (`toolkit_error`, `invalid_body`); a rule's
  refusal is answered with the consumer's own problem as built (`refusal_response`).
- **F-11** The toolkit reserves path segments starting `rp-` (`checks/hard.py` `RESERVED_PREFIX`);
  the events route is `/{tenant_segment}/{t}/rp-events`, registered before the aggregates.
- **F-12** The toy schema (`tests/fixtures/library/books.yaml`): `Book` (`books`), `Shelf`
  (`shelves`, `ReferenceCollection`, open member class, may nest), `BookCollection`
  (`book-collections`), `Author` (`authors`, `rp_on_referenced_delete: refuse`), `Book.written_by`
  → `Author`. `max_roots` is 500 by default and set per test through the mapper settings.
- **F-13** Consumer (v2-03-collection-management, read-only): P-6 reads holders before a delete
  and splits them by class on the client; P-5 moves by two `PUT`s (target first) and RISK-1 accepts
  the half state; its proposal's no-go "No delete with members" waits on #488; P-11 reads only
  `items[].id` of a members page.

## Goals / Non-Goals

**Goals**
- G-1 (#494): no cast, assert or conversion around paging slots or head slots; one paging parse.
- G-2 (#486): every aggregate class serves its referrers, paged, by the 409's visibility rule.
- G-3 (#488): every client-deleted collection class deletes with its members on request.
- G-4 (#487): one all-or-nothing write of several aggregates, each checked as its own route.
- G-5: the OpenAPI document and the served TypeScript describe all three routes.

**Non-Goals**: the EPIC's no-gos; any change to `referrers`, `delete_cascade`, `Session.transaction`.

**How the work succeeds, fails and is checked (R-0003)**
- Succeeds when: every scenario of the spec delta passes on the fakes (unit and feature tiers);
  the referrers read, the cascade and a refused batch pass on Fuseki; the contract test passes
  with the new operations; the goldens (served OpenAPI and TypeScript), `openapi-components.json`,
  the model-shape snapshot (`tests/fixtures/model-shape.yaml`) and `public-surface.json` change
  only by the new routes and models and by #494's required slots (`required: [limit, offset]` on
  `ListRequest`, non-optional `AggregateHead.head_*`); the existing
  suite passes unchanged after #494 (no behaviour change); `grep` finds no `cast(int, request`,
  `head_types or []`, `assert paging.limit`, `assert request.limit` in `rdf_persistence/`.
- Fails when: a referrer the caller may not read is named, or `hidden_count` changes with `limit`;
  a cascade or a batch deletes or writes anything when it answers a refusal; a batch operation
  passes a check its own route would refuse; a plain DELETE of a collection deletes members.
- Checked by: the tests named in tasks.md, `make check-all`, `make test-containers` (stage 2:
  the Fuseki batch test), `openspec validate generic-api-collection-routes --strict`.

## Decisions

### Stage 1

- **PD-1 Models, one `make generate` (DEC-2, DEC-4).** The lead edits, then runs `make generate`:
  - `rp_persistence_services.yaml`: `ListRequest` `slot_usage` `limit` and `offset` add
    `required: true` (their `ifabsent` stays); `AggregateHead` gains `slot_usage` with
    `head_iri`, `head_types`, `head_version` `required: true`.
  - `rp_api_entrypoints.yaml`: `ReferrerPage`, `class_uri: rp:ReferrerPage`, title "Referrer page",
    description "One page of the aggregates that refer to one aggregate and that the caller may
    read, and the number of referrer aggregates left out because the caller may not read them";
    slots `referrers` (`inlined_as_list: true`), `total`, `limit`, `offset`, `hidden_count`, all
    required. Not `is_a: Page`: `Page.items` is `Any`, and a typed list is what a client needs.
  `rdf_persistence/__init__.py` exports `ReferrerPage` beside `MemberPage`.
- **PD-2 `page_request(params, refusal) -> ListRequest`** in `persistence/services/listing.py`,
  beside `list_request`: `request = list_request(params)`; a `filters` or `sort` in it raises
  `BadQuery(refusal)`; else it returns `request` (its `limit`/`offset` now `int`). Callers:
  `TenantApi.listing` ("tenants are listed by IRI; only limit and offset are taken"), `member_query`
  (its own text, after taking `deep` out), the referrers route ("the referrers of an aggregate are
  listed by IRI and slot; only limit and offset are taken"). Existing texts unchanged.
- **PD-3 `Documents.serves(cls, types: Iterable[str]) -> bool`**: `bool(self.family(cls) &
  {URIRef(t) for t in types})`. `DocumentApi.members` and `Aggregates._require_class` (with the
  graph's `RDF.type` objects as `str`) use it; `family` stays (the listing uses it).
- **PD-4 One head check, `DocumentApi._require_stored(session, iri) -> None`**: `heads = await
  session.heads([iri])`; no head, or `not documents.serves(self._cls, heads[0].head_types)`:
  `NotFound(f"no {self._cls.name} {iri}")`. Used by `members` (replacing its inline check) and
  `referrers`.
- **PD-5 Clean-up list (#494).** Remove: in `router.py` the two `cast(int, …)`s in `member_query`,
  `cast(str, member.head_iri)` in `members` (and the `cast` import if unused), the `URIRef(t)` set
  and `head_types or []` in `members`; in `session.py` `_refusing_among` the `h.head_iri and`
  test and its `head_types or []`; the `TenantApi.listing` asserts
  (through PD-2); the `Listings.plan` asserts in `listing.py`; every `head_types or []` in F-2's
  files (now `head_types`). `str(h.head_iri)` wrappers stay (no behaviour; out of scope).
  Behaviour-preserving: existing tests stay as they are; new tests only for PD-2, PD-3, PD-4.
- **PD-6 The referrers handler, `DocumentApi.referrers(request, caller, checked)`**:
  1. `paging = page_request(request.query_params.multi_items(), REFERRERS_REFUSAL)` (a bad query
     is 400 before any read, as on the members route).
  2. `async with kit.session(tenant, principal) as session: await self._require_stored(session, iri)`.
  3. `async with kit.collaboration(checked) as c: listed = await c.referrers(iri)`.
  4. `items = listed.referrers or []`; answer `model_response(ReferrerPage(referrers=
     items[offset : offset + limit], total=len(items), limit=…, offset=…,
     hidden_count=listed.hidden_count))`, JSON only, `Accept` not negotiated (as the tenant routes:
     a referrer list is no document).
  Registered in `add_aggregate_routes` for every class, before the `is_service_written` return:
  path `f"{member}/referrers"`, GET, dependency `may_read`.
- **PD-7 The cascade (DEC-6)** in `DocumentApi.remove`: `cascade = cascade_of(params)`
  (`router.py`, beside `member_query`): absent → `False`; exactly one value `members` → `True`;
  else `BadQuery("cascade is members")`. `DocumentApi(kit, cls, *, cascades: bool = False)`: the
  default keeps `TenantApi`'s `DocumentApi(kit, kit.documents.tenant_root)` as it is;
  `add_aggregate_routes` passes `cls.name in collection_classes(kit.view).values()`, computed once;
  `cascade` on a class without it → `BadQuery("only a collection deletes its members")`. The parse
  runs before `matched_version`, so a bad query is 400 even without `If-Match`. With `cascade`:
  `expected = await matched_version(…)`; `async with kit.collaboration(checked) as c:` first the
  service-written check (DEC-13): `listed = await c.members(iri)` (shallow, as the cascade),
  `heads = await c.session.heads(listed.member_iris or [])`; for each head,
  `item_cls = kit.documents.served_class(head.head_types)`; one with
  `is_service_written(kit.view, item_cls, stored_file=stored_file_class(kit.view))` →
  `BadQuery(f"a cascade deletes no {item_cls.name}: it is written by the service")`, nothing
  deleted; then `await c.delete_cascade(iri, expected)`; 204. A member the caller may not read is
  not in `listed`; `delete_cascade` refuses it with 403 when the caller may not delete it either.
  Without `cascade`: today's path, unchanged. `delete_cascade` checks `delete` on the collection
  again and on each member (F-5).
- **PD-8 OpenAPI, stage 1.** `AggregateOpenApi.referrers()`: summary `f"List what refers to a
  {cls.name}"`, parameters `_PAGING`, 200 JSON `_ref("ReferrerPage")`, problems
  `(*_READS, BAD_QUERY)`. `AggregateOpenApi.remove()` for a collection class adds the query
  parameter `cascade` (`Schema(type="string", enum=["members"])`, "Also delete the members it names
  or its rule selects, all or nothing; the members of the collections among them stay") and the
  problems `BAD_QUERY`; `PAYLOAD_TOO_LARGE` when not already in `cascading` (a whole adds it);
  and `IN_USE` when `refusing_classes(view)` is not empty and it is not already in `refused` (a
  member may refuse when the collection class does not). No problem is listed twice. `component_roots` always adds
  `ReferrerPage` (every schema has an aggregate class). Goldens: `make refresh-served-golden`.
- **PD-9 Docs, stage 1** (paths under `docs/modules/ROOT/pages/`).
  `howto/reverse-references.adoc`: a new `[#over-http]` `== Read the referrers over HTTP` before
  `== Errors` (route, paging, counts, no label); its *Limits* item *No paging yet* reworded (the
  HTTP route pages, the Python call does not). `howto/reference-collections.adoc` `== Delete a
  collection` gains `[#cascade-over-http]` `=== Delete with its members over HTTP` (the flag, all or
  nothing, not deep, 409 and 403, service-written members refused (DEC-13), blobs left for the
  sweep (DEC-7)). Rows in `reference/http-api.adoc` `== The routes` and `user-manual/serve.adoc`
  `== The routes`. No new page, so `questions.adoc` is unchanged.

### Stage 2

- **PD-10 Models (DEC-8, DEC-9).** The lead edits, then runs `make generate`:
  - `rp_persistence_services.yaml`: enum `WriteMethod` (`POST`, `PUT`, `DELETE`); class
    `PlannedWrite`, one write the service applies: `planned_method` (WriteMethod, required),
    `planned_rp_path` (required), `planned_iri` (none for a create until minted),
    `planned_version` (the version replaced or deleted, or after `write_all` the new one),
    `planned_body` (the JSON text; none for a delete). Services-level so that `Aggregates`
    (services) may take it; plain data, so generated (PD-24, PD-28 of toolkit-v1).
  - `rp_api_entrypoints.yaml`: `WriteOperation` (`operation_method` WriteMethod required,
    `operation_rp_path` required, `operation_id`, `operation_if_match`, `operation_body` range
    `Any`); `WriteBatch` (`operations`: multivalued, `inlined_as_list`, required,
    `minimum_cardinality: 1`); `WriteResult` (`result_status`, `result_iri`, `result_rp_path`,
    `result_id` required, `result_version` optional); `WriteBatchResult` (`results`, required).
    Each slot carries a slot-level `alias:` in the `slots:` block, as `problem_type` does
    (`alias: type`): `method`, `rp_path`, `id`, `if_match`, `body`; `status`, `iri`, `rp_path`, `id`,
    `version`. The generated attribute is the alias (as `Problem.type`), so code reads `op.method`,
    `op.rp_path`, `op.id`, `op.if_match`, `op.body` and builds `WriteResult(status=…, iri=…,
    rp_path=…, id=…, version=…)`. Two classes share `rp_path` and `id` as JSON names; each keeps its
    own prefixed slot (`operation_rp_path`, `result_rp_path`) with the same alias.
  Exports: `WriteBatch`, `WriteOperation`, `WriteResult`, `WriteBatchResult`.
- **PD-11 The handler, `TenantApi.transactions(request, caller, access)`**, route
  `POST /{tenant_segment}/{t}/rp-transactions`, dependency `gate.tenant(Action.READ)`, registered
  in `add_tenant_routes` (before the aggregates, as `rp-events`). In order; nothing is opened for
  writing before step 5, so every earlier refusal writes nothing:
  1. `batch = await read_model(request, WriteBatch, kit.max_body_bytes)` (415, 413, 422).
  2. `len(batch.operations) > kit.mapper.max_roots` → `CommitTooLarge(f"a transaction holds at most
     {max_roots} operations")` (413, no index).
  3. For each operation `i`, `request.state.operation_index = i` first, then:
     a. `cls = kit.documents.aggregates.get(rp_path)`; none, or `is_service_written(view, cls,
        stored_file=stored_file_class(view))` → `InvalidBody(f"{rp_path} is not written through
        the generic routes")`.
     b. Shape: a `POST` with an `id` or without a body, a `PUT` without an `id` or a body, a
        `DELETE` without an `id` or with a body → `InvalidBody` naming the rule.
     c. For `PUT`/`DELETE`, `iri = kit.aggregates.iri_of(tenant, rp_path, id)` (404 for an id the
        policy does not mint); an IRI already planned → `InvalidBody("an aggregate is written once
        per transaction")`. The tenant root has no `rp_path`, so it cannot be named.
     d. Permission (F-9): `kit.rules.require(caller, access, tenant, MODIFY)` for `POST`,
        `require(…, iri, MODIFY)` for `PUT`, `require(…, iri, DELETE)` for `DELETE` (404 or 403).
     e. For `PUT`/`DELETE`: `expected = await matched_version(op.if_match, current)` where
        `current` reads the version as `DocumentApi._version_of` does (428 when absent or
        malformed, 409 when stale, 404 for a missing or wrong-class aggregate).
     f. `PlannedWrite(…, planned_iri=iri, planned_version=expected, planned_body=json.dumps(body))`.
  4. `del request.state.operation_index` (a commit refusal names its own, PD-12).
  5. `async with kit.collaboration(gate.authorised(caller, access, tenant)) as c:` `done = await
     kit.aggregates.write_all(tenant, principal, planned, at=mark, may_read=kit.readable_by(caller,
     access), readable=c.readable_referrers)`, `mark(i)` setting `request.state.operation_index`
     and `mark(None)` deleting it.
  6. `model_response(WriteBatchResult(results=[WriteResult(status 201/200/204, iri, rp_path,
     id = the IRI's last segment, version) …]))`, 200.
- **PD-12 `Aggregates.write_all(tenant, principal, writes, *, at, may_read, readable) ->
  list[PlannedWrite]`** in `api/services/aggregates.py`; answers the writes with `planned_iri` set
  (minted for creates) and `planned_version` the new version (`None` for a delete):
  1. For each write `i`: `at(i)`; a create mints `iri = self._iris.mint_aggregate(…)`; a create or
     a replace parses `triples, named = await self._triples(tenant, body.encode(), JSON, cls, iri,
     creating=…)` (422 as the single routes); a create naming parts → `InvalidBody`. No operation
     can name the IRI another operation of the batch creates: it is minted here, after the client
     wrote every body; a body naming an IRI not yet stored is checked as the single routes check it.
  2. One `tenant_session(tenant, principal, may_read=may_read)` and one `session.transaction(
     readable=readable)`; for each write `i`, `at(i)`, then: create → `version = await
     t.add_graph(iri, triples)`; replace → `found = await session.get_graph(iri)`,
     `self._require_class(found, iri, cls)`, the foreign-parts check, `kept =
     documents.internal_values(found[0], triples)`, `version = await t.replace_graph(iri,
     [*triples, *kept], expected)`; delete → `get_graph`, `_require_class`, `await t.remove(iri,
     expected)`. Guards run here (F-7), so a guard's refusal carries its operation's index. After
     the loop, before the block exits, `at(None)`: a commit refusal names its operation itself.
  3. The block's clean exit commits. A `Conflict` (or a subclass: `InUse`, `KeyConflict`) raised by
     the commit: `at(j)` for the lowest `j` whose IRI is in `error.iris`, if any (else the index
     stays `None` and no header is sent); re-raise.
  `at: Callable[[int | None], None]`; the handler's `mark(None)` deletes
  `request.state.operation_index`.
  The parts `create`/`replace`/`remove` share with it (`_triples`, `_require_class`, the
  foreign-parts check, `internal_values`) are called, not copied; the foreign-parts check becomes
  a private method both use.
- **PD-13 The index header.** `negotiation.py`: `OPERATION_INDEX = "Operation-Index"`. In
  `install_problem_handlers`, `toolkit_error` (both its branches, `RuleRefusal` included) and
  `invalid_body` add `{OPERATION_INDEX: str(i)}` to the response headers when
  `getattr(request.state, "operation_index", None)` is an `int`. No other route sets it.
- **PD-14 OpenAPI, stage 2.** `TenantOpenApi.transactions()`: summary "Write several aggregates in
  one transaction", body `_body(_ref("WriteBatch"))`, 200 `_ref("WriteBatchResult")`, problems
  `(*_AUTHENTICATED, *_IN_A_TENANT, CONFLICT, KEY_CONFLICT, REFUSED, PRECONDITION_REQUIRED, *_BODY)`
  plus `IN_USE` when the schema has a refusing class; the problem responses declare the
  `Operation-Index` header. `TOOLKIT_BODIES` gains the four batch models.
- **PD-15 Docs, stage 2** (paths under `docs/modules/ROOT/pages/`). `user-manual/serve.adoc`: a new
  `[#transactions]` `=== Write several aggregates at once` before `[#etag-proxy]`: body, checks,
  all or nothing, the header, the limits, one activity per batch, the toolkit's guards see the
  whole batch (the cycle example) but the in-use guard and a consumer rule read stored data, so
  "remove from holders and delete" is a batch of unlinks then the DELETE (DEC-12); no operation
  names another's new IRI; a retried batch of creates creates again. `reference/http-api.adoc`: a
  row in `== The routes`, an `Operation-Index` row in `== The headers`, a `WriteBatch` row in
  `== Bodies`. `user-manual/store-and-read.adoc` `== Save several aggregates at once`: an xref to
  `serve.adoc#transactions`.

## Algorithm / approach

Worked examples on the toy schema, tenant `t`, Ada may do everything, Bob is a reader as stated.

**Referrers.** Author `a1`; books `b1`, `b2`, `b3` with `written_by a1`; Bob may not read `b2`.
- `GET /libraries/t/authors/a1/referrers` as Ada → `referrers` = b1, b2, b3 (each class `Book`,
  slot `written_by`, `referrer_rp_path` `books`, `referrer_id`), `total 3`, `hidden_count 0`,
  `limit 50`, `offset 0`.
- As Bob → b1, b3; `total 2`, `hidden_count 1`. With `limit=1&offset=1` → b3; `total 2`,
  `hidden_count 1`.
- `…/authors/a1/referrers?slot=written_by` → 400; `…/authors/<id of b1>/referrers` → 404 (a book
  under `authors`); `…/authors/nope/referrers` → 404.
- A comment on `a1` is no referrer (F-4); it is neither listed nor counted.

**Cascade.** Shelf `s` naming `b1`, `b2`; `If-Match` its current version `v`.
- `DELETE /libraries/t/shelves/s?cascade=members` with `If-Match: "v"` → 204; `s`, `b1`, `b2` gone.
- Shelf `s2` naming author `a1`, and `b9` (not in `s2`) `written_by a1`: the cascade → 409 `in-use`,
  `referrers` = b9 (`written_by`); nothing deleted.
- Bob may delete `s` and `b1`, not `b2` → 403; nothing deleted.
- A shelf naming an aggregate of a service-written class → 400 `bad-query` naming the class.
- `?cascade=all` → 400; `DELETE /libraries/t/books/b1?cascade=members` → 400; no `If-Match` → 428;
  a stale one → 409 `conflict`. Without `cascade` → 204, `b1` and `b2` stay.

**Batch.** Shelves `a` (naming `b1`, version `va`) and `b` (naming none, version `vb`).
```
POST /libraries/t/rp-transactions
{"operations": [
  {"method": "PUT", "rp_path": "shelves", "id": "b", "if_match": "\"vb\"", "body": {…, "has_part": ["…/b1"]}},
  {"method": "PUT", "rp_path": "shelves", "id": "a", "if_match": "\"va\"", "body": {…, "has_part": []}}]}
→ 200 {"results": [{"status": 200, "iri": "…/b", "rp_path": "shelves", "id": "b", "version": "vb2"},
                   {"status": 200, "iri": "…/a", "rp_path": "shelves", "id": "a", "version": "va2"}]}
```
- `a` changed to `va'` before the call: step 3e answers 409 `conflict`, `Operation-Index: 1`.
- `a` changes between step 3e and the commit: the commit's guard fails, `Conflict.iris = [a]`,
  `at(1)`, 409 with `Operation-Index: 1`. Nothing written in either case.
- Bob may modify `b`, not `a`: 403 with `Operation-Index: 1`.
- Three book creates, the third without a title: 422 `invalid-body`, `Operation-Index: 2`.
- Nesting shelves `x`, `y`: `PUT x` naming `y`, `PUT y` naming `x` → the second operation's cycle
  guard sees `x` as collected (F-7): 422, `Operation-Index: 1`.
- 501 operations with `max_roots` 500 → 413, no header.
- Shelf `h` naming author `a1` (`Author` refuses deletion while referenced), nothing else holding
  `a1`: one batch `PUT h` naming none, then `DELETE a1` → 409 `in-use` naming `h`; nothing written
  (DEC-12). The client sends the `PUT`, then the `DELETE`.

**Idempotency.** The referrers route is a read. A cascade or a batch is guarded by versions: a
retry after success fails with 409 (stale) or 404, never writes twice; a retry after a refusal is
safe (nothing was written). A batch of creates is not idempotent: a retry after a lost answer
creates again (as a single `POST`); the how-to says so.

### Anti-patterns
| Don't | Do instead | Why |
|---|---|---|
| Read referrer rows or filter visibility in the router | `Collaboration.referrers` and slice its answer | one visibility rule with the 409 (DEC-5) |
| Count `hidden_count` per page | the whole answer's count | stable across pages, no leak through `limit` |
| Delete members one by one in the router | `Collaboration.delete_cascade` | its all-or-nothing transaction and per-member checks |
| Call the single routes' handlers from the batch, or open one session per operation | plan all, then one `Session.transaction` (PD-12) | one request, all or nothing |
| Copy `create`/`replace`/`remove` bodies into `write_all` | call the shared private parts | one rule per check |
| Put the operation index in the problem body | the `Operation-Index` header (PD-13) | a rule's problem is answered as built |
| Pass bare dicts between layers | `PlannedWrite`, `WriteBatch`, generated | PD-24, PD-28 |
| Edit a generated file or golden by hand | `make generate`, `make refresh-served-golden` (lead) | AGENTS.md principle 2 |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| No or bad token (any route) | `Gate.caller` | 401 `invalid-token` |
| Referrers: caller sees nothing of the aggregate / may see not read | `Gate.aggregate` | 404 / 403 |
| Referrers: `id` with no aggregate, or one of another class | `_require_stored` (PD-4) | 404 `not-found` |
| Referrers: a filter, `absent`, `sort` or an unknown parameter | `page_request` | 400 `bad-query` |
| Referrers: `limit`/`offset` out of range | `list_request` | 400 `bad-query` |
| Referrers: a referrer the caller may not read | `referrers` | not listed; in `hidden_count` |
| Referrers: a comment's link | `referrers` | neither listed nor counted |
| Referrers: a referrer of an unserved class or IRI off-template | `located` | listed without `referrer_rp_path`/`referrer_id` |
| Cascade: `cascade` other than `members`, twice, or on a non-collection class | `cascade_of` | 400 `bad-query`, nothing read |
| Cascade: no or malformed `If-Match` / stale | `matched_version` | 428 / 409 `conflict` |
| Cascade: caller may not delete the collection | `Gate.aggregate` | 403 (404 if it sees nothing) |
| Cascade: caller may not delete a member | `delete_cascade` | 403, nothing deleted, no member named |
| Cascade: a member referred to from outside by a refusing class | `delete_cascade` → `InUse` | 409 `in-use` naming readable referrers |
| Cascade: more members than `max_roots` | `delete_cascade` → `CommitTooLarge` | 413 |
| Cascade: a member changed since read | transaction guard | 409 `conflict`, nothing deleted |
| Cascade: a member of a stored-file class | `transaction.remove` | deleted; its blob left for the sweep (DEC-7, RISK-5) |
| Cascade: the collection's class is service-written | no DELETE route | 405 `method-not-allowed` (as today) |
| Batch: caller lacks `read` on the tenant | `Gate.tenant` | 404 / 403, body unread |
| Batch: body not JSON / too large / not a `WriteBatch` / empty list | `read_model` | 415 / 413 / 422, no header |
| Batch: more than `max_roots` operations | PD-11 step 2 | 413, no header |
| Batch: unknown or service-written `rp_path`; bad shape | PD-11 steps 3a, 3b | 422 with the index |
| Batch: an aggregate twice | PD-11 step 3c | 422 with the second index |
| Batch: id the policy does not mint; aggregate missing or of another class | `iri_of`; `current`/`_require_class` | 404 with the index |
| Batch: permission refused | `rules.require` | 404 or 403 with the index |
| Batch: `if_match` missing or malformed / stale at plan time | `matched_version` | 428 / 409 with the index |
| Batch: body invalid for its class (shape, SHACL, parts) | `_triples`, create's parts check | 422 with the index |
| Batch: a write guard or consumer rule refuses | transaction change (F-7) | the guard's problem (422, 409 `refused`, rule's own) with the index |
| Batch: a version changed between plan and commit | commit guard → `Conflict.iris` | 409 with the lowest matching index |
| Batch: a key clash between two operations or with a stored aggregate | commit → `KeyConflict` | 409 `key-conflict` with the index when `iris` matches |
| Batch: delete of a referenced aggregate of a refusing class | commit → `InUse` | 409 `in-use` naming readable referrers, index of the delete |
| Batch: a `PUT` drops the link to a refusing-class aggregate and a `DELETE` of it in the same batch | the in-use guard reads stored data (`referrer_guards`) | 409 `in-use` naming the holder, `Operation-Index` of the delete when `iris` names it, nothing written; the client sends the unlinks, then the DELETE (DEC-12, RISK-11) |
| Batch: a commit refusal naming no planned IRI (a relied-on graph, a key holder) | `at(None)` after the loop (PD-12) | the problem without `Operation-Index` |
| Batch: a body names the IRI another operation creates | the IRI is minted in `write_all` | checked as a reference to an aggregate not yet stored, as the single routes check it |
| Cascade: a member of a service-written class | PD-7 check before `delete_cascade` | 400 `bad-query` naming the class, nothing deleted (DEC-13) |
| Batch: the store drops the connection mid-request | store adapter | 503 `unavailable`; the update is one request, so all or nothing; the client re-reads |
| Batch: a lost answer after a commit, then a retry | versions | replaces/deletes 409 or 404; creates are made again (documented) |
| Tenant database gone (any route) | the session | `DatabaseGone` → 404, as every route |

## Risks / Trade-offs

General risk questions (R-0002, `inputs/qa.md` Q-13 to Q-15): what outside could change, who is
hurt, what we do.

- **RISK-1 A batch writes half** (likelihood low, impact high: the state #487 removes). The batch
  is one `Session.transaction`, one update request confirmed by an `ASK` (F-7). Mitigation: no
  write before the transaction (PD-11), a unit test with a fake store that refuses the commit, and
  a Fuseki test (task 2.6) where a stale second operation leaves both shelves unchanged.
- **RISK-2 A hidden referrer leaks** (low, high). Mitigation: the route calls
  `Collaboration.referrers` (one visibility rule, F-4); tests for a hidden referrer, a hidden page
  boundary and a comment's link (task 1.4); the adversarial tester attacks task 1.4 (delivery).
- **RISK-3 A cascade deletes what the caller may not delete** (low, high). `delete_cascade` checks
  each member (F-5); a route test proves 403 and nothing deleted (task 1.6).
- **RISK-4 Guards see stored state, not the batch** (low, medium). The toolkit's cycle and
  nested-collection guards read `collected` (F-7); a consumer rule that reads other aggregates
  through its own reader sees stored state for aggregates the batch changes. Mitigation: the cycle
  test (task 2.3); the how-to states it for consumer rules. Accepted for consumer rules.
- **RISK-5 Blobs of cascaded files wait for the sweep** (likely when members are files, impact low:
  storage until the sweep). Accepted (DEC-7); the how-to says so.
- **RISK-6 Callers with only aggregate-level rights cannot batch** (low, low). Accepted (DEC-8): they
  write one by one, as before.
- **RISK-7 The consumer's need changes before stage 2** (low, low). Stage 2 is its own PR; it can be
  cut at the stage boundary without touching stage 1.
- **RISK-8 Overlap with open changes** (likely, low). `listing-curie-filter` and other changes edit
  `router.py`, `openapi.py`, `listing.py`, the goldens. Mitigation: whoever merges second rebases;
  goldens and generated files are regenerated, never hand-merged.
- **RISK-9 #494 breaks a caller that passes `None`** (low, medium). `ListRequest(limit=None)` would
  now fail validation; grep finds no such caller in `rdf_persistence/` or `tests/` (F-1). A consumer
  constructing `AggregateHead` without all slots breaks: none is documented as public; the public
  surface check (task 1.1) shows whether it is exported. Mitigation: the full suite at stage 1.
- **RISK-10 Goldens and snapshots change** (certain, none if deliberate). Stage 1: the served
  OpenAPI and TypeScript goldens, `openapi-components.json`, `tests/fixtures/model-shape.yaml` and
  `public-surface.json` change by `ReferrerPage`, the two routes, the `cascade` parameter and
  #494's required slots (no consumer TypeScript uses `ListRequest` or `AggregateHead`); stage 2 by
  the batch models and route. The lead refreshes them with `make refresh-snapshot`,
  `make refresh-surface` and `make refresh-served-golden` (tasks 1.1, 1.5, 2.1, 2.4) and reads each
  diff; any other change in them is a finding.
- **RISK-11 Remove from holders and delete is not one batch** (certain when the class refuses,
  impact low: a safe intermediate state). Accepted (DEC-12): the unlinks go in one batch, then the
  DELETE; a failed DELETE leaves the item held by no one and still stored, and the client retries.

## Test design

One test per spec scenario and per error-matrix row, tier by folder; bodies built through the toy's
model builders (`tests/toy.py`), never bare dicts; RDF compared as graphs; one assert per idea; a
positive and a negative case per guard; no real sleeps.

| Scenario or row | Test | Tier |
|---|---|---|
| `page_request` table (no params, limit/offset, each refused form) | `tests/unit/persistence/test_page_request.py` | unit |
| `serves` (own, descendant, unrelated, empty) | `tests/unit/api/test_documents.py` | unit |
| Referrers: readable, hidden, pages, no aggregate, wrong class, filter, comment link, unlocated | `tests/unit/api/test_referrers_route.py` | unit |
| Cascade: goes with books, in use, forbidden member, unknown cascade, non-collection, 428, stale, plain keeps | `tests/unit/api/test_cascade_delete_route.py` | unit |
| OpenAPI: referrers on every class, `cascade` on collection deletes only, `ReferrerPage` | `tests/unit/api/test_openapi.py` | unit |
| Referrers and cascade on Fuseki (hidden referrer; in-use cascade leaves all) | `tests/integration/api/test_router.py` | integration |
| Feature files of stage 1 | `tests/feature/test_aggregate_referrers.py`, `test_collection_cascade.py` | feature |
| `write_all`: all applied; guard refusal index; commit conflict index; nothing written on refusal | `tests/unit/api/test_write_all.py` | unit |
| Batch route: every batch scenario and every batch row of the error matrix | `tests/unit/api/test_transactions_route.py` | unit |
| Header only on batch refusals; absent on a single route's refusal | `tests/unit/api/test_problems.py` | unit |
| OpenAPI: the batch route, its body and header | `tests/unit/api/test_openapi.py` | unit |
| Batch atomic on Fuseki (stale second operation) and the move | `tests/integration/api/test_router.py` | integration |
| Feature file of stage 2 | `tests/feature/test_write_transactions.py` | feature |

**Tests moved or rewritten:** none. #494 changes types, not behaviour: every existing test of
`list_request`, `Listings.plan`, `heads`, the members route and the tenants listing stays where it
is and runs in its lane (unit; `test_router.py` in integration) proving the behaviour unchanged.
The goldens are refreshed, not moved; `test_openapi_served.py` still runs them in the unit lane.

## Delivery decisions

Taken by the lead during delivery (R-0007), shown to the developer at the end; D-1 to D-17
confirmed by the developer, 2026-11-29.

- **D-1 No Serena for builders.** The session started in the main checkout and Serena's project
  switch needs a session-scoped activation; per `develop/agents.adoc#serena-worktree` builders read
  and edit with Read/Edit on absolute worktree paths, Grep and `ast-grep` through Bash.
- **D-2 Stage 1 tasks grouped per builder.** 1.1 (builder half), 1.2 and 1.3 are one brief (one
  sequence in the same files); 1.4 and 1.6 run one after the other, not in parallel, since both
  edit `DocumentApi` and `add_aggregate_routes` in `router.py`; 1.9 (docs) runs beside them; 1.7
  and 1.8 are one brief.
- **D-3 Review set per P-0005.** Each stage gets one pass of L2 and L3 together; the full review
  (L1, L2, L3 as separate passes, L4+L5 as one) runs once, on stage 2's PR, over the whole epic.
  The adversarial tester runs at stage 1's Challenge on 1.4 and 1.6 (tasks.md 1.10, RISK-2,
  RISK-3) and at stage 2's on 2.3.
- **D-4 Merge on local gates.** The developer granted merge once `make check-all` (and
  `make test-containers` when adapters changed) is green locally, without waiting for GitHub CI;
  this narrows `epic-delivery`'s "merge only on green CI" for this change only, at the
  developer's word (2026-11-29).
- **D-5 The model-shape check counts a field that refuses `None` as required.** After PD-1,
  `test_generated_classes_match_the_induced_slots` (persistence, service) reports
  `ListRequest.limit: required False in code, True in schema`: `testkit/model_shape.py` reads
  `FieldInfo.is_required()`, which is false for a required slot with `ifabsent` (generated
  `int = Field(default=50)`). No toolkit schema had such a slot in that test before (`max_roots` is
  in the settings schema, which it does not scan). Fixed in task 1.1's brief: a field whose
  annotation does not admit `None` counts as required, in `_flag_lines` and `_required_lines`, with
  a positive and a negative case.
- **D-6 One-class shelves in the cascade's tests.** A shelf's members are all of its one
  `member_class`, so no shelf names a book and an author. The in-use refusal is proven on the toy
  with a shelf of `Author`s naming `a1` (`member_class="Author"`), and, for "held only by another
  member", on a copy of the toy where `Book` refuses deletion while referenced (`b8.sequel_of =
  b7`, both on the shelf); the service-written refusal on a copy where `Author` is
  `rp_writes: service` and a shelf of authors holds one. The behaviour is PD-7's; only the fixture
  differs from the worked example.
- **D-8 Two cascade scenarios reworded (developer, 2026-11-29).** A shelf's members are all of its
  one `member_class`, so no shelf can name a book and an author. The spec scenario "a member the
  service writes" now names a shelf whose members are of a service-written class; the feature
  scenario "A member held only by another member" uses books that refuse deletion (a schema copy)
  and a shelf holding a book and its sequel; "A member only the service writes" uses shelf `s4`
  holding author `a3` with authors service-written. Intent unchanged; re-signed in
  `evidence/signoff.md`.
- **D-7 Task gates starved by the shared queue are not re-run.** Task 1.6's `make test-changed`
  was stopped at the background limit while waiting behind another worktree's run. Its narrow
  checks (33 passed), the red-first run and the lead's `make check-quality` stand; the tests run in
  the stage's `make check-all` (P-0049).

### Stage 1 challenge: accepted findings and the floor

Review set (D-3): one L2+L3 pass (`result: stage=1 role=reviewer lens=L2+L3 findings=6
accepted=3`), the adversarial tester on 1.4 and 1.6 (`result: stage=1 role=tester tests=22
failed-first=0 findings=0 accepted=0`).

- **D-9 One full-gates run for stage 1, after the fix pass.** The first `make check-all` on
  `172cdba6` passed its static half (`check-quality`, `check-spec-docs`, `check-generated`) and was
  stopped while its tests still waited in the shared queue behind another session; the review had
  already found a Critical. The fix pass goes first, then `make check-all` and
  `make test-containers` once on the PR's head (P-0049).
- **D-10 (L2-1, Critical) The cascade checks the route's class.** `_remove_with_members` never
  checked that the aggregate at the IRI is of the route's class: with a policy template that does
  not put the path in the IRI, `DELETE …/shelves/<id of another collection class>?cascade=members`
  would delete a collection of a class the route does not serve (perhaps one with no DELETE at
  all); under such a template a book's id answered 400 (`delete_cascade`'s "not a reference
  collection") instead of the plain delete's 404. Fix: `_require_stored` first; the test runs a
  cascade on an id of another class under the toy's policy and under `{tenant}/{id}` (red there
  before the fix): 404, nothing deleted.
- **D-11 (L2-2, re-labelled Critical) D-5 counts a factory default as optional.** A field the
  generator writes with a `default_factory` for a `default_instance` slot (`pydantic_split.py`)
  refuses `None` but is not required; D-5's rule reports it as required, a false failure in a public
  testkit check consumers run. Re-labelled from Warning: this stage introduced the regression in
  our library's public surface. Fix: a field with a default factory is not required; add that case.
- **Tester sort (fix pass).** No test failed first. Kept, as each alone covers an error-matrix row:
  the referrers 404 for a caller who sees nothing; the cascade's 404/403 split on the collection;
  the cascade over `max_roots` (413, nothing deleted); the cascade is not deep. The others are
  deleted: each repeats an equivalence class an existing test proves.
- Under the floor (not fixed in this stage):
  - L2-3 (Warning) the stage-1 spec scenarios are proven at the unit tier and again in the feature
    files: the PLAN's test design asked for both; left as planned.
  - L2-4 (Warning) tests repeating a lower tier (`test_page_request.py` range cases,
    `test_referrers_route.py` `absent`/`sort`/`limit=0`, `test_referrer_page.py`, the tenant-root
    construction case in `test_cascade_delete_route.py`): left; the PLAN named them.
  - L3-5 (Warning) DEC-13's service-written check sits in the router, so a Python call to
    `delete_cascade` deletes service-written members, and the router's member set is the readable
    one: a design change to PD-7, the developer's to decide; raised in the hand-over note.
- Accepted as a light chore (`lead-fixed`): L2-6 (Suggestion) D-6's wording, reworded above. The
  three accepted findings are D-10, D-11 and L2-6.
- Checker (`result: stage=1 role=checker verdict=pass findings=3 accepted=1`): the count above
  (fixed here); unit test names paraphrase their scenarios (traceability runs through the feature
  files: left); the cold reader's stumbles on the two how-to sections: `total` now says hidden
  referrers are not counted (`lead-fixed`), the rest go to the hand-over note.

### Stage 2

- **D-12 A commit Conflict maps to an index only after the commit pass.** PD-12 step 3: the lowest
  planned index whose IRI `error.iris` names is set only for a `Conflict` raised after `at(None)`
  (the commit itself); a guard `Conflict` raised while a write is collected keeps that write's
  `at(i)`. `PlannedWrite` keeps its `planned_` attribute names (only the entrypoint models carry
  aliases).
- **D-13 `WriteMethod`'s values are the HTTP methods.** `POST`, `PUT`, `DELETE` join the
  `standard_naming` exclusions in `rdf_persistence_generation/lint.yaml` (wire values, as the Zitadel
  user states are), each with a `meaning` (`rp:WriteMethodPost` …), which the hard checks require.
- **D-14 Stage 2 built beside stage 1.** It was built in its own worktree on top of stage 1 while
  stage 1's gates, review and checker ran, then rebased onto `develop` after #513 merged (clean).
  Its builders ran narrow checks and `make check-quality`, no `make test-changed` (no seed in that
  worktree, D-7); the stage's `make check-all` runs every test.
- **D-15 2.3 brought 2.4's `TOOLKIT_BODIES` forward.** Registering the route without the four batch
  models in the components left a dangling `$ref`; 2.3 added them and the `Operation-Index`
  declaration; 2.4 added the contract tests only.

### Stage 2 challenge: the full review and the floor

The epic's full review (P-0005, D-3) over `67a21508..809fe42f`, four passes:
`result: stage=2 role=reviewer lens=L1 findings=4 accepted=0`,
`result: stage=2 role=reviewer lens=L2 findings=8 accepted=0`,
`result: stage=2 role=reviewer lens=L3 findings=8 accepted=0`,
`result: stage=2 role=reviewer lens=L4+L5 findings=8 accepted=0`; the adversarial tester on 2.3:
`result: stage=2 role=tester tests=20 failed-first=0 findings=0 accepted=0`. No finding is
Critical, so the fix pass is the tester sort alone.

- **D-16 The cascade's service-written check stays where PD-7 puts it.** Raised by three lenses
  (stage 1 L3-5, L1-1, L4+L5-1): the router checks the readable members, `delete_cascade` deletes
  every named one. Not reachable with the toolkit's access rules (a Prohibition of `read` forbids
  every action, `access/services/access.py`), and a member added between the check and the cascade
  changes the collection's version, which the cascade's `If-Match` refuses. Warning, under the floor;
  moving the check into `delete_cascade` after its `max_roots` bound is in the follow-up issue.
- **Tester sort.** Kept 8, each the only test of its row: the body over the limit (413, no header),
  a consumer rule's refusal with its index, a key clash between two creates, the header absent on
  the next request, one activity per batch, the tenant root cannot be named, a body of another
  class, a create naming the IRI a later create gets. Dropped 5 that repeat an existing class.
- **D-17 Three repository rules the full gates caught.** The first stage-2 `make check-all`
  failed three unit tests the builders' narrow checks did not run (`lead-fixed`):
  `test_write_all.py` generated its own schema, which would make it a twelfth generator user
  (TC-28 caps them at eleven), so it runs on the toy library's `authors` and `magazines`; `_apply`
  builds its `PlannedWrite` instead of `model_copy(update=)` (keep.md: only the mapper); `_Planned`
  joins `HAND_WRITTEN`, as it holds a `ClassDefinition` and rdflib triples.
- Under the floor (one line each; the substantive ones go to one follow-up issue):
  - L1-2 (Warning) a commit `InUse`/`KeyConflict` listing an IRI the batch also writes can point
    `Operation-Index` at an operation that did not fail.
  - L1-4 (Suggestion) `_written_class` and the duplicate check run before the permission check
    (no leak: the facts are the caller's own).
  - L2-3, L2-4 (Warning) some "nothing written" checks read a listing or JSON, not graphs.
  - L2-5, L2-6, L2-8 (Suggestion) `write_all` and route tests share a class; Fuseki tests repeat
    two unit scenarios (planned, RISK-1); fixture field names reused.
  - L3-1, L4+L5-5 (Warning) `TenantApi._plan` reaches into `DocumentApi(kit, cls)._version_of`.
  - L3-2 (Warning) an `assert` in `TenantApi._plan`.
  - L3-3 (Warning) `request.state.operation_index` set and cleared by hand in two places.
  - L3-4 (Warning) `write_all`'s `_plan`/`_apply` repeat `create`'s minting and part-naming rule
    and `replace`'s kept-values merge.
  - L3-5..L3-8 (Suggestion) the `at` protocol, `TenantOpenApi(view=None)`, quoted annotations,
    `router.py`'s size.
  - L4+L5-1 (Warning) the cascade reads every member's head before `max_roots` refuses it.
  - L4+L5-2 (Warning) a batch reads each PUT/DELETE aggregate twice, one session each at plan time.
  - L4+L5-3 (Warning) the referrers route reads and judges every referrer on every page.
  - L4+L5-4 (Warning) `write_all` fills a missing field with `""` instead of refusing it.
  - L4+L5-6..8 (Suggestion) the status map, a set for planned IRIs, a span for the batch.

## Open Questions

None blocking. Every question was decided by the lead for the developer (owner away,
`inputs/qa.md`); the developer may revisit DEC-4 (no label), DEC-7 (blobs to the sweep) and DEC-8
(tenant `read` to call the batch) at sign-off.
