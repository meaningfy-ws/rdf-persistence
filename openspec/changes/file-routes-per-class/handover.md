# Hand-over: file-routes-per-class, stage 2 closed, stage 3 open

## Done

Stage 2 "checks and effects" (tasks 2.1 to 2.8) on `feat/file-routes-per-class-2`, PR #1096
(merged by the merge command after this note). Stage 1 was PR #1067.

- 2.1 The tags `rp_media_type_from_extension` and `rp_load_as_graph`, the generator checks.
- 2.2 The extension table: `media_type_of`, `takes_extension`.
- 2.3 `file_validators` (`FileValidator`, `FileHooks`), run before the blob is put.
- 2.4 The graph load: `rp_load_as_graph` classes load their bytes as the aggregate's graph on
  upload and on a bytes replace (415 on an unsupported type, 422 on bytes that do not parse).
- 2.5 `after_commit` (`FileCommit`, `FileChange`, `AfterCommit`).
- 2.6 The reader's `file_content` for aggregate validators, delete validators and write
  transformers (`file_reads.py`; the session gained `database`).
- 2.7 Docs: four how-to pages. 2.8 CHANGELOG.
- Review (L2+L3) and the adversarial tester: no Critical. Checker: three of five met; the two
  unmet (the PR body's result lines, one docs sentence on the 422 path) were fixed.
- Develop moved during the stage (split-the-themes #1094, generator-layers #1095); the branch took
  a merge of it, and the 2.1 checks moved with the generator's new layout.
- Gates on `33deca2d9`, with develop merged: `make check-all` passed.
  `make test-containers` not run: only generated adapter files changed.
  `make check-map CHANGE=file-routes-per-class`: 11 uncovered scenarios, all of stage 3.

## Decided since the PLAN

Under `## Delivery decisions` of `tasks.md` (stage 2, two entries): one builder for 2.1 to 2.7 in
the stage worktree; the golden refresh; the three gate runs; the review floor with its todos.

## Open
none

## Next

Stage 3 "bounded and hardened", task 3.1 (the streaming port), then 3.2 to 3.8 (#947, #948, Q-3).
Read first: `tasks.md` § 3 and "Todos from stage 2" and "Todos from stage 1", the stage's decisions
in `design.md`, the specs `rp-file-store` (streaming, memory, cancelled upload) and
`rp-service-api` (in-process write).

Todos carried into stage 3, none a blocker (all in `tasks.md`):

- The class limit in `file_content` when the stored class or `byte_size` is unknown (fail open).
- The loaded graph left for the sweep after a refused replace; extend TC-2.4e.
- The upload check order (format before validators), a sync validator on the event loop, a shared
  mutable `FileCommit`.
- Untested `file_content` branches; two wrong `spec` markers in `test_after_commit.py`.
- From stage 1: the limit of a bytes replace; the cancelled-upload delete must cover
  `FileWrite.replace`.
- The edited generator or library modules are manifest inputs: a builder of such a task runs
  `make generate` in the worktree it works in alone. Run the lead's gates with
  `QUIET_GATE_TIMEOUT=6600` on a loaded machine.

## Prompt

Act as the team lead. With stage 2 of openspec/changes/file-routes-per-class merged, create the
worktree .worktrees/file-routes-per-class-3 on branch feat/file-routes-per-class-3 off develop and
deliver stage 3 (tasks 3.1 to 3.8), from handover.md and tasks.md.
