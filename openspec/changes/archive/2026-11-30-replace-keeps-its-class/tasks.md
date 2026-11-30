> Derives from: EPIC `replace-keeps-its-class` (proposal.md), issue #540. Decisions: DEC-1 to DEC-10, D-1 to D-11 (design.md).

**Built after `generic-write-contract` stage 2 merges into `develop`** (branch
`feat/generic-write-contract-stage-2`): D-4 and D-5 change `Aggregates.create`, `replace`, `_plan`
and `Documents.framed_body` as that stage leaves them, and T9 extends its test module. Every task:
the failing test first, in the tier named, run red before any production change; narrow checks
`uv run pytest <file>` and `make lint`; task gate `make test-changed check-quality`; commit body
`Refs: replace-keeps-its-class <task> <D-n>` and `Refs: #540`. Builders never commit, never run
`make generate`, `uv sync` or the full lanes in a shared worktree.

**Generated inputs.** Tasks 1.1 (`books.yaml`), 1.4 (`rp_persistence_services.yaml`) and 3.4 (every
file of `rdf_persistence_generation/`) edit an `inputs` entry of an `rp-manifest.json`: each stops
every pytest session until `make generate` runs. Its brief says so; its worker (the lead for 1.1
and 1.4, a builder for 3.4) works in its own worktree and runs `make generate` there, and the lead
merges the result.

Three stages, one PR each, on `feat/replace-keeps-its-class` off `develop`, each stage rebased on
the previous one's merge.

## 0. Open decisions (R-0012: one todo per open issue, for the owner, before stage 1 starts)

- [x] 0.1a DEC-1 (changed), DEC-2, DEC-3, DEC-4: decided by the owner, 2026-11-30.
- [x] 0.1b DEC-5 (changed: the family's contract), DEC-6: decided by the owner, 2026-11-30.
- [x] 0.1c DEC-7 (a disagreeing slot is not filterable), DEC-8 (`anyOf`, no discriminator), DEC-9
  (`<Class>Family` union types), DEC-10 (`absent` means no value, whatever the class): accepted by
  the owner, 2026-11-30, as recommended; the `design.md` size gap accepted too.
- [x] 0.2 Owner confirms RISK-1 to RISK-8 and signs off the spec scenarios
  (`specs/rp-service-api/spec.md`, `specs/rp-generation/spec.md`). Why: the gate scored them as
  proposed.

## 1. Stage 1: the parent's route shows a stored subclass (PR 1)

Order: 1.0 → 1.1 → 1.2 → (1.3 ∥ 1.4) → 1.5 → 1.6.

- [x] 1.0 Precondition (lead). `generic-write-contract` stage 2 is merged; branch
  `feat/replace-keeps-its-class` off `develop`. Re-read F-2, F-9 (`design.md#context`) on the merged
  code. Accept: the names D-4, D-5 use exist, or the merged ones are a delivery decision (RISK-1).
- [x] 1.1 The toy class and the confirming tests of stages 1 and 2 (lead, own worktree;
  [D-6](design.md#d-6), DEC-4). Files: `tests/fixtures/library/books.yaml`, what `make generate`
  writes, `tests/unit/api/test_subclass_under_parent_path.py` (new: T1, T2, T3, T6, T7). Run them
  before any production change; record each row's result in the PR; then mark each red row of T6
  and T7 `pytest.mark.xfail(strict=True, reason="stage 2")`. Accept: the generated diff adds
  `SpecialIssue` and `theme` only (RISK-2); the rows marked red in `design.md#tests` are red. **T7 r1
  red confirms #540**; green refutes it, said on #540, r1 kept as a guard. A row whose result
  differs from `design.md#tests` goes to the lead before stage 1 goes on.
- [x] 1.2 `stored_class`, `served_class` (services; [D-1](design.md#d-1)). Files:
  `rdf_persistence/api/services/documents.py`, `tests/unit/api/test_documents.py`. Test first: T4.
- [x] 1.3 Rendering (entrypoints; [D-2](design.md#d-2)), after 1.2. Files:
  `rdf_persistence/api/entrypoints/{responses,router}.py`. Accept: T1, T3 green.
- [x] 1.4 Listing membership (lead, own worktree; [D-3](design.md#d-3)), in parallel with 1.3.
  Files: `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml`, what
  `make generate` writes, `rdf_persistence/persistence/services/listing.py`,
  `tests/unit/persistence/test_listing_query.py`, `tests/integration/api/test_listing.py` (T5).
  Accept: T2 green after 1.3; T5 green (`make test-containers`).
- [x] 1.5 Docs, CHANGELOG, map for stage 1 ([D-10](design.md#d-10): the reads; D-11). Accept:
  `make check-docs`.
- [x] 1.6 Lead: `make check-all`, `make test-containers`; review, MEDIUM: the review set
  `develop/agents.adoc` gives MEDIUM; the fix pass; `openspec validate replace-keeps-its-class
  --strict`; PR 1 into `develop`.

## 2. Stage 2: the parent's route writes a subclass as itself (PR 2)

Order: 2.1 ∥ 2.2 → 2.3 → 2.4. Each task removes the `xfail` marks of the rows it turns green (a
mark left on a passing row fails, `strict=True`).

- [x] 2.1 Create (services; [D-4](design.md#d-4), DEC-6). Files:
  `rdf_persistence/api/services/{documents,aggregates}.py`,
  `tests/unit/api/test_write_transformers_route.py` (T9's create and JSON-LD rows, test first).
  Accept: T6 and those T9 rows green.
- [x] 2.2 Replace (services; [D-5](design.md#d-5), DEC-2, DEC-3), in parallel with 2.1 (disjoint
  methods of `aggregates.py`; the lead merges). Files: `rdf_persistence/api/services/aggregates.py`,
  `tests/unit/api/test_subclass_under_parent_path.py` (T8, test first),
  `tests/unit/api/test_write_transformers_route.py` (T9's replace row). Accept: T7, T8 green;
  `_settled`'s replace branch, `_typed`, `_type_of` unchanged in `git diff`.
- [x] 2.3 Docs, CHANGELOG, map for stage 2 ([D-10](design.md#d-10): the create, the replace, the
  BREAKING line). Accept: `make check-docs`; no consumer term.
- [x] 2.4 Lead: `make check-all`; review (MEDIUM set); the fix pass; validate; PR 2.

## 3. Stage 3: the route's contract is the family's (PR 3)

Order: 3.1 → (3.2 → 3.3) ∥ 3.4 → 3.5 → 3.6.

- [x] 3.1 The confirming tests (builder): T10's route rows and T11 written and run red; T12 written
  in 3.4. Files: `tests/unit/persistence/test_listing_family.py` (new),
  `tests/unit/api/test_subclass_under_parent_path.py`, `tests/unit/api/test_openapi.py`. Accept:
  the rows red as `design.md#tests` says.
- [x] 3.2 Family slots (services; [D-7](design.md#d-7), DEC-7, DEC-10). Files:
  `rdf_persistence/persistence/services/listing.py`, `tests/unit/persistence/test_listing_family.py`.
  Accept: T10 green; `listable_slots` unchanged for a class without descendants.
- [x] 3.3 OpenAPI (entrypoints; [D-8](design.md#d-8), DEC-8), after 3.2. Files:
  `rdf_persistence/api/entrypoints/openapi.py`, `tests/unit/api/test_openapi.py`; the lead runs
  `make refresh-served-golden` and reviews the diff of `golden/openapi/openapi.json` (only the
  `magazines` routes change). Accept: T11 green; `tests/unit/api/test_contract.py` green (RISK-5).
- [x] 3.4 TypeScript (generator, builder in its own worktree; [D-9](design.md#d-9), DEC-9), in
  parallel with 3.2–3.3. Files: `rdf_persistence_generation/extensions/typescript.py`,
  `rdf_persistence_generation/templates/typescript/module.ts.jinja`,
  `tests/generator/unit/test_ext_typescript.py` (T12, test first); then `make generate` in that
  worktree (the toy's generated TypeScript) and the served TypeScript golden refreshed by the lead
  after the merge. Accept: T12 green; the generated diff adds `MagazineFamily` only.
- [x] 3.5 Docs, CHANGELOG, map for stage 3 ([D-10](design.md#d-10): family filters, `anyOf`,
  `<Class>Family`). Accept: `make check-docs`.
- [x] 3.6 Lead: `make check-all`; review (MEDIUM set); the fix pass; validate; PR 3.

## Roadmap

- [x] owner decides DEC-1 to DEC-10 · [x] owner confirms 0.2 · [x] stage 2 of
  `generic-write-contract` merged (D-12) · [x] stage 1 (1.0 – 1.6, PR 1) · [x] stage 2 (2.1 – 2.4, PR 2) ·
  [x] stage 3 (3.1 – 3.6, PR 3) · [x] the issue todos below (the two left open moved to #587)

## Open issues

Each is a todo: what is to be done, and why.

- [x] **Tell `generic-write-contract` (its session or its PR) how its spec delta must read**: "a
  write may name the route's class or one of its subclasses" holds for a create only after stage 2
  here (P-2), and never for a replace, which keeps the stored class (DEC-3). Why: that delta is to be
  archived into `rp-service-api`; as written it would state what the code refuses. Done here
  instead (D-33): `generic-write-contract` was archived first, so this change's delta MODIFIES
  "A read body goes back unchanged" (a create may name a subclass, a replace only the stored class).
- [x] **One family helper** (moved to #587; D-15, S1-W7, F-W20, F-S1): lift the family derivation of
  `Documents._family`, `Listings._family`, `reference_collections.py` (`member_class_iris`),
  `family_listable_slots`, `openapi.py` `family_kinds` and the TypeScript `families()` into one
  schema-layer function, with one stated rule for classes that take a served root as a mixin (the
  TypeScript excludes them, the others include them). Why: six copies can disagree, and a member
  listed by one would answer 404 through another or be missing from `<Class>Family`. Edits an
  `rp-manifest` input.
- [x] **A bootstrap for the generator's own models** (moved to #587; D-27, F-W22): `make generate` fails with an
  `ImportError` when an extension imports a record just added to `rp_generation.yaml`; generate
  the generator's models first, or document the two-step order in `develop/generator.adoc`. Why:
  the next `Ts*` record repeats the hand workaround.
- [x] **#540**: when PR 1 opens, comment with T7 r1's result from task 1.1 and DEC-2, DEC-3; let
  PR 2 close it. Why: the issue asked for the test that decides it.

## Verification

Builders: `make test-changed check-quality`. The lead: `make generate` (1.1, 1.4; 3.4's merge),
`make refresh-served-golden` (3.3, 3.4), `make check-all` per stage on the rebased head,
`make test-containers` in stage 1; the checker: `make check-docs`; `openspec validate
replace-keeps-its-class --strict`. The PLAN is gated (`evidence/clarity-gate.md`).
