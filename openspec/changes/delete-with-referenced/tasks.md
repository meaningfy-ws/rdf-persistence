> Derives from: EPIC `delete-with-referenced` (proposal.md), #967. Decisions: DEC-1 to DEC-3 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-8 ([design.md#decisions](design.md#decisions)). Errors: [design.md#error-matrix](design.md#error-matrix). Clarity gate: `evidence/clarity-gate.md` (the lead's).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast` (it runs only as `make test-changed`'s fallback), `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long
command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout`
around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree; stop a process
by its PID only, never `pkill -f` or any kill by pattern (it reaches other sessions' runs). A task
that edits a file listed under `inputs` of an `rp-manifest.json` (the generator package and the
modules of `library_interface.READING`, here `schema_structure.py`) stops every pytest session
until `make generate` runs: tasks 1.2 and 1.3 carry this guard, and their builder works in its own
worktree and runs `make generate` there. Each test carries its `spec` marker (the scenario it
proves). Commit body `Refs: delete-with-referenced <task> <D-n>`. Review set and checker for SMALL
per `epic-delivery`.

**Tests moved or rewritten.** None. Existing cascade tests (`tests/unit/persistence/test_dependence.py`,
`test_cascade.py`, `test_session_dependent_*.py`) stay in the unit lane and must stay green unedited:
with no mark, D-3 sends `develop`'s discovery template (TC-1.4a). The served goldens change in 1.3
(D-8), refreshed there.

**Tier.** Every new library test is unit tier (`tests/unit/`), on the fake store, as the existing
cascade and route tests are; 1.5's Fuseki case is integration. The route scenarios (`rp-service-api`,
and `rp-reverse-references` "the records go with B") are claimed by 1.5, which drives the route.

## 0. Before the stage starts

- [ ] 0.1 The owner answers Q1 before 1.2, Q2 before 1.4, Q3 before the stage branch.
  - [ ] Todo (Q1): D-2 narrows DEC-3 to marks on the class naming `rp_dependent_on`. Why: the owner
    confirms, or asks for per-class marks (1.2 and 1.3 change).
  - [ ] Todo (Q2): D-4 asks a delete grant on each swept record, unlike DD-31. Why: the owner
    confirms, or chooses DD-31 (1.4's `_kind` and TC-1.4d change).
  - [ ] Todo (Q3): the proposal waits for #932; this PLAN shares no code with it. Why: the owner
    lifts the wait or keeps it.

## 1. Stage 1 (the only stage). Waits: the #932 fix merged (proposal.md; Q3 may lift it).

- [ ] 1.1 The tag, the fields and the toy ([D-1](design.md#d-1), [D-6](design.md#d-6), [D-7](design.md#d-7), [D-8](design.md#d-8)). Lead (schema and `make generate`).
  Files: `rdf_persistence/model/rp_core.yaml` (`RpAnnotation.rp_delete_with_referenced` with a
  description; `DependenceLink.swept_pointers` and `swept_classes`, multivalued, optional);
  `checks/hard.py` `ALLOWED_ANNOTATIONS` (`BOOLEAN`); `tests/fixtures/library/audits.yaml` (D-7);
  the regenerated files and goldens; any toy pin RISK-2 breaks. Test first:
  `tests/unit/core/test_annotations.py` (the tag and its description, red: no member);
  `tests/generator/unit/test_hard_check.py` (value `maybe` refused, red: accepted).
  Accept: both green; `make generate` clean; marks the metamodel scenario "a value that is not a
  boolean".
- [ ] 1.2 The generator rules ([D-2](design.md#d-2), [D-6](design.md#d-6); rows G1 to G4), after 1.1 and Q1. Own worktree, `make generate` there.
  Files: `rdf_persistence_generation/checks/dependence.py` (one `_marked_problems` over the
  annotated classes and their concrete parts, reusing `_why_not_servable`, `is_held`, `pointer_of`);
  `tests/generator/unit/test_dependence_check.py`; `tests/generator/fixtures/dependence/`
  `refused_mark_without_pointer.yaml`, `refused_mark_owned.yaml`, `refused_mark_pointer.yaml`,
  `refused_mark_subclass.yaml`, `ok_mark_multivalued.yaml`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2a | each `refused_mark_*` fixture | one problem, the G-row message, naming class and slot |
  | TC-1.2b | `ok_mark_multivalued.yaml`, and the toy | no problem |

  Accept: green; marks the four metamodel "generation fails" scenarios.
- [ ] 1.3 The mark read into the link ([D-1](design.md#d-1), [D-2](design.md#d-2), [D-8](design.md#d-8)), after 1.1, parallel to 1.2. Own worktree, `make generate` there.
  Files: `schema/services/schema_structure.py:dependence_links` (wherever RISK-1 has put it);
  `schema/services/served_structure.py:whole_class_iris` (docstring: "the classes whose delete
  cascades", `whole_classes` and `swept_classes`); `tests/unit/schema/test_schema_structure_dependence.py`
  (`test_whole_class_iris`: id `union-of-whole-classes` renamed `classes-whose-delete-cascades`, a
  `swept_classes` case added), `tests/unit/api/test_openapi.py`; the served goldens
  `tests/fixtures/library/golden/openapi/openapi.json` and
  `tests/fixtures/library/golden/served_typescript/rp_service.ts` (DELETE `/auditors/{id}` gains
  413), rewritten in this worktree with `make refresh-served-golden` and the diff reviewed (only
  that 413).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3c | `test_whole_class_iris` with a link whose `swept_classes` is `[B]` | `B` in the result |
  | TC-1.3a | the toy's links | `AuditResult`'s: `swept_pointers == [lib:checkedBy]`, `swept_classes == [lib:Auditor]`; every other link `[]` (red: empty) |
  | TC-1.3b | the toy's OpenAPI, DELETE `/auditors/{id}` | answers `DELETE_OF_A_WHOLE` (with 413) (red: no 413) |

  Accept: green; marks "a marked reference" and "the 413 of a swept delete is documented".
- [ ] 1.4 The cascade ([D-3](design.md#d-3), [D-4](design.md#d-4), [D-5](design.md#d-5)), after 1.3 and Q2.
  Files: `persistence/services/dependence.py` (`link_pairs` adds the marked pairs; `discovery_rows`
  with `?by`; `_DISCOVERY` selects the `?key` of D-3; `discovered` splits it); `cascade.py` (`_swept`,
  `_swept_targets`, `refuse_parts_of_removed` reads both); `commit_request.py:_kind` (`REMOVED` for
  a swept part); tests `tests/unit/persistence/test_dependence.py`, `test_cascade.py`, new
  `tests/unit/persistence/test_session_delete_with_referenced.py` (fake store, the toy schema). Every
  refusal row reads the store back unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4a | links with no `swept_pointers` | every query text equal to `develop`'s; `discovered` reads both row shapes |
  | TC-1.4b | auditor X, result R1 `checked_by` X with finding F1, loaded graph L1 | remove X: X, R1, F1, L1 gone, A1 kept |
  | TC-1.4c | as b, plus audit A2 `led_by` X | `InUse` naming A2 only (E2) |
  | TC-1.4d | as b, principal with delete on X only | `Forbidden`, no IRI (E1) |
  | TC-1.4e | R1 naming X1 and X2 | remove X1: R1 gone, X2 kept |
  | TC-1.4f | `Auditor` without `refuse` (schema copy) | R1 removed with X |
  | TC-1.4g | R2 naming X committed between discovery and apply, planted as `test_session_dependent_cascade.py:test_a_part_added_after_discovery_is_a_conflict_naming_the_whole` | `Conflict` naming X (E4) |
  | TC-1.4h | one transaction removes X and adds R2 `checked_by` X | `Conflict` naming R2 and X; nothing sent (E5) |
  | TC-1.4i | one transaction removes A1 and X | R1 `CASCADED`, removed once, `?key` origin A1 |
  | TC-1.4j | `max_roots` 2, X with R1 and F1 | `CommitTooLarge`; nothing sent (E3) |
  | TC-1.4k | a delete rule on `AuditResult` that refuses | its `Refused`; nothing sent (E6) |
  | TC-1.4l | R1 replaced, R1 replaced without X, R1 deleted, each between discovery and apply | `Conflict` "a part of X changed since the delete read it" (E7) |
  | TC-1.4m | one transaction replaces R1 without X and removes X | R1 kept, X removed (E5's counterpart) |
  | TC-1.4n | principal may delete R1 but not read it; A2 `led_by` X readable | `InUse` names X and A2, never R1; with E7 planted, `Conflict` names X, never R1 |

  Accept: green; marks the `rp-reverse-references` scenarios but "the records go with B".
- [ ] 1.5 The route and Fuseki, after 1.4. Files: `tests/unit/api/test_delete_with_referenced_route.py`
  (new, `ToyService`, grants as `test_cascade_delete_route.py`); a case in
  `tests/integration/store/test_dependent_aggregates.py` (TC-1.4b and TC-1.4i on Fuseki, RISK-3).
  Test first: the three `rp-service-api` scenarios and "the records go with B"; red shown once on a
  toy copy without the mark (a `library_with`-style copy of `audits.yaml`): 409, not 204.
  Accept: green; the containers case runs in the lead's `make test-containers`.
- [ ] 1.6 Docs, after 1.4. Files: `docs/modules/ROOT/pages/howto/model.adoc` (the mark under "A part
  stored apart from its whole", G1 to G4 rows in its rule table); `howto/store-and-read.adoc#refuse-referenced`
  (what goes with the root, E1, E2, E4, E7); `:page-checked:` moved on both; `CHANGELOG.md`
  *Unreleased* *Added*. Accept: `make check-docs` green (checker).
- [ ] 1.7 Close (lead): `make scenario-map` with every ADDED scenario named; `make reindex-graph`,
  GitNexus `detect_changes`; `make check-all`; `make test-containers` (1.5); review set and checker;
  PR `feat: delete the marked dependents with the root they reference` into `develop`.
