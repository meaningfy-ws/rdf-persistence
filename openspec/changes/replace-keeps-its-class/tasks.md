> Derives from: EPIC `replace-keeps-its-class` (proposal.md), issue #540. Decisions: DEC-1 to DEC-4, D-1 to D-5 (design.md).

**Built after `generic-write-contract` stage 2 merges into `develop`** (branch
`feat/generic-write-contract-stage-2`): D-2 changes `Aggregates.replace` and `_plan` as that stage
leaves them, and T5 extends its test module. Every task: the failing test first, in the tier named;
narrow checks `uv run pytest <file>` and `make lint`; task gate `make test-changed check-quality`;
commit body `Refs: replace-keeps-its-class <task> <D-n>` and `Refs: #540`. Task 1.1 edits
`books.yaml`, an `inputs` entry of the toy's `rp-manifest.json`: it stops every pytest session
until `make generate` runs, so the lead does it in its own worktree and runs `make generate` there.
Builders never commit, never run `make generate`, `uv sync` or the full lanes. One stage, one PR.

## 0. Open decisions (R-0012: one todo per open issue, for the owner, before stage 1 starts)

- [ ] 0.1 Owner confirms DEC-1 (scope: the replace only), DEC-2 (no `type` keeps the stored
  class), DEC-3 (another class is 422), DEC-4 (the toy class `SpecialIssue`), each as recommended
  in `design.md#decisions`, or names another option. Why: the planner chose them without the
  owner; DEC-3 is a narrow breaking change.
- [ ] 0.2 Owner confirms RISK-1 to RISK-5 and signs off the four spec scenarios
  (`specs/rp-service-api/spec.md`). Why: the gate scored them as proposed.

## 1. Stage 1: a replace keeps its class

Order: 1.0 → 1.1 → 1.2 → 1.3; 1.4 in parallel with 1.3.

- [ ] 1.0 Precondition (lead). `generic-write-contract` stage 2 is merged; branch
  `feature/replace-keeps-its-class` off `develop`. Re-read F-2 and F-5 (`design.md#context`) on the
  merged code: `replace`, `_plan`, `_transformed`, `body_class`. Accept: the names D-2 uses exist,
  or the lead records the merged names as a delivery decision (RISK-1).
- [ ] 1.1 The toy class and the confirming test (lead, own worktree; [D-3](design.md#d-3),
  DEC-4). Files: `tests/fixtures/library/books.yaml`, everything `make generate` writes from it,
  `tests/unit/api/test_replace_keeps_its_class.py` (new). Write T1 (rows r1 to r6) and T2, run them
  with `uv run pytest` before any production change and record which rows are red. Accept: the
  generated diff adds `SpecialIssue` and `theme` only (any changed count updated in this commit,
  RISK-2); **r1 red confirms #540** and the stage goes on. **r1 green refutes it**: the lead keeps T1
  r1, r5, r6 as the guard, drops 1.2 and 1.3, brings any other red row to the owner as one
  question, and the PR closes #540 with that result.
- [ ] 1.2 `Documents.stored_class` (services; [D-1](design.md#d-1)). Files:
  `rdf_persistence/api/services/documents.py`, `tests/unit/api/test_documents.py`. Test first: T3.
  Accept: T3 passes; `served_class` unchanged.
- [ ] 1.3 The replace's class (services; [D-2](design.md#d-2), DEC-2, DEC-3), after 1.2. Files:
  `rdf_persistence/api/services/aggregates.py`, `tests/unit/api/test_replace_keeps_its_class.py`
  (T4), `tests/unit/api/test_write_transformers_route.py` (T5). Test first: T4, T5. Accept: T1 to
  T5 pass; `Documents`' parsing (`_typed`, `_type_of`, `_settled`) unchanged in `git diff`; no
  other test changed.
- [ ] 1.4 Docs, map, CHANGELOG ([D-4](design.md#d-4)), in parallel with 1.3. Files:
  `docs/modules/ROOT/pages/reference/http-api.adoc`, `CHANGELOG.md`,
  `tests/audit/scenario-map.csv` (one row per spec scenario, after 1.3 names the tests). Accept:
  `make check-docs`; no consumer term.
- [ ] 1.5 Lead: `make check-all` (no adapter change, so no `make test-containers`); review, TINY:
  one pass; the fix pass; `openspec validate replace-keeps-its-class --strict`; the PR into
  `develop`.

## Roadmap

- [ ] owner confirms 0.1, 0.2 · [ ] stage 2 of `generic-write-contract` merged · [ ] 1.0 · [ ] 1.1
  (confirm or refute) · [ ] 1.2 · [ ] 1.3 ∥ 1.4 · [ ] 1.5 · [ ] the issue todos below

## Open issues

Each is a todo: what is to be done, and why.

- [ ] **New issue: a subclass on its parent's path is read as `{}` and cannot be created there**
  (`inputs/qa.md` P-2, P-3; DEC-1). File it when stage 1 starts, with the toy class of D-3 as its
  example. Why: DEC-1 leaves both out, and the single read (`router.py` l.316), the listings
  (`served_class` knows served classes only) and the create still fail for such a class.
- [ ] **Tell `generic-write-contract` (its session or its PR) that P-2 contradicts its spec delta**
  "a write may name the route's class or one of its subclasses": true for a replace after this
  change, false for a create until the new issue above is done. Why: that delta is to be archived
  into `rp-service-api` and would then state something the code refuses.
- [ ] **#540**: when the PR opens, comment with the result of task 1.1 (confirmed or refuted) and
  DEC-2, DEC-3; let the PR close it. Why: the issue asked for the test that decides it.

## Verification

Builders: `make test-changed check-quality`. The lead: `make generate` (task 1.1), `make check-all`
on the rebased head; the checker: `make check-docs`; `openspec validate replace-keeps-its-class
--strict`. The PLAN is gated (`evidence/clarity-gate.md`).
