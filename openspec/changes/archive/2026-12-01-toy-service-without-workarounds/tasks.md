> Derives from: EPIC `toy-service-without-workarounds` (proposal.md), issues #552, #553. Decisions: DEC-1 to DEC-10 (proposal.md), D-1 to D-6 (design.md).

Every task: the failing test first, in the tier named; narrow checks `uv run pytest <file>` and
`make lint`; task gate `make test-changed check-quality`; commit body
`Refs: toy-service-without-workarounds <task> <D-n>`. Builders never commit, never run
`make generate`, `uv sync` or the full lanes; the lead does. One stage, one PR. DEC-1 to DEC-9 were
decided by the owner on 2026-11-30 (DEC-9 changed: the history route is in); DEC-10 (option a) and
RISK-1 to RISK-6 were accepted the same day.

**`rp-manifest.json` input.** Task 1.1 edits
`rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`, an input of
`rdf_persistence/api/entrypoints/generated/rp-manifest.json`: until `make generate` runs, every
pytest session stops. The lead does 1.1 alone, runs `make generate` and commits it before any
builder starts 1.2 in that worktree. No other task edits a manifest input (the generator package,
`schema.py` and `schema_structure.py` are untouched).

## 0. Before the stage

- [x] 0.1 (met 2026-11-30: `generic-write-contract` archived, `replace-keeps-its-class` merged in
  v0.22.0) Wait for `generic-write-contract` stage 2 to merge into `develop` (RISK-1). Then branch
  `feature/toy-service-without-workarounds` from `develop`, re-read the line anchors of
  [design.md#context](design.md#context) on it, `make reindex`, `make test-seed` in the background.
  Accept: `git log develop` holds stage 2's merge; `router.py` and `rp_api_entrypoints.yaml` are
  read as merged.

## 1. Stage 1: moves over HTTP, a key in a file

Re-scoped by the owner on 2026-11-30 (proposal.md, *Re-scope*): the tutorial's rewrite, its
replay feature test and its acceptance run (the former 1.7) moved to #597; DEC-8 is superseded.

Wave A: 1.1 (lead, alone) ∥ 1.4 (testkit, disjoint files). Wave B: 1.2 then 1.3 (same files),
after 1.1. Wave C: 1.5 after 1.3 and 1.4. Wave D: 1.6 after 1.5.

- [x] 1.1 `TransitionRequest` and `TransitionPage` (model; [D-1](design.md#d-1), DEC-1, DEC-10).
  Files: `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` (the import of
  `rp_workflow`, the two classes, the slots `target_state`, `comment`, `transitions`); then `make
  generate` (the API module, components, the toy fixture's OpenAPI and served-TypeScript goldens,
  `tests/fixtures/public-surface.json` if it lists the classes). Test first: cases in
  `tests/unit/api/test_transition_route.py` (new) that `TransitionRequest` refuses a missing
  `target_state`, an unknown key and `"Accepted!"`, and takes `{"target_state": "in_review"}` with
  and without `comment`; that `TransitionPage(transitions=[a stored Transition], total=1, limit=1,
  offset=0)` dumps the record's slots. Accept: they pass; `make check-quality` green; the
  regenerated diff adds the two classes and the `transitions` slot and nothing else, and imports
  `Transition` from `rdf_persistence.collaboration.domain.generated` (a copy of the class in the
  API package stops the lead: [D-1](design.md#d-1)).
- [x] 1.2 The move route and its OpenAPI operation (entrypoints; [D-2](design.md#d-2),
  [D-3](design.md#d-3), DEC-1 to DEC-5). Files: `rdf_persistence/api/entrypoints/router.py`
  (`DocumentApi.transition`, the registration before the service-written return),
  `rdf_persistence/api/entrypoints/openapi.py` (`AggregateOpenApi.transition`),
  `tests/unit/api/test_transition_route.py`, `tests/unit/api/test_openapi.py`. Test first: T1, T2,
  T3 (the move), T8 (a stored subclass on its parent's route, the stored class deciding the
  workflow; its `GET` case once 1.3 lands). Accept: they pass; the method calls `collaboration.transition` once and checks no
  edge, role or comment itself; `git diff` shows no change to `collaboration/`.
- [x] 1.3 The history route and its OpenAPI operation (entrypoints; [D-6](design.md#d-6),
  [D-3](design.md#d-3), DEC-9, DEC-10), after 1.2. Files: `router.py` (`DocumentApi.transitions`,
  `TRANSITIONS_REFUSAL`, the `GET` registration beside the `POST`), `openapi.py`
  (`AggregateOpenApi.transitions`), `tests/unit/api/test_transitions_route.py` (new),
  `tests/unit/api/test_openapi.py`, the T2 and T8 cases for `GET`. Test first: T7, T2, T3 and T8
  (the history). Accept: they pass; the method reads the records through `collaboration.transitions`
  only; the toy OpenAPI golden changes for `Book` only.
- [x] 1.4 `file_key` (testkit; [D-4](design.md#d-4), DEC-6, DEC-7). Files:
  `rdf_persistence/testkit/tokens.py`, `rdf_persistence/testkit/__init__.py` (`_LAZY_NAMES`,
  `__all__`, the `TYPE_CHECKING` block), `tests/unit/testkit/test_file_key.py` (new),
  `tests/unit/testkit/test_testkit_lazy_import.py`. Test first: T4, T5. Accept: they pass;
  `TokenSigner`'s constructor is unchanged; `make check-architecture` (in `check-quality`) green.
- [x] 1.5 The scenarios end to end (feature; [design.md#tests](design.md#tests), T6), after 1.3
  and 1.4. Files: `tests/toy_service.py` (the `signing_key` keyword, default `shared_key()`),
  `tests/feature/toy_service_without_workarounds.feature` (copied from
  `features/toy_service_without_workarounds.feature`),
  `tests/feature/test_toy_service_without_workarounds.py` (new; the review workflow written to
  `tmp_path` with `reader` for `reviewer`, see [design.md#context](design.md#context)). These
  scenarios run on the test toy and replay no tutorial (DEC-8 superseded); they are the
  feature-tier proof of the move, the history and the shared key. Steps go
  through HTTP and `TokenSigner(key=file_key(...))` only: no stub of the toolkit. Accept: every
  automated scenario passes; a red one with no production change to make stops the builder and
  goes to the lead.
- [x] 1.6 Docs, map, CHANGELOG (lead or docs builder; [D-5](design.md#d-5)), after 1.5. Files:
  `docs/modules/ROOT/pages/howto/workflow.adoc` (*Make a transition*, *Read the history*),
  `docs/modules/ROOT/pages/reference/http-api.adoc` (*The routes*, *Bodies*, *Listings and
  paging*), `docs/modules/ROOT/pages/user-manual/test.adoc` (*The fakes*), the public-API partial
  (regenerated by its make target), `CHANGELOG.md` (*Unreleased*), `tests/audit/scenario-map.csv`
  (one row per new spec scenario). Accept: `make check-docs` green (checker);
  `git diff --stat` shows no change to `tutorials/toy-service.adoc` (#597's); no consumer term in
  the pages.

## Roadmap

- [x] owner decides DEC-1 to DEC-9 · [x] owner confirms DEC-10 and RISK-1 to RISK-6 · [x] 0.1 ·
  [x] owner re-scopes to the routes and the key file (2026-11-30) · [x] owner decides the
  parent-without-workflow case (kept as planned, a No-go) ·
  [x] 1.1 ∥ 1.4 · [x] 1.2 · [x] 1.3 · [x] 1.5 · [x] 1.6 · [x] review (SMALL: one pass,
  no checker) · [x] fix to the floor (none above it; #607) · [x] `make check-all` · [x] PR #606 · [ ] the issue todos below

## Open issues

Each is a todo: what is to be done, and why.

- [x] **Owner decides DEC-1 to DEC-9**: decided on 2026-11-30, DEC-1 to DEC-8 as recommended,
  DEC-9 changed (the history route is added; `inputs/qa.md`, *The owner's answers*).
- [x] **Owner confirms DEC-10 and RISK-1 to RISK-6**: accepted on 2026-11-30, DEC-10 option (a),
  the risks as written. Why it was asked: DEC-10 (the
  history's response model) and RISK-6 (who moved is visible to every reader over HTTP) follow from
  DEC-9's change, which the planner could not put to the owner first.
- [x] **`generic-write-contract` stage 2 merged** (task 0.1; the change is archived, 2026-11-30). Why: it edits `router.py`,
  `rp_api_entrypoints.yaml` and the goldens; building first would regenerate them twice (RISK-1).
- [x] **#552** (closed 2026-12-01 by hand, naming PR #606): when the PR merges, comment that the move is `POST .../{id}/transitions` with
  `{"target_state", "comment"}` (DEC-1: a workflow file names no transition, so the issue's
  `{name}` became the target state in the body), that it checks `read` (DEC-2), and that `GET` on
  the same path pages the moves (DEC-9); let the PR close it. Why: the issue suggested another path
  and "the same access check".
- [x] **#553** (closed 2026-12-01 by hand, naming PR #606): when the PR merges, comment naming `rdf_persistence.testkit.file_key` used as
  `TokenSigner(key=...)` (DEC-6) and let the PR close it. Why: the issue asked for a loading
  `TokenSigner`; the answer is a function beside it.
- [x] **Owner re-scopes the change** (2026-11-30): the routes (#552) and `file_key` (#553) only;
  the tutorial's rewrite, its replay feature test and its acceptance run moved to #597; DEC-8
  superseded (proposal.md, *Re-scope*; `inputs/qa.md`, *Re-scope*).
- [ ] **The tutorial drops its workarounds in the examples/toy-library epic (#597)** (R-0012).
  Why: this change no longer rewrites `tutorials/toy-service.adoc`; #597 builds a tested
  `examples/toy-library/` the tutorial includes, using the routes and `file_key` delivered here.
- [x] **Owner decides: a served parent under no workflow whose subclass names one**: decided on
  2026-11-30, kept as planned (D-2) and recorded as a No-go of the EPIC (trigger: a consumer
  stores a subclass under a workflow behind a parent with none). Why it was asked: D-2 registers
  the routes on the route class's workflow; `replace-keeps-its-class` made the parent's route
  serve subclasses.
- [ ] **#607**: the review's eight findings under the floor (design.md, *Under the floor*): the
  "another class" and "deleted book" tests, the map rows, the unused `caller`, the refusal table
  of `howto/workflow.adoc`. Why: no Critical finding, so this PR fixes none of them.
- [x] **#344** (commented 2026-12-01): when the PR merges, comment that the toolkit now serves the move,
  the history and the key file, and that the page drops its workarounds in #597. Why: both issues
  were found while writing it.

## Verification

Builders: `make test-changed check-quality`. The lead: `make check-all` on the rebased head (no
adapter changes, so no `make test-containers`); the checker: `make check-docs`;
`openspec validate toy-service-without-workarounds --strict`. No manual acceptance run (moved to
#597 with the tutorial). The PLAN is gated (`evidence/clarity-gate.md`; the re-scope only removes
scope and is noted there, not re-gated, R-0005).
