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

- [ ] 0.1 Wait for `generic-write-contract` stage 2 to merge into `develop` (RISK-1). Then branch
  `feature/toy-service-without-workarounds` from `develop`, re-read the line anchors of
  [design.md#context](design.md#context) on it, `make reindex`, `make test-seed` in the background.
  Accept: `git log develop` holds stage 2's merge; `router.py` and `rp_api_entrypoints.yaml` are
  read as merged.

## 1. Stage 1: moves over HTTP, a key in a file, the tutorial without workarounds

Wave A: 1.1 (lead, alone) ∥ 1.4 (testkit, disjoint files). Wave B: 1.2 then 1.3 (same files),
after 1.1. Wave C: 1.5 after 1.3 and 1.4. Wave D: 1.6 after 1.5; 1.7 after 1.6.

- [ ] 1.1 `TransitionRequest` and `TransitionPage` (model; [D-1](design.md#d-1), DEC-1, DEC-10).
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
- [ ] 1.2 The move route and its OpenAPI operation (entrypoints; [D-2](design.md#d-2),
  [D-3](design.md#d-3), DEC-1 to DEC-5). Files: `rdf_persistence/api/entrypoints/router.py`
  (`DocumentApi.transition`, the registration before the service-written return),
  `rdf_persistence/api/entrypoints/openapi.py` (`AggregateOpenApi.transition`),
  `tests/unit/api/test_transition_route.py`, `tests/unit/api/test_openapi.py`. Test first: T1, T2,
  T3 (the move). Accept: they pass; the method calls `collaboration.transition` once and checks no
  edge, role or comment itself; `git diff` shows no change to `collaboration/`.
- [ ] 1.3 The history route and its OpenAPI operation (entrypoints; [D-6](design.md#d-6),
  [D-3](design.md#d-3), DEC-9, DEC-10), after 1.2. Files: `router.py` (`DocumentApi.transitions`,
  `TRANSITIONS_REFUSAL`, the `GET` registration beside the `POST`), `openapi.py`
  (`AggregateOpenApi.transitions`), `tests/unit/api/test_transitions_route.py` (new),
  `tests/unit/api/test_openapi.py`, the T2 cases for `GET`. Test first: T7, T2 and T3 (the
  history). Accept: they pass; the method reads the records through `collaboration.transitions`
  only; the toy OpenAPI golden changes for `Book` only.
- [ ] 1.4 `file_key` (testkit; [D-4](design.md#d-4), DEC-6, DEC-7). Files:
  `rdf_persistence/testkit/tokens.py`, `rdf_persistence/testkit/__init__.py` (`_LAZY_NAMES`,
  `__all__`, the `TYPE_CHECKING` block), `tests/unit/testkit/test_file_key.py` (new),
  `tests/unit/testkit/test_testkit_lazy_import.py`. Test first: T4, T5. Accept: they pass;
  `TokenSigner`'s constructor is unchanged; `make check-architecture` (in `check-quality`) green.
- [ ] 1.5 The scenarios end to end (feature; [design.md#tests](design.md#tests), T6), after 1.3
  and 1.4. Files: `tests/toy_service.py` (the `signing_key` keyword, default `shared_key()`),
  `tests/feature/toy_service_without_workarounds.feature` (copied from
  `features/toy_service_without_workarounds.feature` without its `@manual` scenario: no feature
  under `tests/feature` carries one, and task 1.7 proves it),
  `tests/feature/test_toy_service_without_workarounds.py` (new; the tutorial's workflow written to
  `tmp_path` with `reader` for `reviewer`, see [design.md#context](design.md#context)). Steps go
  through HTTP and `TokenSigner(key=file_key(...))` only: no stub of the toolkit. Accept: every
  automated scenario passes; a red one with no production change to make stops the builder and
  goes to the lead.
- [ ] 1.6 Docs, map, CHANGELOG (lead or docs builder; [D-5](design.md#d-5)), after 1.5. Files:
  `docs/modules/ROOT/pages/tutorials/toy-service.adoc` (steps 5 to 7),
  `docs/modules/ROOT/pages/howto/workflow.adoc` (*Make a transition*, *Read the history*),
  `docs/modules/ROOT/pages/reference/http-api.adoc` (*The routes*, *Bodies*, *Listings and
  paging*), `docs/modules/ROOT/pages/user-manual/test.adoc` (*The fakes*), the public-API partial
  (regenerated by its make target), `CHANGELOG.md` (*Unreleased*), `tests/audit/scenario-map.csv`
  (one row per new spec scenario). Accept: `make check-docs` green (checker); the tutorial has no
  `@app.post`, no `/moves`, no `signer.issue` under `__main__`; no consumer term in the pages.
- [ ] 1.7 Acceptance run (lead; [D-5](design.md#d-5), [design.md#tests](design.md#tests), DEC-8,
  the `@manual` scenario). Generate the toy model from `tests/fixtures/library` into
  `temp/toy-library/`, follow steps 5 to 7 of the tutorial as written (`app.py`, `try_it.py`, the
  live server, `token.py`, `curl`, a restart). Accept: `evidence/acceptance.md` records the
  commands and outputs; `try_it.py` prints the tutorial's output, its history line included; the
  token from `token.py` creates a library before and after the restart.

## Roadmap

- [x] owner decides DEC-1 to DEC-9 · [x] owner confirms DEC-10 and RISK-1 to RISK-6 · [ ] 0.1 ·
  [ ] 1.1 ∥ 1.4 · [ ] 1.2 · [ ] 1.3 · [ ] 1.5 · [ ] 1.6 · [ ] 1.7 · [ ] review (SMALL: one pass)
  ∥ checker · [ ] fix to the floor · [ ] `make check-all` · [ ] PR · [ ] the issue todos below

## Open issues

Each is a todo: what is to be done, and why.

- [x] **Owner decides DEC-1 to DEC-9**: decided on 2026-11-30, DEC-1 to DEC-8 as recommended,
  DEC-9 changed (the history route is added; `inputs/qa.md`, *The owner's answers*).
- [x] **Owner confirms DEC-10 and RISK-1 to RISK-6**: accepted on 2026-11-30, DEC-10 option (a),
  the risks as written. Why it was asked: DEC-10 (the
  history's response model) and RISK-6 (who moved is visible to every reader over HTTP) follow from
  DEC-9's change, which the planner could not put to the owner first.
- [ ] **`generic-write-contract` stage 2 merged** (task 0.1). Why: it edits `router.py`,
  `rp_api_entrypoints.yaml` and the goldens; building first would regenerate them twice (RISK-1).
- [ ] **#552**: when the PR merges, comment that the move is `POST .../{id}/transitions` with
  `{"target_state", "comment"}` (DEC-1: a workflow file names no transition, so the issue's
  `{name}` became the target state in the body), that it checks `read` (DEC-2), and that `GET` on
  the same path pages the moves (DEC-9); let the PR close it. Why: the issue suggested another path
  and "the same access check".
- [ ] **#553**: when the PR merges, comment naming `rdf_persistence.testkit.file_key` used as
  `TokenSigner(key=...)` (DEC-6) and let the PR close it. Why: the issue asked for a loading
  `TokenSigner`; the answer is a function beside it.
- [ ] **#344** (the tutorial): when the PR merges, comment that its two workarounds are gone. Why:
  both issues were found while writing it.

## Verification

Builders: `make test-changed check-quality`. The lead: `make check-all` on the rebased head (no
adapter changes, so no `make test-containers`); the checker: `make check-docs`;
`openspec validate toy-service-without-workarounds --strict`; the acceptance run (1.7). The PLAN
is gated (`evidence/clarity-gate.md`).
