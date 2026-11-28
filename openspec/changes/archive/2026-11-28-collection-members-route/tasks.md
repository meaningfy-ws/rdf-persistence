EPIC: collection-members-route (proposal.md), issue #419. Decisions: DEC-1 to DEC-7 (proposal.md), PD-1 to PD-8 (design.md); the developer's answers in inputs/qa.md (Q-1 to Q-5, 2026-11-28).

Every task: the failing test first, in the tier named; task gate `make test-changed check-quality`;
commit body `Refs: collection-members-route <task> <PD>`. Builders never commit, never run
`make generate`, `uv sync` or the full lanes; the lead does. One stage.

## 1. Stage 1: the members route

- [x] 1.1 Model (PD-1). Lead: `MemberPage` in `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`,
  then `make generate`. Builder, unit first, `tests/unit/api/test_member_page.py`:
  `MemberPage(items=[], total=0, limit=50, offset=0)` without `hidden_count` fails validation, and
  a `MemberPage` is a `Page`; then the export in `rdf_persistence/__init__.py` beside `MemberList`
  and the public surface fixture through its check. Accept: `make check-generated` clean (the lead runs it:
  it runs `make generate`); the two tests pass.
- [x] 1.2 Query and item class (PD-4, PD-5), after 1.1. Unit first: in
  `tests/unit/api/test_member_query.py` one parametrized table of `member_query`: absent `deep`
  → `False, 50, 0`; `deep=true`, `deep=false`; refused with `BadQuery`: `deep=yes`, `deep=TRUE`,
  `deep=1`, `deep` twice, `limit=0`, `limit=201`, `offset=-1`, `label=Dune`, `label~=d`,
  `absent=label`, `sort=label`. In `tests/unit/api/test_documents.py`: `served_class` of a
  book's types is `Book`, of a shelf's is `Shelf`, of types naming a class and its descendant is
  the descendant, of two unrelated served classes is the first by schema name, of an unserved
  type raises `StoredDataInvalid`. Then `member_query` in
  `router.py` and `Documents.served_class`. Accept: both tables pass.
- [x] 1.3 Handler (PD-3, PD-6), after 1.2. Unit first, on the toy service and the fakes,
  `tests/unit/api/test_collection_members_route.py`, with the route registered on `shelves` only
  (the worked example of design.md is the fixture: three nesting shelves, b1 to b5, a deleted b6,
  Bob without `read` on b3): one test per spec scenario of "The router serves a collection's
  members" except "no route on a class that is no collection" and "the contract shows the route";
  plus an `id` under `shelves` holding a book answers 404; a page past the end is `items: []`
  with the same `total`; a member deleted between `heads` and `get_graph` (a fake session that
  drops it) is skipped; `members()`'s existing tests pass unchanged. Then `DocumentApi.members`.
  Accept: those tests pass.
- [x] 1.4 Registration (PD-2), after 1.3. Unit first, in the same file: `book-collections` gets the
  route; `books` does not (spec scenario "no route on a class that is no collection"); a
  collection class annotated `rp_writes: service`, in a schema built by the test as
  `test_route_class.py` builds its own, gets it. Then the registration in `add_aggregate_routes`,
  before the `is_service_written` return. Accept: those tests pass.
- [x] 1.5 OpenAPI (PD-7), after 1.4. Unit first, `tests/unit/api/test_openapi.py`: the spec
  scenario "the contract shows the route for each collection class", and `MemberPage` absent from
  the components of a schema without collection classes. Then `AggregateOpenApi.members`,
  `_member_page_of` and `component_roots`. Lead: `make refresh-served-golden` and reads the golden
  diff (only the members operations and `MemberPage`). Accept: the tests pass;
  `tests/unit/api/test_contract.py` passes with the new operation; `make typecheck-openapi-ts`
  passes.
- [x] 1.6 Integration on Fuseki, `tests/integration/api/test_router.py`: the deep read of the
  three-level shelves with Bob's hidden b3 and `limit=2&offset=2`, over the real store. Accept:
  `make test-containers` passes it.
- [x] 1.7 Feature, after 1.5: copy `features/collection_members.feature` of this change verbatim to
  `tests/feature/collection_members.feature`, with its steps in
  `tests/feature/test_collection_members.py`. Accept: every scenario passes; each names its
  spec scenario.
- [x] 1.8 Docs (PD-8): `docs/modules/ROOT/pages/howto/reference-collections.adoc` gains *Read the
  members over HTTP*; *Limits* "No paging yet" is reworded; RISK-1's bound (2 + `limit` queries
  per page plus the walk) and RISK-6's dropped member are stated, and that a deleted member the
  caller may not read stays in `hidden_count`. Accept: `make check-docs` passes.
- [x] 1.9 Lead: `make check-all`, `make test-containers`, the MEDIUM review set, fixes, the PR;
  once, by hand, MWB2's `test_reading_deeply_lists_the_files_of_both` against a build of this
  branch (it must fail its strict xfail, i.e. pass); acceptance by the developer; archive. The
  MWB2 xfail is lifted in MWB2's own change after the release.

## Roadmap

1.1 → 1.2 → 1.3 → 1.4 → 1.5 → (1.6 ∥ 1.7 ∥ 1.8) → 1.9

## Verification

`make check-all` and `make test-containers` pass, every scenario of the spec delta has a passing
test, `openspec validate collection-members-route --strict` passes, and the PR's CI is green.

## Tests moved or rewritten

None. The goldens (`tests/fixtures/library/golden/` OpenAPI and served TypeScript) are refreshed,
not moved; `test_openapi_served.py` still runs them in the unit lane.
