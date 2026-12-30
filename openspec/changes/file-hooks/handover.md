# Hand-over: file-hooks, paused in stage 2

Paused by the owner on 30 December 2026. Branch `feature/file-hooks`; the pause commit is "chore: pause file hooks stage 2". This is a pause, not a finished stage.

## Done
- Stage 1, tasks 1.1 to 1.5: built, reviewed and checked.
- Stage 2, tasks 2.1, 2.2, 2.5, 2.6 and 2.7: finished. Task 2.6 d) (403 for a filled slot the uploader may not write) was green without a code change for it, so there is nothing to ask.

## In progress
Tasks 2.3 and 2.4: all code and tests are written. What is missing is a run of their tests after the last edit. The gate had refused `FileHooks._check_fills` and `FileUpload._store` for complexity (rank C). The repair is in the commit: `_check_filled` is split off `_check_fills`, and `reads_bytes` replaces `has_validators`.

## Checks
- After the last edit: `make clean-code` passed; `tests/unit/api/test_file_fills.py` 29 passed. The run was then stopped for the pause.
- Before the last edit, on the same tree otherwise: `make scenario-map`, `make docs-reference`, `make check-map CHANGE=file-hooks`, `make check-docs` and `make check-freshness` passed; `test_graphql_file_fills.py` 4, `test_file_document_change.py` 11, `test_graphql_files.py` 35 and `test_graphql_file_attacks.py` 16 passed. `test_file_upload.py`, `test_file_graph_load.py`, `test_file_validators.py`, `test_upload_memory.py`, `test_api_faces.py` and `test_public_surface.py` passed in one run before that.
- Red: the only gate run of stage 2, `make lint check-quality`, failed at `clean-code`. It has not been run again since the repair, and the steps after `clean-code` have never run for this stage.
- `make check-generated` failed while nothing was committed, because it compares with the committed state. Not run since the commit.
- Not run: `make check-all`, and the review and the stage check of stage 2.

## Decided since the PLAN
No decision changed.

## Open
none

## Next
1. Run, each by itself with `uv run pytest`: `test_file_validators.py`, `test_file_upload.py`, `test_file_graph_load.py`, `test_upload_memory.py`, `test_api_faces.py` (in `tests/unit/api/`) and `tests/unit/package/test_public_surface.py`. Green: tick 2.3 and 2.4.
2. Run the gate `make lint check-quality` once.
3. Then the lead's part: the review and the stage check of stage 2, and the gates at the end of `tasks.md`.

What the lead was told before stage 1:

- No full gate is run and no stage is merged until two other jobs are in `develop`: a set of repairs from another chat, and the move of this repository to skillery 5.6.0. The coordinating chat tells the lead when both are in. The lead then merges `develop` into the stage branch before its full gate.
- One full gate on this repository at a time, `TMPDIR` under `/home/lps/.cache/agent-tmp`, at least 8 GB of memory free. `make check-all` took up to 41 minutes on a busy machine, so a limit of 30 minutes is too short.
- An independent review before every merge, and no release.
- Models: Opus for the lead, reviewers and testers; Opus or Sonnet for builders. No Fable.

## Prompt
Resume the EPIC file-hooks as its lead (`epic-delivery`), once the owner has lifted the pause. Read `AGENTS.md`, `openspec/changes/file-hooks/handover.md`, then `design.md` and `tasks.md` of that folder. Go on in the worktree of `feature/file-hooks` at step 1 of "Next".
