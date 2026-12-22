# Decisions log: public-faces

## 2026-12-19, owner ("as you recommend")

- Appetite relabelled from SMALL to MEDIUM, as the gate reader judged (`clarity-gate.md`). The
  scope and the two stages do not change.
- DEC-9 accepted: generated consumer code imports a toolkit class from the face that exports it,
  and consumers regenerate once. It is a breaking change for consumers.
- Still open: the invariants INV-1 to INV-3 await the owner's confirmation.

## 2026-12-21, owner (delivery D-1: hand-over open line cleared)

- The hand-over's `## Open` read "No open owner question" plus a task 1.1 re-ground note, so the
  precheck held the EPIC as `open`. The owner answered: "answer public-faces: Open is none, start
  stage 1". `## Open` is now `none`; the task 1.1 re-ground note moved under `## Next`. Stage 1
  starts on the next trigger.

## Delivery decisions

- 2026-12-21 · D-2 · lead: the re-ground drift (NAMES 202, 43 importers, `pydantic_split/` package,
  `core/domain` rows) was sent to the planner as the owner chose; `design.md` and `tasks.md` were
  amended, no scope change. Undo: revert commit 34cb12726.
- 2026-12-21 · D-3 · lead: task 1.3 routes an import by export, not by module: a name the service
  face does not list (FileChange, FileCommit) imports from the root, so D-5's "api-theme class to
  api face" holds for the 21 names only. The builder also added `pydantic_split/faces.py`,
  `reroute_imports` and a `faces` layer in `.importlinter` because `generator.py` passed the
  300-line guard. Undo: revert the 1.3 commits on `feat/public-faces-1`.
- 2026-12-21 · D-4 · lead: the contract `testkit-never-imports-the-service-face` ignores the three
  root `TYPE_CHECKING`-only edges (file_commit, generated rp_api_entrypoints, file_hooks) through
  `ignore_imports` on that contract alone; import-linter reads `exclude_type_checking_imports`
  only globally, which would widen every contract. Undo: drop the three lines in `.importlinter`.
- 2026-12-22 · D-5 · lead: stage 2 runs no `make reindex-graph` and no GitNexus `impact`: the
  reindex slot is the coordinator's to grant and this run is unattended; the change adds one
  function to `kit_arguments.py` and makes one parameter optional (no symbol other code relies on
  changes shape). Undo: none needed; run `impact` on `install_service` if a reviewer asks.
- 2026-12-22 · D-6 · lead: the acceptance demo is the two examples (`make check-example`), a probe
  of the two faces, `make check-architecture` and the default-rules tests, on `87d99454d` with fake
  stores; #946's name-list box stays unticked until the archive (DEC-7). Undo: none needed.
- 2026-12-22 · D-7 · lead: `make check-map CHANGE=public-faces` fails on the scenario "the testkit
  and the api" (#1174, item 7). The close report names it and does not add the test: it is owed
  before the archive. Undo: add the marked test on the close PR.
- 2026-12-22 · D-8 · lead: the docs stage runs no cold read, review lenses or adversarial read: the
  edits are import lines and sentences of fact, checked against the code and by the local gates.
  `architecture/generation` keeps `page-checked: 2026-12-20`: only the changed passage was checked,
  not the whole page. Undo: run the reads on the merged pages and fix in a follow-up.
- 2026-12-22 · D-9 · lead: the archive PR adds the test owed by D-7 and ticks #946's name-list box
  (DEC-7), and runs no review lenses or checker: the diff is one AST test, the spec merge
  `openspec archive` writes and the spine's own records. `merge-on` is `local-gates`. Undo: run the
  review on the merged PR and fix in a follow-up.
- 2026-12-22 · D-10 · lead: RISK-1 is closed. The nightly of 2026-12-22 02:05 UTC
  (run 50950609198, on 17cbe10a5) failed "Example against its release" before `v0.42.0` was
  published (13:46 UTC); `make check-example-release` passes on the archive branch against
  `v0.42.0`. The same run also failed
  `test_the_durations_file_names_only_tests_that_exist`, which passes on this branch and is not
  this EPIC's. Undo: none needed.
