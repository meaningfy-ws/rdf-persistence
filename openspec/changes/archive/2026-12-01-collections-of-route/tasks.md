> Derives from: EPIC `collections-of-route` (proposal.md), issue #567. Decisions: DEC-1 to DEC-7 (proposal.md), D-1 to D-6 (design.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` and `make lint`; task gate `make test-changed check-quality`;
commit body `Refs: collections-of-route <task> <D-n>`. Builders never commit, never run
`make generate`, `uv sync`, `make test`, `make test-fast`, `make check-all`, `make test-seed` or
`pytest --testmon`, and never wait with `tail --pid`, `tail -f … | grep -m1` or `timeout`; the lead
runs the full lanes. One stage, one PR. DEC-1 to DEC-7, RISK-1 to RISK-6 and the scenarios were
accepted by the owner on 2026-12-01, as recommended.

**`rp-manifest.json` inputs.** Task 1.1 edits
`rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` and
`rdf_persistence/model/technical/collaboration/rp_collaboration_services.yaml`, inputs of
`rdf_persistence/api/entrypoints/generated/rp-manifest.json` and
`rdf_persistence/collaboration/services/generated/rp-manifest.json`: until `make generate` runs,
every pytest session in that worktree stops. The lead does 1.1 alone, in the stage's own worktree,
runs `make generate` and the refresh targets there, and commits before any builder starts. No other
task edits a manifest input (the generator package, `schema.py` and `schema_structure.py` are
untouched).

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row (`test,level,capability,requirement,scenario,confidence,evidence`), and each new or
modified spec scenario is named by at least one row. A builder lists its new test ids in its
report; the lead adds the rows in 1.5.

## 0. Before the stage

- [x] 0.1 Wait for `toy-service-without-workarounds` to merge into `develop` (RISK-1,
  [D-6](design.md#d-6)). Then
  branch `feat/collections-of-route` from `develop`, re-read the anchors of
  [inputs/code-facts.md](inputs/code-facts.md) on it, `make reindex`, GitNexus impact on
  `ReferenceCollections._listed`, `collections_of`, `add_aggregate_routes` (a HIGH or CRITICAL
  result goes to the owner), `make test-seed` in the background. Accept: `git log develop` holds
  that change's merge; `router.py` has the `transitions` routes.

## 1. Stage 1: the collections of an aggregate over HTTP

Wave A: 1.1 (lead, alone). Wave B: 1.2. Wave C: 1.3 (it reads `by_rule_iris`). Wave D: 1.4.
Wave E: 1.5.

- [x] 1.1 The models (model; [D-1](design.md#d-1), DEC-2, DEC-5). Files: the two schemas above;
  then `make generate`, `make refresh-snapshot`, `make refresh-surface`, `make refresh-served-golden`.
  Test first: in `tests/unit/api/test_collections_route.py` (new), that `CollectionPage` refuses a
  missing `hidden_count` and an item without `by_rule`, and dumps a `CollectionRef` without
  `collection_rp_path`/`collection_id`; in `tests/unit/collaboration/test_collaboration_collections.py`,
  that `MemberList(member_iris=[…], hidden_count=0)` has `by_rule_iris` `None`. Accept: they pass;
  `make check-quality` green; each regenerated diff (modules, components, served TypeScript,
  goldens, `public-surface.json`, `model-shape.yaml`) adds exactly the two classes and seven slots
  [D-1](design.md#d-1) lists, and nothing else.
- [x] 1.2 `by_rule_iris` in the service (services; [D-2](design.md#d-2), DEC-4, DEC-5). Files:
  `rdf_persistence/collaboration/services/reference_collections.py`,
  `rdf_persistence/collaboration/services/collaboration.py` (docstrings only),
  `tests/unit/collaboration/test_collaboration_collections.py`. Test first: T1. Accept: T1 passes;
  every existing test of the file passes unchanged (`member_iris` and `hidden_count` as before).
- [x] 1.3 The route and its OpenAPI operation (entrypoints; [D-3](design.md#d-3),
  [D-4](design.md#d-4), DEC-1 to DEC-4, DEC-6, DEC-7). Files: `rdf_persistence/api/entrypoints/router.py`
  (`COLLECTIONS_REFUSAL`, `collection_items`, `DocumentApi.collections`, the registration and the
  `has_collections` flag in `build_router`), `rdf_persistence/api/entrypoints/openapi.py` (`AggregateOpenApi.collections`),
  `tests/unit/api/test_collections_route.py`, `tests/unit/api/test_openapi.py`, the toy OpenAPI
  golden (`make refresh-served-golden`, by the lead at the wave's end), after 1.2. Test first: T2,
  T3, T4, T6. Accept: they pass; the method calls
  `collaboration.collections_of` once and reads no `has_part` or rule; `git diff` shows no change
  under `collaboration/` from this task; the golden changes by one operation per served path.
- [x] 1.4 The scenarios end to end (feature; [D-3](design.md#d-3), [design.md#tests](design.md#tests),
  T5), after 1.2 and 1.3. Files: `tests/feature/collections_of_route.feature` (copied from
  `features/collections_of_route.feature`), `tests/feature/test_collections_of_route.py` (new; the
  toy service, ids chosen so IRI order is name order, as "A test can choose the ids the service
  draws"). Steps go through HTTP only: no stub of the toolkit. Accept: every scenario passes; a red
  one with no production change to make stops the builder and goes to the lead.
- [x] 1.5 Docs, map, CHANGELOG (lead or docs builder; [D-5](design.md#d-5)), after 1.4. Files:
  `docs/modules/ROOT/pages/reference/http-api.adoc`, `docs/modules/ROOT/pages/howto/reference-collections.adoc`,
  `CHANGELOG.md` (*Unreleased*), `tests/audit/scenario-map.csv` (a row per new test; each spec
  scenario of the three requirements named). Accept: `make check-docs` and `make check-map` green;
  no consumer term in the pages.

## Roadmap

- [x] owner confirms DEC-1 to DEC-7, RISK-1 to RISK-6 and the scenarios · [x] 0.1 · [x] 1.1 ·
  [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] review (SMALL: one pass) ∥ checker · [x] fix to the
  floor · [x] `make check-all` · [x] PR #642 · [ ] the issue todos below

## Open issues

Each is a todo: what is to be done, and why.

- [x] **Owner confirms DEC-1 to DEC-7 and RISK-1 to RISK-6**, before the first brief: accepted by
  the owner on 2026-12-01, as recommended, with the byte overrun of `design.md`. Why: the
  planner chose them without the owner; DEC-4 (a hidden ruled holder is counted, RISK-2) and DEC-5
  (the members route has no mark yet) are the owner's to take.
- [x] **Owner signs off the scenarios** of `features/collections_of_route.feature` and the spec
  deltas: signed off on 2026-12-01. Why: they are what the stage must prove.
- [x] **`toy-service-without-workarounds` merged** (task 0.1). Why: shared files and goldens
  (RISK-1, D-6).
- [x] **#567** (commented and closed by hand on 2026-12-01, #642 merged into `develop`): when the PR merges, comment that the route is `GET …/{id}/collections` answering a
  `CollectionPage` with `by_rule` per item (DEC-1, DEC-2, DEC-5), that a hidden ruled holder is
  counted (DEC-4), that the members route keeps no mark for now (its No-go and trigger), and that
  a consumer route at that path is now shadowed (RISK-4); let the PR close it. Why: the issue
  offered the members mark as part of the ask.
- [ ] **Consumer trace (D-12)**, open until the release that carries #642 (named to the owner at
  archive, 2026-12-01): tell the first consumer's change the toolkit change id
  `collections-of-route` and the release that carries it. Why: its resources page can then show
  ruled holders, and its workspace can drop the `has_part` subtraction.

- [x] **Trim the unit route tests the feature file repeats** (filed as #643) (review W3, `design.md` *Review
  findings*): keep in `test_collections_route.py` only 403, the caller who sees nothing, 500, T3, T4
  and T6. Why: P-0048; T2 is in the gated PLAN, so the owner decides.
- [x] **Name a holder's class by the most specific rule** (filed as #644) (review S7): move the naming of
  `collection_items` to the service layer and reuse `_most_specific`. Why: name order can give a
  parent class's name to a subclass collection.
- [x] **`fake_session` takes a `database`** (filed as #645) (testkit, ours; found by the F-2 fixer): it always writes
  to `"fake"`, so a test cannot write past the guards into a served tenant's database with it and
  must use `open_session`. Why: the testkit should offer the seam its own tests need.
- [x] **GitNexus `detect_changes` rated the stage critical** (the owner had the PR merged on the
  lead's recommendation, 2026-12-01) (107 symbols, 471 flows), driven by the
  14 regenerated symbols of the generated modules; the hand-written symbols are LOW by `impact`.
  Why: AGENTS.md sends HIGH or CRITICAL to the owner; raised at hand-over.

## Verification

Builders: `make test-changed check-quality`. The lead: `make check-all` on the rebased head (no
adapter change, so no `make test-containers`); the checker: `make check-docs`, `make check-map`;
`openspec validate collections-of-route --strict`. Success: T1 to T5 green, every spec scenario
mapped, the OpenAPI golden changed by one operation per served path. Failure shows as a red T4
(the cost grew), a golden diff with more than the planned classes, or an unmapped test. The PLAN is
gated (`evidence/clarity-gate.md`).
