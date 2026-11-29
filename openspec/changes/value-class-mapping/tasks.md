> Derives from: EPIC `value-class-mapping` (proposal.md), issue #530. Decisions: DEC-1 to DEC-8 (proposal.md), D-1 to D-5 (design.md).

Every task: the failing test first, in the tier named; narrow checks `uv run pytest <file>` and
`make lint`; task gate `make test-changed check-quality`; commit body
`Refs: value-class-mapping <task> <D-n>`. Builders never commit, never run `make generate`,
`uv sync` or the full lanes; the lead does. No task edits a file under `inputs` of an
`rp-manifest.json` (the generator package, `schema/services/schema.py`, `schema_structure.py`, a
model or fixture schema), so no task needs its own worktree or `make generate`. One stage.

## 1. Stage 1: write and read a value

Wave A: 1.1. Wave B: 1.2 ∥ 1.3 ∥ 1.4 (disjoint files). Wave C: 1.5.

- [ ] 1.1 The value path of the mapper (services; [D-1](design.md#d-1), [D-2](design.md#d-2),
  [D-3](design.md#d-3)). Files: `rdf_persistence/persistence/services/mapper.py`,
  `tests/unit/persistence/test_mapper_values.py` (new), `tests/toy.py` (`value_mapper()`, beside
  `toy_mapper()`, so 1.3 imports it from there). Test first: T1 to
  T7. Accept: they pass; T9, every existing `tests/unit/persistence/test_mapper*.py` test, unchanged
  and green; `to_graph`, `to_triples`, `from_graph` keep their signatures.
- [ ] 1.2 Interop with LinkML's dumper (tests only; [D-5](design.md#d-5)), after 1.1. Files:
  `tests/unit/persistence/test_mapper_values.py`. Test first: T8. Accept: it passes with no
  production change; a red T8 caused by the dumper stops the builder and goes to the lead (RISK-1).
- [ ] 1.3 The loaded-graph round trip (feature; [D-2](design.md#d-2)), after 1.1. Files:
  `tests/feature/value_class_mapping.feature` (copied from
  `features/value_class_mapping.feature`), `tests/feature/test_value_class_mapping.py` (new; a
  `fake_session` over `FakeStore`, the toy's `Book`, `value_mapper()` from `tests/toy.py`; the
  check is serialised as Turtle and loaded with `RdfFormat.TURTLE`; the findings `none` are an
  empty list). Test first: T10. Accept: both examples pass.
- [ ] 1.4 The real store (integration; RISK-1), after 1.1. Files:
  `tests/integration/store/test_loading.py`. Test first: T11. Accept: it passes under
  `make test-containers`, which the lead runs once for the stage (the builder runs none).
- [ ] 1.5 Docs, map, CHANGELOG (lead or docs builder; [D-4](design.md#d-4)), after 1.1 to 1.4.
  Files: `docs/modules/ROOT/pages/user-manual/files.adoc`,
  `docs/modules/ROOT/pages/architecture/generation.adoc`, `CHANGELOG.md`,
  `tests/audit/scenario-map.csv`. Accept: `make check-docs` (checker; no consumer term on the
  architecture page); one map row per new spec scenario.

## Open issues

Each is a todo, what is to be done and why (R-0012).

- [ ] The developer confirms or changes DEC-1 to DEC-8 (all proposed, owner away). Why: they were
  taken without the owner; a changed answer re-opens the PLAN before 1.1 starts.
- [ ] The developer signs off `features/value_class_mapping.feature`. Why: the scenarios were
  proposed by the planner (epic-planning step 8).
- [ ] The lead comments on #530 with this change id, and confirms the consumer change
  `v2-05-target-and-fragments` names it (D-12). Why: the golden thread runs both ways.
- [ ] If T8 fails on the dumper (RISK-1), the lead decides with the developer: drop T8 and the
  spec scenario "what LinkML's dumper writes is read", or keep the interop and adapt. Why: DEC-7
  rests on that interop; it is not a mapper defect.
- [ ] Ordered lists stay a No-go. Why: no consumer needs order yet; reopen when one does.

## Roadmap

- [ ] 1.1 · [ ] 1.2 ∥ 1.3 ∥ 1.4 · [ ] 1.5 · [ ] review (one pass, SMALL) ∥ checker · [ ] fix to the
  floor · [ ] `make check-all` and `make test-containers` · [ ] PR

## Verification

Builders: `make test-changed check-quality`. The lead: `make check-all` on the rebased head and
`make test-containers` once (T11); the checker: `make check-docs`;
`openspec validate value-class-mapping --strict`. The PLAN is gated (`evidence/clarity-gate.md`).
