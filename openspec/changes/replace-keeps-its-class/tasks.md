> Derives from: EPIC `replace-keeps-its-class` (proposal.md), issue #540. Decisions: DEC-1 to DEC-6, D-1 to D-8 (design.md).

**Built after `generic-write-contract` stage 2 merges into `develop`** (branch
`feat/generic-write-contract-stage-2`): D-4 and D-5 change `Aggregates.create`, `replace`, `_plan`
and `Documents.framed_body` as that stage leaves them, and T9 extends its test module. Every task:
the failing test first, in the tier named, run red before any production change; narrow checks
`uv run pytest <file>` and `make lint`; task gate `make test-changed check-quality`; commit body
`Refs: replace-keeps-its-class <task> <D-n>` and `Refs: #540`. Tasks 1.1 and 1.4 edit an `inputs`
entry of an `rp-manifest.json` (`books.yaml`; `rp_persistence_services.yaml`): each stops every
pytest session until `make generate` runs, so the lead does it in its own worktree and runs
`make generate` there. Builders never commit, never run `make generate`, `uv sync` or the full
lanes. Two stages, one PR each, both on the branch `feat/replace-keeps-its-class` off `develop`
(stage 2 rebased on stage 1's merge).

## 0. Open decisions (R-0012: one todo per open issue, for the owner, before stage 1 starts)

- [x] 0.1a DEC-1 (changed: the parent's route serves the subclass fully; SMALL), DEC-2, DEC-3,
  DEC-4 (as recommended): decided by the owner, 2026-11-30.
- [ ] 0.1b Owner confirms DEC-5 (the route's contract stays its class's) and DEC-6 (a created
  subclass gets the route class's IRI `{type}`), or names another option. Why: they came out of
  the wider scope after the owner's answers.
- [ ] 0.2 Owner confirms RISK-1 to RISK-7 and signs off the nine spec scenarios
  (`specs/rp-service-api/spec.md`). Why: the gate scored them as proposed.

## 1. Stage 1: the parent's route shows a stored subclass (PR 1)

Order: 1.0 → 1.1 → 1.2 → (1.3 ∥ 1.4) → 1.5 → 1.6.

- [ ] 1.0 Precondition (lead). `generic-write-contract` stage 2 is merged; branch
  `feat/replace-keeps-its-class` off `develop`. Re-read F-2, F-7 (`design.md#context`) on the merged
  code. Accept: the names D-4, D-5 use exist, or the merged ones are recorded as a delivery decision
  (RISK-1).
- [ ] 1.1 The toy class and every confirming test (lead, own worktree; [D-6](design.md#d-6),
  DEC-4). Files: `tests/fixtures/library/books.yaml`, what `make generate` writes from it,
  `tests/unit/api/test_subclass_under_parent_path.py` (new: T1, T2, T3, T6, T7). Run them before
  any production change and record each row's result in the PR. Then mark each red row of T6 and
  T7 `pytest.mark.xfail(strict=True, reason="stage 2")`, so PR 1 is green and stage 2 sees each
  row turn. Accept: the generated diff adds `SpecialIssue` and `theme` only (a changed count
  updated here, RISK-2); the rows marked red in `design.md#tests` are red. **T7 r1 red confirms #540**; green refutes it, the lead says so on
  #540 and keeps r1 as a guard. A row whose result differs from `design.md#tests` goes to the
  lead before stage 1 goes on.
- [ ] 1.2 `stored_class`, `served_class` (services; [D-1](design.md#d-1)). Files:
  `rdf_persistence/api/services/documents.py`, `tests/unit/api/test_documents.py`. Test first: T4.
- [ ] 1.3 Rendering (entrypoints; [D-2](design.md#d-2)), after 1.2. Files:
  `rdf_persistence/api/entrypoints/{responses,router}.py`. Accept: T1, T3 green.
- [ ] 1.4 Listing (lead, own worktree; [D-3](design.md#d-3), DEC-5), in parallel with 1.3. Files:
  `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml`, what `make generate`
  writes, `rdf_persistence/persistence/services/listing.py`,
  `tests/unit/persistence/test_listing_query.py`, `tests/integration/api/test_listing.py` (T5).
  Accept: T2 green after 1.3; T5 green on Fuseki (`make test-containers`).
- [ ] 1.5 Docs and CHANGELOG for stage 1 ([D-7](design.md#d-7): the read, the listing, the
  members, DEC-5), `tests/audit/scenario-map.csv` (the four stage-1 scenarios). Accept:
  `make check-docs`.
- [ ] 1.6 Lead: `make check-all`, `make test-containers`; review, SMALL: one pass; the fix pass;
  `openspec validate replace-keeps-its-class --strict`; PR 1 into `develop`.

## 2. Stage 2: the parent's route writes a subclass as itself (PR 2)

Order: 2.1 ∥ 2.2 → 2.3 → 2.4. T6 and T7 were written red in 1.1; each task removes the `xfail`
marks of the rows it turns green (a mark left on a passing row fails, `strict=True`).

- [ ] 2.1 Create (services; [D-4](design.md#d-4), DEC-6). Files:
  `rdf_persistence/api/services/{documents,aggregates}.py`,
  `tests/unit/api/test_write_transformers_route.py` (T9's create and JSON-LD rows, test first).
  Accept: T6 and those T9 rows green.
- [ ] 2.2 Replace (services; [D-5](design.md#d-5), DEC-2, DEC-3), in parallel with 2.1 (disjoint
  methods of `aggregates.py`; the lead merges). Files: `rdf_persistence/api/services/aggregates.py`,
  `tests/unit/api/test_subclass_under_parent_path.py` (T8, test first),
  `tests/unit/api/test_write_transformers_route.py` (T9's replace row). Accept: T7, T8 green;
  `_settled`'s replace branch, `_typed` and `_type_of` unchanged in `git diff`.
- [ ] 2.3 Docs and CHANGELOG for stage 2 ([D-7](design.md#d-7): the create, the replace, the
  BREAKING line), `tests/audit/scenario-map.csv` (the five stage-2 scenarios). Accept:
  `make check-docs`; no consumer term.
- [ ] 2.4 Lead: `make check-all`; review, SMALL: one pass; the fix pass; `openspec validate
  replace-keeps-its-class --strict`; PR 2 into `develop`.

## Roadmap

- [x] owner decides DEC-1 to DEC-4 · [ ] owner confirms 0.1b, 0.2 · [ ] stage 2 of
  `generic-write-contract` merged · [ ] 1.0 · [ ] 1.1 (red, or #540 refuted) · [ ] 1.2 · [ ] 1.3 ∥ 1.4
  · [ ] 1.5 · [ ] 1.6 PR 1 · [ ] 2.1 ∥ 2.2 · [ ] 2.3 · [ ] 2.4 PR 2 · [ ] the issue todos below

## Open issues

Each is a todo: what is to be done, and why.

- [ ] **Tell `generic-write-contract` (its session or its PR) how its spec delta must read**: "a
  write may name the route's class or one of its subclasses" holds for a create only after stage 2
  here (P-2), and never for a replace, which keeps the stored class (DEC-3). Why: that delta is to be
  archived into `rp-service-api`; as written it would state what the code refuses.
- [ ] **#540**: when PR 1 opens, comment with T7 r1's result from task 1.1 and DEC-2, DEC-3; let
  PR 2 close it. Why: the issue asked for the test that decides it.

## Verification

Builders: `make test-changed check-quality`. The lead: `make generate` (1.1, 1.4), `make
check-all` per stage on the rebased head, `make test-containers` in stage 1 (the listing query);
the checker: `make check-docs`; `openspec validate replace-keeps-its-class --strict`. The PLAN is
gated (`evidence/clarity-gate.md`).
