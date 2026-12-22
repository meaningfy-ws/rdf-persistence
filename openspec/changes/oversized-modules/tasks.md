> Derives from: EPIC `oversized-modules` (proposal.md). Decisions: DEC-1 to DEC-8 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-9 ([design.md#decisions](design.md#decisions)). Answers: [inputs/qa.md](inputs/qa.md). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md). Starts after `model-extension` archived.

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast` (it runs only as `make test-changed`'s fallback), `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long
command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout`
around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree. None of the
seven modules is an input of an `rp-manifest.json` (D-1 context), so no task runs `make generate`;
a task that finds it edits such a file stops and tells the lead. Commit body
`Refs: oversized-modules <task> <D-n>`. Review set for MEDIUM per `epic-delivery`; the checker per
stage.

**Moves.** A move task moves the symbols of the D row it names, by symbol (Serena), as D-1 allows
(DEC-3). Its "test first" is the stage's face test, green before and after, and the edited test
files' imports from the new module, red with `ImportError` before the move. A move task lists the
face, its new parts and the importers' import lines among its files, as `split-the-themes` did, so
it can pass `task_max_files` (3); the one-line import edits are not logic. Its accept line
includes: each new module at most 300 lines (`test_module_size.py`, the `CEILINGS` entry removed
when the face reaches 300), `make check-architecture` green, the face test green,
`make lint check-quality` green. Each move task also edits the pins of D-6 for its modules.

**Trims.** A trim task cuts each delegate's docstring to its first sentence (D-1.1). Its accept
line lists the methods whose later sentences it checked on the part, and adds any that the part
lacks. Nothing else changes.

**Tests moved or rewritten.** None moved, renamed or removed. Edited only as DEC-3 allows (an
import line or a patch target); each still runs in its lane as today (`tests/unit/**` unit,
`tests/feature/**` feature, `tests/generator/**` the generator lane) and proves what it proved.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map CHANGE=oversized-modules`):
the lead adds the rows in each stage's close task; each ADDED scenario of `specs/` is named by at
least one row by the stage that proves it.

**Each stage starts** (lead): `make reindex-graph` (after the coordinator grants the slot); the
D-8 re-read of its rows; `model-extension` archived (RISK-1); the GitNexus `impact` lines of its
tasks are in the task (pre-approved HIGH or CRITICAL for a move PR, DEC-8; the index was 258 commits
behind, so the lead re-runs it). **Each stage ends** (its close task): the CHANGELOG *Unreleased*
*Changed* entry lists each moved deep path, old → new; the scenario-map rows; `make check-all`;
`detect_changes` before the last commit; the review set and the checker; PR into `develop`
(`refactor:`).

## 0. Before the first stage

- [x] 0.1 The owner's answers folded in (planner, 2026-12-22): DEC-9 (`Session` outbox break,
  stage 3), DEC-10 (`ServiceKit` stays listed), DEC-11 (MEDIUM), in proposal.md, design.md D-9 and
  `evidence/decisions-log.md`. Accept: no open question; the gate at or above 9 by a fresh reviewer.

## 1. Stage 1: the four small modules (D-2, DEC-6). Waits: `model-extension` archived (RISK-1).

- [ ] 1.1 Face test for the four faces · D-7 · DEC-3 · small 60
  - Files: `tests/unit/api/test_oversized_faces.py` (new).
  - Steps: for `problems`, `kit_wiring`, `documents`, `service`: record the public members with
    `face_of` and a table of the 19 problem kinds' slug, title and status (INV-3); grep `patch(`
    and `monkeypatch.setattr` on the names the stage moves (RISK-4) and list them in the task report.
  - Done when: the new test is green on the unmoved code.
- [ ] 1.2 Move the kinds table out of `problems.py` · D-2 · DEC-3 · small 170
  - Impact (index 258 commits behind): `problem_of` LOW, 4 direct.
  - Files: `rdf_persistence/api/entrypoints/problems.py`, `problem_kinds.py` (new); the importers'
    import lines (about 14 files), `tests/unit/layout_table.py`, `tests/unit/tooling/test_module_size.py`.
  - Steps: test first (the tests' import of `problem_kinds`, red); move the D-2 rows by symbol;
    importers import from `problem_kinds`; `CEILINGS` loses `problems.py`.
  - Keep: the bytes of every answer (INV-3); `test_problems.py`, `test_problem_of.py` unchanged.
  - Done when: `problems.py` ≤ 300; fallback `problem_handlers.py` (D-2) used if not.
- [ ] 1.3 Move `KitParts` out of `kit_wiring.py` · D-2 · DEC-3 · small 90
  - Impact: `ServiceKit` CRITICAL (42), unchanged by this task (a name moves, not the kit).
  - Files: `rdf_persistence/api/entrypoints/kit_wiring.py`, `kit_parts.py` (new), `kit.py` and the
    other importers' import lines, `tests/unit/layout_table.py`, `tests/unit/tooling/test_module_size.py`.
  - Steps: test first; move `KitParts`, `wrapped_stores`, `body_limits`, `context_url`; the face
    `wire` imports them; `.importlinter` order `kit_wiring > kit_parts`.
  - Done when: `kit_wiring.py` ≤ 300, its `CEILINGS` entry gone.
- [ ] 1.4 Move `require_same_principals` to `service_startup.py` · D-2 · DEC-6 · small 15
  - Files: `rdf_persistence/api/entrypoints/service.py`, `service_startup.py`,
    `mcp_server.py`, `tests/unit/tooling/test_module_size.py`.
  - Steps: test first (import from `service_startup`, red); move; `__all__` of `service.py` loses it;
    `mcp_server.py:20` changes its import.
  - Keep: the function and its error text.
  - Done when: `service.py` ≤ 300, `CEILINGS` entry gone. Drop the task if `public-faces` already
    brought `service.py` to ≤ 300 (error matrix, RISK-2).
- [ ] 1.5 Trim the delegates of `Documents` · D-2 · DEC-7 · small 0 (removes about 85 lines)
  - Files: `rdf_persistence/api/services/documents.py`, `tests/unit/tooling/test_module_size.py`.
  - Steps: trim (D-1.1) and check the later sentences on `DocumentScope`, `DocumentClasses`,
    `PlainBodies`, `PartSettler`, `Renderer`, `BodyParser`.
  - Done when: `documents.py` ≤ 300, `CEILINGS` entry gone; the checked methods are listed.
- [ ] 1.6 Close stage 1 · D-6 · DEC-3
  - Files: `CHANGELOG.md`, `tests/audit/scenario-map.csv`, `docs/modules/ROOT/partials/reference/python-api.adoc` (regenerated by `make check-docs`'s generator, not by hand).
  - Done when: the *Changed* entry lists every moved path; `make check-all` green; review set and
    checker done; PR open into `develop`.

## 2. Stage 2: `Aggregates` (D-3, DEC-7). Waits: stage 1 merged.

- [ ] 2.1 Face test for `Aggregates` · D-7 · INV-1 · small 30
  - Files: `tests/unit/api/test_oversized_faces.py`.
  - Steps: record the seven public members; name the INV-2 suite files and run them green before.
  - Done when: green on the unmoved code.
- [ ] 2.2 Move the class and transform helpers · D-3 · DEC-7 · small 195
  - Impact: `Aggregates` MEDIUM, 13 direct.
  - Files: `rdf_persistence/api/services/aggregates.py`, `stored_classes.py` (new),
    `write_transforms.py` (new), `tests/unit/layout_table.py`.
  - Steps: test first (the new parts' imports, red); move the two D-3 rows; the face builds them in
    `__init__`; `transforms` stays a public delegate.
  - Keep: the order of guards (INV-2).
  - Done when: both new modules ≤ 300 and ≥ 60; INV-2 suite green.
- [ ] 2.3 Move the triples and planning · D-3 · DEC-7 · small 305
  - Files: `rdf_persistence/api/services/aggregates.py`, `written_triples.py` (new),
    `write_planning.py` (new), `tests/unit/layout_table.py`, `tests/unit/tooling/test_module_size.py`,
    `.importlinter`.
  - Steps: test first; move the two D-3 rows; `write_planning` receives the other parts and
    `new_iri` as a callable (D-1); `.importlinter` order `aggregates > write_planning >
    write_transforms | written_triples > stored_classes`; `CEILINGS` loses `aggregates.py`.
  - Keep: `write_all` is all-or-nothing (INV-2); the 59 lines of `fine-grained-access` move whole.
  - Done when: `aggregates.py` ≤ 300 and every new module ≤ 300; fallback `write_steps.py` (D-3).
- [ ] 2.4 Close stage 2 · D-6
  - Files: `CHANGELOG.md`, `tests/audit/scenario-map.csv`.
  - Done when: as 1.6.

## 3. Stage 3: `Session` (D-4, D-9). Waits: stage 2 merged; `model-extension` archived. Two PRs: the move (3.1 to 3.4, `refactor:`), then the break (3.5, `feat!:`).

- [ ] 3.1 Extend the face test of `Session` · D-7 · INV-1 · small 20
  - Files: `tests/unit/persistence/test_session_face.py`.
  - Done when: green on the unmoved code.
- [ ] 3.2 Move `open_session` · D-4 · DEC-3 · small 95
  - Impact: `Session` CRITICAL (130 direct), pre-approved (DEC-8); `open_session` is a root name.
  - Files: `rdf_persistence/persistence/services/session.py`, `session_open.py` (new),
    `rdf_persistence/__init__.py`, `tests/fixtures/public-surface.json`, `tests/unit/layout_table.py`.
  - Steps: test first (`test_lazy_exports.py` and the surface test, red on the module row); move;
    update the lazy row and the surface's module; `.importlinter` `session_open` above the face.
  - Keep: the root name and its docstring (22 lines).
  - Done when: root `open_session` resolves; 60 files that mention it checked by the suite.
- [ ] 3.3 Trim the delegates of `Session` · D-4 · D-1.1 · small 0 (removes about 50 lines)
  - Files: `rdf_persistence/persistence/services/session.py`.
  - Steps: as the Trims paragraph, against `SessionParts`, `KeyReads`, `Outbox`, `LoadedGraphs`.
  - Done when: measured about 340; the checked methods are listed.
- [ ] 3.4 Close the move PR of stage 3 · D-9
  - Files: `tests/unit/tooling/test_module_size.py`, `CHANGELOG.md`, `tests/audit/scenario-map.csv`.
  - Steps: `CEILINGS` lowers `session.py` to the measured count (about 340), the reason beside it:
    task 3.5 removes the entry.
  - Done when: as 1.6; PR `refactor:` merged before 3.5 starts.
- [ ] 3.5 Make the outbox public, drop its seven delegates · D-9 · DEC-9 · small 60
  - Impact: `Session` CRITICAL (130 direct); the owner approved this `feat!` (DEC-9); the lead
    re-runs `impact` on the seven delegates (`activities`, `pending_activities`, `relayed_since`,
    `mark_relayed`, `mark_failed`, `activity_iri`, `is_recorded`) and lists their callers.
  - Files: `rdf_persistence/persistence/services/session.py`, the callers' call lines (`relay.py`,
    `kit_events.py`, the tests that call a delegate), `tests/unit/persistence/test_session_face.py`,
    `docs/modules/ROOT/pages/howto/access.adoc`, `CHANGELOG.md`, `tests/unit/tooling/test_module_size.py`.
  - Steps: test first (`session.outbox.<name>` for each of the seven, red; the face test now
    expects `outbox` and not the seven); `Session.outbox` is the `Outbox` built in `__init__`; the
    delegates go; every caller changes; the INV-2 suite (`test_pending_mark.py`,
    `test_session_transaction.py`) changes call lines only.
  - Keep: the behaviour of each outbox method, its exception and its logger.
  - Done when: `session.py` ≤ 300, `CEILINGS` entry gone; the CHANGELOG *Changed* migration note
    lists each old call → `session.outbox.<name>`; PR `feat!:`.

## 4. Stage 4: `ServiceKit` (D-5, D-9). Waits: stage 3 merged; `model-extension` archived. Stops at the non-breaking trim (DEC-10).

- [ ] 4.1 Extend the face test of `ServiceKit` · D-7 · INV-1 · small 20
  - Files: `tests/unit/api/test_api_faces.py`.
  - Done when: green on the unmoved code.
- [ ] 4.2 Trim the delegates of `ServiceKit` · D-5 · D-1.1 · small 0 (removes about 215 lines)
  - Impact: `ServiceKit` CRITICAL (42), pre-approved (DEC-8).
  - Files: `rdf_persistence/api/entrypoints/kit.py`.
  - Steps: as the Trims paragraph, against the eight `Kit*` parts and `CallerSessions`.
  - Done when: measured about 443; the checked methods are listed.
- [ ] 4.3 Close stage 4 · D-9 · DEC-10
  - Files: `tests/unit/tooling/test_module_size.py`, `CHANGELOG.md`, `tests/audit/scenario-map.csv`.
  - Steps: `CEILINGS` keeps `kit.py` at the measured count with the reason beside it, and names
    the later EPIC that owns the group-wide break (a backlog line in `openspec/changes/README.md`).
  - Done when: as 1.6; `kit.py` is the one module listed.
