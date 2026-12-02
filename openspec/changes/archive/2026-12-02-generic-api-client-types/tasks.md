> Derives from: EPIC `generic-api-client-types` (proposal.md), issues #613 and #633. Decisions: DEC-1 to DEC-14 (proposal.md), D-1 to D-9 (design.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (red first, then green) and `make lint`; task gate
`make lint check-quality`, in the background, after its edited test files are green; commit body
`Refs: generic-api-client-types <task> <D-n>`. Two stages, one PR each. DEC-1 to DEC-14, RISK-1 to
RISK-7 and the scenarios were accepted by the owner on 2026-12-01, as recommended
(`evidence/signoff.md`).

**Guards for builders** (pasted from `AGENTS.md`, word for word in every brief): never run by hand
`make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or
`uv sync` in a shared worktree. Builders never commit. Models, not dicts; tests in their tier
folder; no real sleeps; RDF compared as graphs; a positive and a negative case per guard; one
assert per idea.

**`rp-manifest.json` inputs.** Task 1.1 edits
`rdf_persistence/model/technical/collaboration/rp_collaboration_services.yaml`; task 2.1 edits
`rdf_persistence/model/rp_core.yaml` and `rdf_persistence/schema/services/schema_structure.py`;
tasks 2.2 to 2.4 edit the generator package `rdf_persistence_generation/`. Each is an input of an
`rp-manifest.json`: until `make generate` runs, every pytest session in that worktree stops. The
lead does 1.1 and 2.1 alone in the stage's worktree, runs `make generate` and the refresh targets,
and commits before any builder starts there. Tasks 2.2 to 2.4 go to one builder in its own
worktree, one after another, who runs `make generate` there after each edit; the lead merges that
branch, then regenerates and refreshes in the stage's worktree.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
a row, every new or modified spec scenario is named by one. Builders list their new test ids; the
lead adds the rows (1.5, 2.7).

## 0. Before stage 1

- [x] 0.1 Wait for `collections-of-route` to merge into `develop` (DEC-11, RISK-3,
  [D-9](design.md#d-9)). Then branch `feat/referrer-labels` from `develop`, re-read the anchors of
  [inputs/code-facts.md](inputs/code-facts.md), `make reindex`, GitNexus impact on
  `DocumentApi.referrers`, `AggregateOpenApi.referrers` and `Session` (a HIGH or CRITICAL result
  goes to the owner). Accept: `git log develop` holds that change's merge; `router.py` has its
  `…/collections` route.

## 1. Stage 1: referrers named by their labels (#633)

Wave A: 1.1 (lead, alone). Wave B: 1.2. Wave C: 1.3. Wave D: 1.4. Wave E: 1.5.

- [x] 1.1 The label slot (model; [D-1](design.md#d-1), DEC-6). Files:
  `rp_collaboration_services.yaml`; then `make generate`, `make refresh-snapshot`,
  `make refresh-surface`, `make refresh-served-golden`. Test first: T1 in
  `tests/unit/api/test_referrers_route.py`. Accept: T1 passes; each regenerated diff adds
  `referrer_label` and nothing else.
- [x] 1.2 `Session.root_texts` (services; [D-2](design.md#d-2), DEC-7). Files:
  `rdf_persistence/persistence/services/session.py`,
  `tests/unit/persistence/test_session_root_texts.py` (new), `tests/integration/store/test_collaboration.py`
  (T12, run by the lead with `make test-containers`). Test first: T2, T12. Accept: T2 passes; no
  other `Session` method changes; T12 green on Fuseki at the stage's full gates.
- [x] 1.3 The route and its parameter (entrypoints; [D-3](design.md#d-3), [D-4](design.md#d-4),
  DEC-5, DEC-7, DEC-8), after 1.2. Files: `rdf_persistence/api/entrypoints/router.py`
  (`referrer_query`, `DocumentApi.referrers`), `rdf_persistence/api/entrypoints/openapi.py`
  (`AggregateOpenApi.referrers`), `tests/unit/api/test_referrers_route.py`,
  `tests/unit/api/test_openapi.py`; the OpenAPI golden by the lead at the wave's end
  (`make refresh-served-golden`). Test first: T3, T4. Accept: they pass; `git diff` shows no change
  under `collaboration/`; the golden gains the `with` parameter on each referrers operation only.
- [x] 1.4 The scenarios end to end (feature; [design.md#tests](design.md#tests) T11), after 1.3.
  Files: `tests/feature/referrer_labels.feature` (copied from `features/referrer_labels.feature`),
  `tests/feature/test_referrer_labels.py` (new; the toy service over HTTP, the comment posted as
  TC-58 does). Accept: every scenario passes; a red one with no production change to make stops the
  builder and goes to the lead.
- [x] 1.5 Docs, map, CHANGELOG ([D-3](design.md#d-3)), after 1.4. Files:
  `docs/modules/ROOT/pages/reference/http-api.adoc` (the referrers row names `with=label`),
  `docs/modules/ROOT/pages/howto/reverse-references.adoc` (`#over-http`: `with=label`, one query per
  page, a comment has no label, a hidden referrer is never labelled), `CHANGELOG.md`
  (*Unreleased*: `with=label`, `referrer_label`, RISK-5), `tests/audit/scenario-map.csv`. Accept:
  `make check-docs` and `make check-map` green.

## 2. Stage 2: write forms of the create and replace bodies (#613)

Starts from `develop` after stage 1 merges (branch `feat/write-forms`, `make reindex`, GitNexus
impact on `AggregateOpenApi.create`, `component_roots`, `ServiceKit._write_transformers`,
`components.render`, `ToolkitTypescriptGenerator._interface`). Wave A: 2.1 (lead, alone).
Wave B: 2.2 → 2.3 → 2.4 (one builder, own worktree). Wave C: 2.5. Wave D: 2.6. Wave E: 2.7.

- [x] 2.1 The annotation and its readers (model, services; [D-5](design.md#d-5), DEC-2). Files:
  `rdf_persistence/model/rp_core.yaml` (`rp_derived`), `rdf_persistence/schema/services/schema_structure.py`
  (`derived_slots`, `write_form`, `write_set`), `tests/unit/schema/test_derived_slots.py` (new), `pyproject.toml` (`jsonschema` in the dev
  group: T7 and 2.6 import it, today only a transitive dependency of LinkML); then `uv sync` and
  `make generate` (the lead). Test first: T5. Accept: T5 passes; the generated `RpAnnotation` gains one value.
- [x] 2.2 The hard check ([D-5](design.md#d-5), DEC-2, DEC-3). Files:
  `rdf_persistence_generation/checks/hard.py`, `tests/generator/unit/test_hard_check.py`,
  `tests/generator/unit/test_uml_rules.py` (a tagged value `rp_derived`, as the `rp_writes` cases).
  Test first: T6. Accept: T6 passes; `tags.py` unchanged.
- [x] 2.3 The write components ([D-6](design.md#d-6), DEC-3), after 2.2. Files:
  `rdf_persistence_generation/components.py`, `tests/generator/unit/test_openapi_components.py`
  (the toy, and a copy in `tmp_path` whose `Book` carries `rp_derived: label`, run with a `Run` on
  the copy as `run_toy` does). Test first: T7. Accept: T7 passes; every class component of the toy
  is byte-identical to before.
- [x] 2.4 The write interfaces ([D-7](design.md#d-7), DEC-3, DEC-12), after 2.3. Files:
  `rdf_persistence_generation/extensions/typescript.py` (and its module template only if a write
  union needs it), `tests/generator/unit/test_ext_typescript.py`. Test first: T8. Accept: T8
  passes; then the lead, in the stage worktree: `make generate`, `make refresh-golden`,
  `make refresh-served-golden`, `make refresh-snapshot`, `make refresh-surface`, `make typecheck-ts`,
  `make typecheck-openapi-ts`; each diff adds write forms (and `MagazineWriteFamily`) only.
- [x] 2.5 The served bodies and the start (entrypoints; [D-8](design.md#d-8), DEC-3, DEC-4),
  after 2.4. Files: `rdf_persistence/api/entrypoints/openapi.py`, `rdf_persistence/api/entrypoints/kit.py`
  (`schema_folder`, `write_set`, the refusal), `tests/unit/api/test_openapi.py` (T10, and the three
  rewritten tests of [design.md#tests](design.md#tests), l.522, l.537, l.564), `tests/unit/api/test_write_forms.py`
  (new, T9; a schema copy as `plain_schema` in `test_openapi.py`). Test first: T9, T10. Accept: they
  pass; the OpenAPI golden changes only in the create and replace bodies and the components.
- [x] 2.6 The scenarios end to end (feature; T11), after 2.5. Files:
  `tests/feature/write_bodies.feature` (copied from `features/write_bodies.feature`),
  `tests/feature/test_write_bodies.py` (new; the served scenarios read the toy's document; the
  generation scenarios generate a schema copy with a `Run` into `tmp_path`, as T7, and check a body
  against its `BookWrite` with `jsonschema`). Accept: every scenario passes.
- [x] 2.7 Docs, map, CHANGELOG ([D-5](design.md#d-5) to [D-8](design.md#d-8)), after 2.6. Files:
  `docs/modules/ROOT/pages/user-manual/model.adoc` (a section `[#derived-slots]`: `rp_derived`, the
  write forms, a UML class tagged value; the hard-check rows),
  `docs/modules/ROOT/pages/user-manual/serve.adoc` (write transformers: declare the slots, the start
  refusal), `docs/modules/ROOT/pages/reference/http-api.adoc` (bodies are write forms),
  `CHANGELOG.md` (*Unreleased*, under *BREAKING* as DEC-13 decides: "regenerate on upgrade, or the
  start fails"; write forms, `rp_derived`, the start refusal, RISK-2; the commit carries
  `BREAKING CHANGE:`),
  `tests/audit/scenario-map.csv`. Accept: `make check-docs` and `make check-map` green.

## Roadmap

- [x] owner answers DEC-1 to DEC-14, RISK-1 to RISK-7, the scenarios · [x] 0.1 · [x] 1.1 · [x] 1.2 ·
  [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] review (L2+L3) · [x] fix (none, D-15) · [x] `make check-all` · [x] PR 1 (#659) ·
  [x] 2.1 · [x] 2.2 · [x] 2.3 · [x] 2.4 · [x] 2.5 · [x] 2.6 · [x] 2.7 · [x] review ∥ checker (D-22, D-23) ·
  [x] fix · [x] `make check-all` · [ ] PR 2 · [ ] the issue todos below

## Open issues

Each is a todo: what is to be done, and why (R-0012).

- [x] **Owner decides DEC-1 to DEC-14 and RISK-1 to RISK-7** (`inputs/qa.md` Q-1 to Q-17):
  decided by the owner on 2026-12-01, as recommended.
- [x] **Owner signs off the scenarios** of `features/*.feature` and the spec deltas: signed off on
  2026-12-01 (`evidence/signoff.md`).
- [x] **Gate run 2 gaps J and K** (`evidence/clarity-gate.md`): folded in by the lead on
  2026-12-01 (J: the `rp-generation` clause reworded; K: `jsonschema` added to the dev group in
  task 2.1).
- [x] **`collections-of-route` merged** (task 0.1; #642, D-10). Why: shared files and goldens (RISK-3, D-9).
- [ ] **#633**: when PR 1 merges, comment the parameter (`with=label`), the field
  (`referrer_label`), that a comment has none and that labels are read per page; let the PR close it.
- [ ] **#613**: when PR 2 merges, comment `rp_derived`, the write forms and the start refusal;
  let the PR close it. Why: the issue offered a registry-based option, rejected by DEC-2.
- [ ] **#497**: comment the evidence of DEC-9 (the consumer reads member IRIs only) and leave it
  open with its trigger. Why: the issue stays the place for typed members.
- [ ] **Consumer trace (D-12)**: tell the first consumer's change the toolkit change id and
  releases: its CM class can carry `rp_derived: label` (an EA class tagged value) and drop its hand
  body type; its delete pre-check can read `with=label` instead of one listing per referrer class.

## Verification

Builders: `make lint check-quality`. The lead: `make check-all` per stage on the rebased head;
stage 1 also `make test-containers` (a new store query, T12); stage 2 also `make check-types`; the checker:
`make check-docs`, `make check-map`; `openspec validate generic-api-client-types --strict`.
Success: T1 to T12 green, every spec scenario mapped, the goldens changed only as 1.1, 1.3, 2.4 and
2.5 accept. Failure shows as a red T3 query count, a class component changed by stage 2, or an
unmapped test.
