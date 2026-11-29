EPIC: generic-api-collection-routes (proposal.md), issues #494, #486, #488, #487. Decisions: DEC-1 to DEC-13 (proposal.md), PD-1 to PD-15 (design.md); answers in inputs/qa.md (Q-1 to Q-16, decided by the lead for the developer on 2026-11-28, owner away).

Every task: the failing test first, in the tier named; narrow checks `uv run pytest <file>` and
`make lint`; task gate `make test-changed check-quality`; commit body `Refs:
generic-api-collection-routes <task> <PD>`. Builders never commit, never run `make generate`,
`uv sync` or the full lanes; the lead does. Two stages, one PR each (DEC-1).

## 1. Stage 1: typed paging and heads, referrers, cascade delete (PR 1: #494, #486, #488)

- [x] 1.1 Models (PD-1). Lead: the `ListRequest`, `AggregateHead` and `ReferrerPage` edits, then
  `make generate`. Builder, unit first, `tests/unit/api/test_referrer_page.py`: a `ReferrerPage`
  without `hidden_count` fails validation; `AggregateHead(head_iri=…, head_types=[…])` without
  `head_version` fails; `ListRequest()` has `limit == 50`, `offset == 0` typed `int`. Then the
  export of `ReferrerPage` in `rdf_persistence/__init__.py` and the public-surface fixture through
  its check. Lead: `make refresh-snapshot`, `make refresh-surface` and `make refresh-served-golden`
  for #494's required slots and `ReferrerPage`, reading each diff (RISK-10). Accept: the tests
  pass; `make check-generated` clean (lead).
- [x] 1.2 Clean-up (PD-2, PD-3, PD-5), after 1.1. Layer: services and entrypoints. Unit first:
  `tests/unit/persistence/test_page_request.py` — one parametrized table: no params → 50, 0;
  `limit=2&offset=4` → 2, 4; refused with `BadQuery` carrying the given text: `label=x`, `label~=x`,
  `absent=label`, `sort=label`; out of range `limit=0`, `limit=201`, `offset=-1` → the listings'
  text. `tests/unit/api/test_documents.py`: `serves(Shelf, [shelf IRI])` true, a descendant's IRI
  true, a book's IRI false, `[]` false. Then `page_request`, `Documents.serves`, and the PD-5
  removals (`member_query` and `TenantApi.listing` call `page_request`; `Aggregates._require_class`
  uses `serves`). Accept: the tables pass; the existing tests of `test_member_query.py`,
  `test_listing.py`, `test_collection_members_route.py`, the tenants listing and
  `test_session_heads.py` pass unchanged; `grep -rnE "cast\(int, request|cast\(str, member|head_types or \[\]|h\.head_iri and|assert
  (paging|request)\.(limit|offset)" rdf_persistence/` finds nothing.
- [x] 1.3 Head check (PD-4), after 1.2. Entrypoints. Unit first, in
  `tests/unit/api/test_collection_members_route.py`: the existing "an `id` under `shelves` holding a
  book answers 404" passes through `_require_stored`. Then `DocumentApi._require_stored`, used by
  `members`. Accept: the members tests pass unchanged.
- [x] 1.4 Referrers handler and registration (PD-6), after 1.3. Entrypoints. Unit first, on the toy
  service and the fakes, `tests/unit/api/test_referrers_route.py`, fixture = design.md's referrers
  example (author `a1`, books b1–b3, Bob without `read` on b2): one test per spec scenario of "The
  router serves an aggregate's referrers" except the contract one; plus a book under `authors` →
  404; a comment on `a1` neither listed nor counted; a referrer of an unserved class carries no
  address; Bob's `limit=1&offset=1` keeps `total 2`, `hidden_count 1`; the route exists on
  `books` and on a service-written class (a schema built by the test, as `test_route_class.py`
  does). Then `DocumentApi.referrers`, `REFERRERS_REFUSAL`, `AggregateOpenApi.referrers` (a route is registered only
  through its `RouteDocs.add_to`; its contract test is 1.5's) and the registration. Accept: the
  tests pass.
- [x] 1.5 OpenAPI, stage 1 (PD-8), after 1.4 and 1.6 (the `cascade` parameter). Unit first,
  `tests/unit/api/test_openapi.py`: every aggregate class has `…/{aggregate_id}/referrers` with
  `limit`, `offset` and a `ReferrerPage` answer (spec: the contract shows the route); the delete of
  `shelves` and `book-collections` has `cascade` with enum `[members]` and 400, 413 and 409
  `in-use`; the delete of `books` has no `cascade`. Then `remove`'s additions and `component_roots`
  (`AggregateOpenApi.referrers` exists from 1.4; fix it here if its test fails). Lead: `make refresh-served-golden`, reads the diff (only the new
  operations, the parameter and `ReferrerPage`). Accept: the tests pass; `test_contract.py` passes;
  `make typecheck-openapi-ts` passes.
- [x] 1.6 Cascade (PD-7), after 1.3, in parallel with 1.4. Entrypoints. Unit first,
  `tests/unit/api/test_cascade_delete_route.py`, fixture = design.md's cascade example: one test per
  spec scenario of "A collection is deleted with its members on request"; plus `cascade` on
  `books` → 400; `cascade` twice → 400; `cascade=members` without `If-Match` → 428 and nothing
  deleted; a stale `If-Match` → 409 `conflict`; a positive and a negative case for the in-use
  refusal (the author referred to only by another member of the same shelf → 204); spec scenario
  "a member the service writes" (a shelf naming an aggregate of a class annotated `rp_writes:
  service`, in a schema built by the test as `test_route_class.py` does → 400 naming the class,
  nothing deleted) and its negative (only client-written members → 204); the tenant root's
  `DocumentApi` built without `cascades` still serves its routes. Then `cascade_of`,
  `DocumentApi(…, cascades=False)`, the service-written check and the branch in `remove`. Accept: the tests pass, and
  `test_delete_in_use.py` and `test_dependent_delete_route.py` pass unchanged.
- [x] 1.7 Integration on Fuseki, after 1.6, `tests/integration/api/test_router.py`: Bob reads
  `a1`'s referrers (b2 hidden, `hidden_count 1`); a cascade refused `in-use` leaves the shelf, the
  author and the book as they were (graphs compared). Accept: `make test-containers` passes them.
- [x] 1.8 Features, after 1.5: copy `features/aggregate_referrers.feature` and
  `features/collection_cascade.feature` of this change verbatim to `tests/feature/`, steps in
  `tests/feature/test_aggregate_referrers.py` and `tests/feature/test_collection_cascade.py`.
  Accept: every scenario passes; each names its spec scenario.
- [x] 1.9 Docs (PD-9: `howto/reverse-references.adoc`, `howto/reference-collections.adoc`,
  `reference/http-api.adoc`, `user-manual/serve.adoc`), in parallel with 1.4–1.8. Accept: `make check-docs` passes.
- [x] 1.10 Lead: `make check-all`, `make test-containers`, the MEDIUM review set (the adversarial
  tester on 1.4 and 1.6), the fix pass, the PR into `develop`.

## 2. Stage 2: batch writes (PR 2: #487)

- [x] 2.1 Models (PD-10). Lead: `WriteMethod`, `PlannedWrite`, `WriteOperation`, `WriteBatch`,
  `WriteResult`, `WriteBatchResult`, then `make generate`. Builder, unit first,
  `tests/unit/api/test_write_batch.py`: a `WriteBatch` with no operations fails; an operation with
  method `PATCH` fails; the JSON names are `method`, `rp_path`, `id`, `if_match`, `body`, read as the attributes `op.method` … `op.body`. Then the exports. Lead:
  `make refresh-snapshot`, `make refresh-surface` and `make refresh-served-golden`, reading each
  diff (RISK-10). Accept: the tests pass; `make check-generated` clean.
- [x] 2.2 `Aggregates.write_all` (PD-12), after 2.1. Services. Unit first,
  `tests/unit/api/test_write_all.py`, on the fakes: a create, a replace and a delete in one call
  are all stored, one commit, one activity; a replace of a book that is not of `shelves`' class →
  `NotFound` and `at` called with its index, nothing stored; a body invalid in the second write →
  `InvalidBody`, `at(1)`; a commit `Conflict` naming the second IRI → `at(1)` and nothing stored; a
  `Conflict` naming no planned IRI → the last call of `at` is `at(None)`; in
  `test_transactions_route.py` (2.3) the same refusal through the route has no `Operation-Index`
  header. Then `write_all` (`at: Callable[[int | None], None]`) and
  the private foreign-parts method `replace` shares. Accept: the tests pass; the tests of
  `Aggregates.create`/`replace`/`remove` pass unchanged.
- [x] 2.3 Handler and header (PD-11, PD-13), after 2.2. Entrypoints. Unit first,
  `tests/unit/api/test_transactions_route.py`, on the toy service: one test per spec scenario of
  "Several aggregates are written in one transaction" except the contract, the cycle one with
  nesting shelves, "unlink and delete in one batch" and "unlink, then delete" with a shelf naming
  an author; plus each batch row of the error matrix not covered by a scenario (415, empty
  list, unknown `rp_path`, a service-written class, `POST` with an `id`, `DELETE` with a body, an id
  the policy does not mint, a missing `if_match` → 428 with its index, a caller without tenant
  `read` → 404 with no header); and `tests/unit/api/test_problems.py`: the header is absent on a
  single route's refusal. Then `TenantApi.transactions`, the registration in `add_tenant_routes`,
  `OPERATION_INDEX`, the handlers' header and `TenantOpenApi.transactions` (needed to register the
  route; its contract test is 2.4's). Accept: the tests pass.
- [x] 2.4 OpenAPI, stage 2 (PD-14), after 2.3. Unit first, `tests/unit/api/test_openapi.py`: the
  route, its `WriteBatch` body, `WriteBatchResult` answer and the `Operation-Index` header on its
  problems. Then `TOOLKIT_BODIES` and the header on the problems. Lead: `make
  refresh-served-golden`, reads the diff. Accept: the tests pass; `test_contract.py` passes;
  `make typecheck-openapi-ts` passes.
- [x] 2.5 Features, after 2.4: copy `features/write_transactions.feature` verbatim to
  `tests/feature/`, steps in `tests/feature/test_write_transactions.py`. Accept: every scenario passes.
- [x] 2.6 Integration on Fuseki, after 2.3, `tests/integration/api/test_router.py`: the move
  succeeds; a stale second operation leaves both shelves' graphs as they were. Accept:
  `make test-containers` passes them.
- [x] 2.7 Docs (PD-15: `user-manual/serve.adoc`, `reference/http-api.adoc`,
  `user-manual/store-and-read.adoc`), in parallel with 2.3–2.6. Accept: `make check-docs` passes.
- [x] 2.8 Lead: `make check-all`, `make test-containers`, the MEDIUM review set (the adversarial
  tester on 2.3), the fix pass, the PR; acceptance by the developer; archive after the last PR.
  (Accepted by the developer without the demo, 2026-11-29: `evidence/acceptance.md`.)

## Roadmap

1.1 → 1.2 → 1.3 → (1.4 ∥ 1.6) → 1.5 → (1.7 ∥ 1.8 ∥ 1.9) → 1.10 → 2.1 → 2.2 → 2.3 → 2.4 → (2.5 ∥ 2.6 ∥ 2.7) → 2.8

## Verification

Per stage: `make check-all` and `make test-containers` pass; every scenario of the spec delta of
that stage has a passing test; `openspec validate generic-api-collection-routes --strict` passes;
the PR's CI is green.

## Tests moved or rewritten

None (design.md, *Test design*). The goldens are refreshed in 1.5 and 2.4, not moved;
`test_openapi_served.py` still runs them in the unit lane.
