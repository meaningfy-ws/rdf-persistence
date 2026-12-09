# Hand-over: split-the-themes, after stage 1

## Done

- **Stage 1, the testkit** (tasks 1.1 to 1.4, branch `refactor/split-the-themes-1`, one PR):
  the face test (`tests/unit/testkit/test_testkit_faces.py`, helper `tests/face_helpers.py`);
  `testkit/fakes.py` split into a face and five parts; `run_queue`, `selection_data`,
  `changed_tests` in `test-control/rdf_persistence_test_control/` split into faces and six parts.
  Contracts `testkit-fakes-parts`, `test-control-parts`. CHANGELOG *Unreleased* lists every moved
  deep path.
- **Gates:** `make check-all` green twice (before and after the fix pass: 2875 passed, coverage
  97.47%); `make check-spec` and `make check-map` green on the branch rebased over 0.34.0;
  GitNexus `detect_changes` low, no affected flow. Review L2+L3 `critical=0 warning=3 note=4`
  (the three Warnings fixed, DD-3); checker `met=11 unmet=0`.

## Decided since the PLAN

DD-1 to DD-3 (design.md, Delivery decisions). What binds later stages:

- **`tests/face_helpers.py`** is every stage's face helper; `face_of` records a class's public
  members over its MRO (DD-3). Stage 2's face test imports it.
- **D-1.5 in practice:** every private name a sibling imports became public (DD-1, DD-2), but the
  names a test patches or `HAND_WRITTEN` lists. Brief it explicitly; the 1.2 builder missed two.
- **A quality-gate deviation** (DD-2): xenon's average per module can force a helper to stay on a
  face; record it as DD-2 did.
- **CHANGELOG after a release:** a rebase over a release can leave *Unreleased* entries inside
  the released section; check the heading after every rebase (it happened here with 0.34.0).

## Open

- **Todos in tasks.md under 1.4:** B4's `test_session_face.py` onto `face_helpers.py`; the two
  `seed_commit` functions with one name.
- **Under the floor** (DD-3): N1 (no test yet for "a face does not list a moved name": stage 2
  onwards), N2, N3, N4 (old deep paths still resolving through a face).
- **The full review** (P-0005: L1, L2, L3 as passes, L4 and L5 as one) is owed at the end of the
  epic or of a series of stages, not after each stage.

## Next

Re-checked on `43228c953` (2026-12-09): B4, B5, B6 and B10 have merged; stage 4a waits for B14
stage 2 (delivered on its branch, no PR yet); stage 3 waits for the refactors #914, #920 to #924 (owner, 2026-12-09); the
`access.py` and `discussion.py` rows are re-drawn at their stage's start (tasks.md § Open issues).
A stage starts from this note: confirm its waits merged, ask the coordinator
(rdf-persistence-6c) for the reindex slot, `make reindex-graph`, re-read its D row (D-14), then
brief.
