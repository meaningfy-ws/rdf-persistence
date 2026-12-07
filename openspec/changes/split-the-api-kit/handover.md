# Hand-over: split-the-api-kit, stage 5 built, before its PR

## Done

Stage 5, tasks 5.1 to 5.5 and 5.7 to 5.9 (#788, #888, #759 folded in, DD-23), on branch
`refactor/split-the-api-kit-5`, not yet pushed, in the worktree `.worktrees/split-the-api-kit-5`,
based on develop `031cae35b`. The epic's full review set ran (L1, L2, L3, L4+L5): no Critical as
filed; F1 to F7 re-labelled Critical and fixed in one pass, the rest under the floor with todos.
The checker failed two items and the cold reader got stuck once; the owner had both fixed (DD-27).
First `make check-all` on `7524b0862`: 12 of 12,291 unit tests failed (6 stale pins of the stage,
fixed; 3 on a full root disk, passing alone); `make test-containers`: 435 passed, 9 e2e errored on
the environment (identity provider's database starting up). Each builder's
`make lint check-quality` exited 0 after its task.

Result lines for the PR body (`accepted` from design.md "Stage 5 review"):

- `result: stage=5 role=reviewer lens=L1 findings=7 accepted=1`
- `result: stage=5 role=reviewer lens=L2 findings=7 accepted=4`
- `result: stage=5 role=reviewer lens=L3 findings=3 accepted=0`
- `result: stage=5 role=reviewer lens=L4+L5 findings=11 accepted=2`
- `result: stage=5 role=checker verdict=fail findings=2 accepted=2` (both fixed, DD-27)
- `tester: no, DD-23 (the TC tables enumerate the error matrix; L1 reads every route)`

## Decided since the PLAN

DD-23 to DD-27 and "Stage 5 review" (design.md, Delivery decisions). DD-26: the owner lowered
`max_file_bytes`'s default to 32 MiB (an upload holds about 8.5 times the file while parsed).

## Open

- **Before the PR (task 5.6, the lead):** rebase onto develop once B11 stage 1 (react-layer) and
  #939 (#909) are merged (the coordinator sends their merge commits; P-0050); on a conflict in a
  `rp-manifest.json`, delete the conflicted manifests and run `make generate` (no
  `git checkout --ours`); the scenario map by `make scenario-map`; CHANGELOG lines stay under
  `## [Unreleased]`. Then `make check-map CHANGE=split-the-api-kit`, the second full pass
  (`make check-all`, `make test-containers`, the T3 run), ask the coordinator for the reindex slot
  for `make reindex-graph` and run GitNexus `detect_changes`, push, open the PR
  `feat: serve file content and tenant dump and restore over REST` (text to the owner, number to
  the coordinator), tick 5.6, rewrite this note as the archive hand-over (last commit), then
  watch-and-merge under the owner's standing consent.
- **For B7 stage 2b, task 2.6:** stage 5 moved none of the listing or cursor code (checker,
  confirmed at `30f62182c`): the listing route is `aggregate_routes.add_aggregate_routes`'s
  `listing` → `DocumentApi.listing` (`api/entrypoints/document_api.py` ≈ 100); its summary branch
  is `catalogue_routes.summary_listing` (≈ 106), which alone calls `persistence/services/cursor.py`
  `next_cursor`; the cursor is parsed by `persistence/services/list_parameters.py` `_cursor`.
- After merge: task 6.1 (the consumer trace, through the owner), then the epic's archive
  (`spec-stewardship`; `make check-map CHANGE=split-the-api-kit`; `openspec validate --strict`).
- Carried: the flaky `test_test_control_shims.py::…[run_queue-args0]` (the owner decides a
  quarantine); `data-flows.adoc` and `access.adoc` were checked in the parts this stage changed
  only (`:page-checked:` not moved).

## Next

Task 5.6 (close stage 5), from "Before the PR" above. Read first: tasks.md § 5 and "Open issues",
design.md DD-23 to DD-27 and "Stage 5 review".

## Prompt

Act as the team lead. Finish stage 5 of openspec/changes/split-the-api-kit from handover.md: task
5.6, starting with the rebase onto develop.
