# Hand-over: file-routes-per-class, stage 1 closed, stage 2 open

## Done

Stage 1 "adopt per class" (tasks 1.1 to 1.8) on `feat/file-routes-per-class-1`:

- 1.1 The class annotation `rp_max_file_bytes` and the generator check that keeps it on file classes.
- 1.2 The toy's `CatalogueFile`, a file class with its own limit; goldens refreshed.
- 1.3 `FileClasses.limit_of`: each file class bounded by its own byte limit, the setting the cap.
- 1.4 `declined_file_classes`: a consumer declines the file routes of named classes.
- 1.5 `PUT {member}` changes a file's document without its bytes; a bytes replace takes one session.
- 1.6 `lift_fixed_routes` finds the toolkit's own routes by identity.
- 1.7 Docs: the file routes class by class.
- 1.8 The close: CHANGELOG under Unreleased; rebased onto develop (a53e3a6a3); PR `feat: adopt the file routes
  class by class`.
- Review (L2+L3): no Critical. L2-1 and L2-2 promoted and fixed as TC-1.3h and TC-1.3i.
- Checker: pass on 1.1 to 1.7; three `spec` markers fixed, the missing CHANGELOG entry (W-1) added.
- Rebase onto develop:
  - #1048 (the write path): the bytes-replace order is kept; one read, then the check, then the
    write, in one tenant session.
  - #1060 (the module split): no import needed re-pointing.
  - develop's model guard refuses a `NamedTuple` in `entrypoints`: `Assembly` is now a plain class.
  - develop's guards: the shared file-route test helpers moved to `tests/unit/api/file_scene.py`
    (no test imports a test module); the shape snapshot takes `CatalogueFile`; the OpenAPI
    refusal test covers both PUTs of a file class.
- GitNexus `detect_changes`: CRITICAL, within the plan; accepted by the coordinator under P-0064.
- Gates, on develop a53e3a6a3: `make check-all` passed (unit 12996, generator 2990, feature 539,
  UI 28, typed client 14); `make test-containers` passed (478); `openspec validate --strict`
  valid; `make check-spec` 43 passed.

## Decided since the PLAN

From `tasks.md`, Delivery decisions, stage 1:

- `boundary.py` grew +2 in 1.1 (import and call): its ceiling is 389.
- `route_assembly.py` was in `CEILINGS` (303); after 1.4's move it is 271 lines and left `CEILINGS`.
- Builders work in their own worktrees without Serena (Read, Edit, ast-grep).
- 1.2's golden refresh also took `Assignable` into `served_typescript/rp_service.ts`.
- 1.4's feature file is flat: `tests/feature/declined_file_classes.feature`;
  `declined_file_classes` follows `declined_routes` in both signatures; `python-api.adoc` regenerated.
- 1.5: a bytes replace puts the new blob before the session that checks the class and writes; a
  refusal there deletes the blob through the existing failure path. An upload keeps its order.
  `kit.py`'s ceiling is 658.
- Review findings under the floor, not fixed: L2-3, L2-4, L3-1, L3-3, L3-4, L3-5.
- `Assembly` is a plain class, not a `NamedTuple` (develop's model guard).

## Open
none

## Next

Notes carried into the next item, none a blocker:

- **Todo, stage 2 or 3:** a bytes replace is bounded by the route class's `limit_of`, not the stored
  class's (L3-2). Decide which applies and test it; the spec is silent.
- **Todo, stage 3 (D-11):** the cancelled-upload delete must also cover `FileWrite.replace`, which
  puts the blob before its session and leaks it on `CancelledError`.
- `make check-map CHANGE=file-routes-per-class` lists 26 uncovered scenarios, all of stages 2 and 3.
- TC-1.1c's scenario is listed under task 2.1 in `tasks.md`, though the test already covers it.

The next item:

Stage 2 "checks and effects" (tasks 2.1 to 2.8; #980.3, .4, .5; #753), once the stage 1 PR merges.
Order: 2.1, 2.2, 2.3, (2.5 and 2.6 in parallel), 2.4, 2.7, 2.8.

- Stage start: branch `feat/file-routes-per-class-2` from `develop`; re-read D-15 and re-anchor;
  `make reindex-graph` (ask the coordinator for the slot), then GitNexus `impact` on the stage's
  public symbols (`tasks.md`, "Each stage starts"); a HIGH or CRITICAL goes to the owner.
- First briefs: 2.1 (the two tags, a *manifest input*: its builder works in its own worktree and
  runs `make generate` there), then 2.2 (the extension table).
- 2.5 is also a manifest input (the model).

## Prompt

Act as the team lead. With stage 1 of openspec/changes/file-routes-per-class merged, create the
worktree .worktrees/file-routes-per-class-2 on branch feat/file-routes-per-class-2 off develop and
deliver stage 2 (tasks 2.1 to 2.8), from handover.md and tasks.md.
