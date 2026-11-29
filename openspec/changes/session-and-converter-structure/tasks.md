> Derives from: EPIC `session-and-converter-structure` ([proposal.md](proposal.md)); issues #453, #343 (in part).

Each task names its decisions (`design.md#pd-n`) and its tests (`design.md#test-design`). Every
task writes its failing or characterising test first. A characterisation golden is never
rewritten in the commit that moves code (`design.md` anti-patterns); a task whose golden changes
stops and reports to the lead. The one exception is task 1.4, which changes the queries on
purpose and refreshes S1's two diagnosis goldens in its own commit.

## 0. Before stage 1 (lead)

- [x] 0.1 Confirm `generic-api-collection-routes`, `floor-behaviour-fixes` and
  `assignee-release-hardening` are merged into `develop` (DEC-9); branch off the fresh `develop`;
  `make reindex`, GitNexus impact on `Transaction`, `Session.__init__`, `is_whole`; a HIGH or
  CRITICAL impact goes to the developer. Reconcile `design.md#pd-1`'s table with the
  `_send_and_confirm` the rebase brought (RISK-1) and record any new step as a delivery decision.

## 1. Stage 1: the transaction's dependence code and the one rule (one PR)

- [x] 1.1 Characterisation of the commit requests (`design.md#pd-10`, S1). Layer: tests. Files:
  `tests/unit/persistence/test_session_cascade_requests.py`,
  `tests/unit/persistence/fixtures/cascade_requests/*.txt`. Record with `RP_REFRESH_GOLDEN=1 uv run
  pytest <file>`, then run plain under two `PYTHONHASHSEED` values: green (a case that differs
  goes to the lead, `design.md` error matrix). Commit alone. Acceptance: seven goldens, a plain run
  writes nothing.
- [x] 1.2 Batch rows (S3, S4; `specs/rp-aggregate-store/spec.md`). Layer: tests (feature). Files:
  `tests/feature/dependent_aggregates.feature` (the two scenarios of
  `features/dependent_cascade_batches.feature`), `tests/feature/test_dependent_aggregates.py`
  (steps over a session on the fake store and a `UnitOfWork` with the library fixture's audits).
  Acceptance: both green on today's code (they characterise; a red one is a bug for the lead).
- [x] 1.3 `Cascade` (`design.md#pd-1`), after 1.1. Layer: services. Files:
  `persistence/services/cascade.py` (new), `persistence/services/session.py` (D-1: `_absence_guards` stays). First: a unit test
  `tests/unit/persistence/test_cascade.py` for `note_part`, `named` and `veiled` (positive and
  negative each), red until the module exists. Acceptance: S1 goldens unchanged; every
  `test_session_dependent_*` test green unedited; `make check-architecture` green.
- [x] 1.4 One query per diagnosis (`design.md#pd-2`, S2), after 1.3. Layer: services. Files:
  `persistence/services/dependence.py`, `persistence/services/cascade.py`,
  `tests/unit/persistence/test_dependence.py` (the two builders),
  `tests/unit/persistence/test_session_dependent_diagnosis.py` (query count over three late-part
  roots; the named root; a gone-by-version whole sends no query). Acceptance: S2 green; only the
  diagnosis goldens of S1 change, refreshed in this commit and named in its body; the lead runs
  `make test-containers` (RISK-3).
- [x] 1.5 Rename `dependents` (`design.md#pd-3`). Layer: services, tenancy, testkit, entrypoints.
  Files: `referrers.py`, `session.py`, `discussion.py`, `tenancy.py`, `fakes.py`, `kit.py`, the 15
  test files (D-3), `CHANGELOG.md`, `architecture/index.adoc`, `architecture/data-flows.adoc`. First: a
  test that `open_session(..., dependents=())` raises `TypeError` and `dependent_records=()` opens.
  Acceptance: S1 goldens unchanged; `grep -rn "dependents="` finds no keyword use except
  `referrers.py`'s `fill(…, dependents=…)` in `referrers_pattern`, which fills the `$dependents`
  placeholder PD-3 keeps; `uv run pytest --collect-only tests/perf/store/test_dependents_cost.py`
  collects (no stage gate runs the perf lane).
- [x] 1.6 One rule, one home (`design.md#pd-4`, S5). Layer: schema services, generator, API
  entrypoints. Files: `schema/services/schema_structure.py`,
  `rdf_persistence_generation/checks/dependence.py`, `api/entrypoints/{kit,openapi,router}.py`,
  `tests/unit/schema/test_schema_structure_dependence.py`. First: the helper tests (S5).
  Acceptance: `test_dependence_check.py` green unedited but for imports; the served OpenAPI
  golden unchanged; `make check-architecture` green (`library-never-imports-the-generator`).
- [x] 1.7 Stage close (lead): `make check-all`, `make test-containers`, review set, PR.

## 2. Stage 2: the converter (one PR)

- [ ] 2.1 Characterisation of the converter (`design.md#pd-10`, S6) on the rebased head. Layer:
  tests. Files: `tests/generator/unit/test_uml_characterisation.py`,
  `tests/generator/fixtures/uml/characterisation/*.txt`. Record with `RP_REFRESH_GOLDEN=1 uv run
  pytest tests/generator/unit/test_uml_characterisation.py`, run plain: green. Commit alone.
- [ ] 2.2 Walk oracles and `_adopt` order (S7, S8; `design.md#pd-6`, `#pd-9`). Files:
  `tests/generator/unit/test_uml_aggregates_walks.py` (today's `walk` and `cycle_through`
  rewritten in the test as recursive oracles over a `dict[int, list[int]]` of successors;
  hypothesis over random graphs of up to 8 classes compares them with PD-6's module functions; a
  3000-class chain; red until 2.4 adds the functions), `test_uml_aggregates.py` (PD-9's two cases,
  green today).
- [ ] 2.3 Constants and connector rows (`design.md#pd-8`, S9), after 2.1. Files: `uml/ea_terms.py`
  (new), `qea.py`, `aggregates.py`, `links.py`, `conventions.py`, `classes.py`, `convert.py`,
  `context.py`, `slots.py`, `tests/generator/unit/test_uml_ea_terms.py` (first, red). Acceptance:
  S6, S9 and the stage1/stage2 goldens unchanged.
- [ ] 2.4 Split `_Pass`, iterate the walks (`design.md#pd-5`, `#pd-6`), after 2.2 and 2.3. File:
  `uml/aggregates.py`. Acceptance: S6, S7, S8 green; `test_uml_aggregates.py` and
  `test_uml_pass_signatures.py` green unedited. If S7 finds a difference the builder cannot
  remove, that function stays and the builder reports it (DEC-5 no-go).
- [ ] 2.5 Dependence in the converter (`design.md#pd-7`), after 2.4. Files: `uml/links.py`,
  `uml/classes.py`, `uml/convert.py`, `uml/context.py`. First: unit tests of `is_whole_end` and
  `is_part_end` (positive and negative each). Acceptance: S6 and `test_uml_own_graph_generated.py`
  green.
- [ ] 2.6 Stage close (lead): comment on #343 with DEC-8's list of what stays open and why;
  `make check-all`; review set; PR. The full review also judges stage 1's findings under the
  floor (`design.md#d-12`: W1 the dead `no_late_part_ask`, W2 the missing `rp:version` negative
  case, and the `pointer_of` name clash), since they were left unfixed in stage 1.

## Roadmap

- [x] 0.1 · [x] 1.1 ∥ 1.2 · [x] 1.3 ∥ 1.6 (D-7) · [x] 1.4 ∥ 1.5 (D-10) · [x] 1.7 · [ ] 2.1 ∥ 2.2 ·
  [ ] 2.3 · [ ] 2.4 · [ ] 2.5 · [ ] 2.6

## Verification

Each builder: `make test-changed check-quality`. The lead: `make check-all` per stage,
`make test-containers` in stage 1, `openspec validate session-and-converter-structure --strict`.
The PLAN is gated ≥ 9/10 (`evidence/clarity-gate.md`).
