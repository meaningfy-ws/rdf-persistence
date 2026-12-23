> Derives from: EPIC `oversized-modules` (proposal.md). Decisions: DEC-1 to DEC-11 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-9 ([design.md#decisions](design.md#decisions)). Answers: [inputs/qa.md](inputs/qa.md). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md). Starts after `model-extension` archived (met 2026-12-21).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast` (it runs only as `make test-changed`'s fallback), `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long
command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout`
around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree. None of the
six modules is an input of an `rp-manifest.json` (D-1 context), so no task runs `make generate`;
a task that finds it edits such a file stops and tells the lead. Commit body
`Refs: oversized-modules <task> <D-n>`. Review set for MEDIUM per `epic-delivery`; the checker per
stage.

**Moves.** A move task moves the symbols of the D row it names, by symbol (Serena), as D-1 allows
(DEC-3). Its "test first" is the stage's face test, green before and after, and the edited test
files' imports from the new module, red with `ImportError` before the move. A move task lists the
face, its new parts and the importers' import lines among its files, as `split-the-themes` did, so
it can pass `task_max_files` (3); the import and qualifier edits (one line each) are not logic. Its accept line
includes: each new module at most 300 lines (`test_module_size.py`, the `CEILINGS` entry removed
when the face reaches 300), `make check-architecture` green, the face test green,
`make lint check-quality` green. Each move task also edits the pins of D-6 for its modules.

**Trims.** A trim task cuts each delegate's docstring to its first sentence (D-1.1). Its accept
line lists the methods whose later sentences it checked on the part, and adds any that the part
lacks. Nothing else changes.

**Tests moved or rewritten.** None moved, renamed or removed. Edited only as DEC-3 allows (an
import line or a patch target); each still runs in its lane as today (`tests/unit/**` unit,
`tests/feature/**` feature, `tests/generator/**` the generator lane) and proves what it proved.

**Scenario proofs** (`specs/rp-package-boundaries/spec.md`). A face keeps its members: the face
tests of D-7 (tasks 1.1, 2.1, 3.1, 4.1). A moved name is not re-exported: the import test of task 3.2,
`test_lazy_exports.py`, and the importers' `ImportError`. The outbox is read through its part: the
test of tasks 3.5 and 3.7. A part imports its face: `make check-architecture`. A problem answer
keeps its bytes: the table of task 1.2. The size guard after the last stage: `test_module_size.py`
in tasks 1.5, 2.4, 3.4, 3.7 and 4.3.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map CHANGE=oversized-modules`):
the lead adds the rows in each stage's close task; each ADDED scenario of `specs/` is named by at
least one row by the stage that proves it.

**Each stage starts** (lead): `make reindex-graph` (after the coordinator grants the slot); the
D-8 re-read of its rows (RISK-1, RISK-2); the GitNexus `impact` lines of its tasks are in the task
(pre-approved HIGH or CRITICAL for a move PR, DEC-8; the index was 258 commits behind when they were
taken, so the lead re-runs them). **Each stage ends** (its close task): the CHANGELOG *Unreleased*
*Changed* entry lists each moved deep path, old → new; the scenario-map rows; `make check-all`;
`detect_changes` before the last commit; the review set and the checker; PR into `develop`
(`refactor:`).

## 0. Before the first stage

- [x] 0.1 The owner's answers folded in (planner, 2026-12-22): DEC-9 (`Session` outbox break,
  stage 3), DEC-10 (`ServiceKit` stays listed), DEC-11 (MEDIUM), in proposal.md, design.md D-9 and
  `evidence/decisions-log.md`. Accept: no open question; the gate at or above 9 by a fresh reviewer.

## 1. Stage 1: the three small modules (D-2). Waits: nothing (`model-extension` is archived).

- [x] 1.1 Face test for the three faces · D-7 · DEC-3 · small 60
  - Files: `tests/unit/api/test_oversized_faces.py` (new).
  - Steps: for `problems`, `kit_wiring`, `documents`: record the public members with
    `face_of` and a table of the 19 problem kinds' slug, title and status; grep `patch(`
    and `monkeypatch.setattr` on the names the stage moves (RISK-4) and list them in the task report.
  - Done when: the new test is green on the unmoved code.
- [x] 1.2 Move the kinds table out of `problems.py` · D-2 · DEC-3 · small 170
  - Impact (index 258 commits behind): `problem_of` LOW, 4 direct.
  - Files: `rdf_persistence/api/entrypoints/problems.py`, `problem_kinds.py` (new); the 11 importers
    of the constants (59 uses, qualifier or import edits), `tests/unit/layout_table.py`,
    `tests/unit/tooling/test_module_size.py`.
  - Steps: test first (the tests' import of `problem_kinds`, red); move the D-2 rows by symbol
    (`_EXPLAINED` and `_REFUSAL_STATUSES` stay); importers read from `problem_kinds`; `CEILINGS`
    loses `problems.py`.
  - Keep: the bytes of every answer; `test_problems.py`, `test_problem_of.py` unchanged.
  - Done when: `problems.py` ≤ 300; fallback `problem_handlers.py` (D-2) used if not.
- [x] 1.3 Move `KitParts` out of `kit_wiring.py` · D-2 · DEC-3 · small 90
  - Impact: `ServiceKit` CRITICAL (42), unchanged by this task (a name moves, not the kit).
  - Files: `rdf_persistence/api/entrypoints/kit_wiring.py`, `kit_parts.py` (new), `kit.py` and the
    other importers' import lines, `tests/unit/layout_table.py`, `tests/unit/tooling/test_module_size.py`.
  - Steps: test first; move `KitParts`, `wrapped_stores`, `body_limits`, `context_url`; the face
    `wire` imports them; `.importlinter` order `kit_wiring > kit_parts`.
  - Done when: `kit_wiring.py` ≤ 300, its `CEILINGS` entry gone.
- [x] 1.4 Trim the delegates of `Documents` · D-2 · DEC-7 · small 0 (removes about 85 lines)
  - Files: `rdf_persistence/api/services/documents.py`, `tests/unit/tooling/test_module_size.py`.
  - Steps: trim (D-1.1) and check the later sentences on `DocumentScope`, `DocumentClasses`,
    `PlainBodies`, `PartSettler`, `Renderer`, `BodyParser`.
  - Done when: `documents.py` ≤ 300, `CEILINGS` entry gone; the checked methods are listed.
- [x] 1.5 Close stage 1 · D-6 · DEC-3
  - Files: `CHANGELOG.md`, `tests/audit/scenario-map.csv`, `docs/modules/ROOT/partials/reference/python-api.adoc` (regenerated by `make check-docs`'s generator, not by hand).
  - Done when: the *Changed* entry lists every moved path; `make check-all` green; review set and
    checker done; PR open into `develop`.

## 2. Stage 2: `Aggregates` (D-3, DEC-7). Waits: stage 1 merged.

- [x] 2.1 Face test for `Aggregates` · D-7 · DEC-3 · small 30
  - Files: `tests/unit/api/test_oversized_faces.py`.
  - Steps: record the seven public members; name the unchanged write suites of the design's Invariants (`test_write_all.py` and the rest) and run them green before;
    add an order test: with the stored class, transform and reference checks recorded as calls, a
    stale `replace` raises `Conflict` before any transform call, and `write_all` checks before it
    writes.
  - Done when: green on the unmoved code.
- [x] 2.2 Move the class and transform helpers · D-3 · DEC-7 · small 195
  - Impact: `Aggregates` MEDIUM, 13 direct.
  - Files: `rdf_persistence/api/services/aggregates.py`, `stored_classes.py` (new),
    `write_transforms.py` (new), `tests/unit/layout_table.py`.
  - Steps: test first (the new parts' imports, red); move the two D-3 rows; the face builds them in
    `__init__`; `transforms` stays a public delegate.
  - Keep: the order of guards (the order test of task 2.1).
  - Done when: both new modules ≤ 300 and ≥ 60; the write suites and the order test green.
- [x] 2.3 Move the triples and planning · D-3 · DEC-7 · small 305
  - Files: `rdf_persistence/api/services/aggregates.py`, `written_triples.py` (new),
    `write_planning.py` (new), `tests/unit/layout_table.py`, `tests/unit/tooling/test_module_size.py`,
    `.importlinter`.
  - Steps: test first; move the two D-3 rows (`_Planned` becomes public `Planned`; the
    `HAND_WRITTEN` pin in `tests/unit/testkit/test_model_guard.py` changes with it); `write_planning` receives the other parts and
    `new_iri` as a callable (D-1); `.importlinter` order `aggregates > write_planning >
    write_transforms | written_triples > stored_classes`; `CEILINGS` loses `aggregates.py`.
  - Keep: `write_all` is all-or-nothing (the write suites); the 59 lines of `fine-grained-access` move whole.
  - Done when: `aggregates.py` ≤ 300 and every new module ≤ 300; fallback `write_steps.py` (D-3).
- [x] 2.4 Close stage 2 · D-6
  - Files: `CHANGELOG.md`, `tests/audit/scenario-map.csv`.
  - Done when: as 1.5.

## 3. Stage 3: `Session` (D-4, D-9). Waits: stage 2 merged. Two PRs: the move (3.1 to 3.4, `refactor:`), then the break (3.5 to 3.8, `feat!:`).

- [x] 3.1 Extend the face test of `Session` · D-7 · DEC-3 · small 20
  - Files: `tests/unit/persistence/test_session_face.py`.
  - Done when: green on the unmoved code.
- [x] 3.2 Move `open_session` · D-4 · DEC-3 · small 95
  - Impact: `Session` CRITICAL (130 direct), pre-approved (DEC-8); `open_session` is a root name.
  - Files: `rdf_persistence/persistence/services/session.py`, `session_open.py` (new),
    `rdf_persistence/__init__.py`, `tests/fixtures/public-surface.json`, `tests/unit/layout_table.py`,
    `.importlinter` (a row of the layers chain), the import lines of `tenant_sessions.py`,
    `schema_sessions.py`, `testkit/fakes.py` and the tests.
  - Steps: test first (`test_lazy_exports.py` and the surface test, red on the module row); move;
    update the lazy row and the surface's module; `.importlinter` `session_open` above the face.
  - Keep: the root name and its docstring (22 lines).
  - Done when: root `open_session` resolves; 60 files that mention it checked by the suite.
- [x] 3.3 Trim the delegates of `Session` · D-4 · D-1.1 · small 0 (removes about 259 lines)
  - Checked on the part (D-16 lists what stayed): `activities`, `history`, `pending_activities`, `relayed_since`, `mark_relayed`, `activity_iri`, `is_recorded`, `load_graph`, `loaded_graph`, `loaded_graphs`, `key_duplicates`, `remove`.
  - Files: `rdf_persistence/persistence/services/session.py`.
  - Steps: as the Trims paragraph, against `SessionParts`, `KeyReads`, `Outbox`, `LoadedGraphs`.
  - Done when: measured about 370 (D-4); the checked methods are listed.
- [x] 3.4 Close the move PR of stage 3 · D-9
  - Files: `tests/unit/tooling/test_module_size.py`, `CHANGELOG.md`, `tests/audit/scenario-map.csv`.
  - Steps: `CEILINGS` lowers `session.py` to the measured count (about 370), the reason beside it.
  - Done when: as 1.5; PR `refactor:` merged before 3.5 starts.
The break PR (`feat!:`, DEC-9) is tasks 3.5 to 3.8, green after each: the callers move first, the
delegates go last. The eight delegates are `activities`, `history`, `pending_activities`,
`relayed_since`, `mark_relayed`, `mark_failed`, `activity_iri`, `is_recorded`; the lead re-runs
`impact` on them and greps their callers at the stage start (design D-4 lists the known ones: 29
files, 88 hits at planning). Like a move task, 3.6 lists many files whose edit is one call line.

- [x] 3.5 Add `Session.outbox` and move the library's callers · D-9 · DEC-9 · small 25
  - Impact: `Session` CRITICAL (130 direct); the owner approved this `feat!` (DEC-9).
  - Files: `rdf_persistence/persistence/services/session.py`, then the call lines of `relay.py`,
    `kit_events.py`, `collaboration.py` (`Collaboration.history`, the one caller of
    `Session.history`, DEC-13), `events/services/event_stream.py` (the `Reader` protocol takes the
    outbox), `api/entrypoints/sse.py`, `provenance/services/activity_reads.py`; the lead's grep of
    the eight names over `rdf_persistence/` at the stage start is the list, recorded in the PR.
  - Steps: test first (a test reads `session.outbox.<name>` for each of the eight, red); `outbox`
    is the public `Outbox`, built in `__init__`, the delegates still there; each library caller
    reads `session.outbox.<name>`.
  - Keep: the behaviour of each outbox method, its exception and its logger.
  - Done when: the suite is green with both paths present.
- [x] 3.6 Move the tests' and the testkit's calls · D-9 · DEC-9 · small 0
  - Files: the tests and testkit that call a delegate (`tests/relay_helpers.py`,
    `tests/feature/test_testkit_faults.py`, `tests/perf/store/test_profile_events.py`,
    `test_pending_mark.py`, `test_session_transaction.py`), call lines only; the lead's grep of the eight
    names over `tests/` and `rdf_persistence/testkit/` at the stage start is the file list, recorded in the PR.
  - Steps: each call reads `session.outbox.<name>`; no expected value changes.
  - Done when: that grep, re-run, finds no line that calls a delegate on a `Session`.
- [x] 3.7 Drop the eight delegates · D-9 · DEC-9 · small 0 (removes about 45 lines)
  - Files: `rdf_persistence/persistence/services/session.py`,
    `tests/unit/persistence/test_session_face.py`, `tests/unit/tooling/test_module_size.py`.
  - Steps: test first (the face test expects `outbox` and not the eight, red); the delegates go.
  - Done when: `session.py` measures about 325; `CEILINGS` lowers to the measured count with the
    reason beside it (DEC-12); `make typecheck` green (it
    finds a caller a structural fake hides).
- [x] 3.8 Close the break PR · D-9 · DEC-9
  - Files: `CHANGELOG.md`, `docs/modules/ROOT/pages/howto/access.adoc`, the other pages that name a
    delegate (`howto/event-driven.adoc`, `howto/iri-policy.adoc`,
    `howto/serve-collaboration-routes.adoc`, `howto/test.adoc`, `architecture/access-control.adoc`),
    the docstrings of `messagebus.py` and `provenance.py`, `tests/audit/scenario-map.csv`.
  - Done when: the CHANGELOG *Changed* migration note lists each old call →
    `session.outbox.<name>`; `make check-docs` and `make check-all` green; PR `feat!:`.

## 4. Stage 4: `ServiceKit` (D-5, D-9). Waits: stage 3 merged. Stops at the non-breaking trim (DEC-10).

- [x] 4.1 Extend the face test of `ServiceKit` · D-7 · DEC-3 · small 20
  - Files: `tests/unit/api/test_api_faces.py`.
  - Done when: green on the unmoved code.
- [x] 4.2 Trim the delegates of `ServiceKit` · D-5 · D-1.1 · small 0 (removes about 215 lines)
  - Impact: `ServiceKit` CRITICAL (42), pre-approved (DEC-8).
  - Files: `rdf_persistence/api/entrypoints/kit.py`.
  - Steps: as the Trims paragraph, against the eight `Kit*` parts and `CallerSessions`.
  - Done when: measured about 443; the checked methods are listed.
  - Checked on the part: `receive`, `tenant_iri`, `require`, `require_principal`, `require_aggregate`, `authorise`, `authorise_related`, `require_tenant_creator`, `restore_tenant`, `lookup`, `aggregates_with`, `caller_session` (measured 515, D-22).
- [x] 4.3 Close stage 4 · D-9 · DEC-10
  - Files: `tests/unit/tooling/test_module_size.py`, `CHANGELOG.md`, `tests/audit/scenario-map.csv`.
  - Steps: `CEILINGS` keeps `kit.py` at the measured count with the reason beside it, and names
    the later EPIC that owns the group-wide break (a backlog line in `openspec/changes/README.md`).
  - Done when: as 1.5; `kit.py` is the one module listed.
