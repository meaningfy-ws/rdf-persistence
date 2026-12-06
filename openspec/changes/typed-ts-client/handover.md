# Hand-over: typed-ts-client, after stage 1

## Done

Stage 1 (the module, the dump and the type lane), PR #911, merged by the coordinator after this
note. Tasks 0.3, 1.1 to 1.6 with 1.4 split (DD-7) and two tasks added (1.4c, 1.4d). `make
check-all` green on the head rebased onto `develop` `8b17980e9` (search #904, B6 stage 2 #906,
session parts #907); review L2+L3 (9 findings, 6 fixed, 3 under the floor); checker pass.

## Decided since the PLAN

DD-5 to DD-9; the stage 1 gate findings G-1 to G-10; the stage 1 review's decisions (design.md,
Delivery decisions). DD-8 and DD-9 widened the stage: `PagePosition`, and the components rules
(rp-generation "The components follow the LinkML types", rp-service-api "The contract is
published", MODIFIED).

## Open

- Stage 2 waits for B6 stage 5 (files and dump; B6 stage 4 brings comments and assignees).
- B6 stage 3 splits `openapi.py` and carries `PagePosition` in `_page_of` (recorded in its
  hand-over); after it merges, the golden and `make typecheck-client` are re-read at task 2.0.
- Search stage 2 serves `SearchPage` (`items`, `next_offset`, not built on `PagePosition`): once
  its route is on `develop`, TC-1.4-11 types its misuse line from `paths` (DD-2) and
  `search.test.ts` joins task 2.3.
- Task 2.4 carries stage 1's W-4 and S-6 (`architecture/generation.adoc`, the `version` slot's
  description).
- `make check-map CHANGE=typed-ts-client` fails until stage 2's 7 run scenarios have tests.
- RISK-4 (B6's upload and dump bodies) stands for task 2.0.
- Follow-up outside the change: `test_test_control_shims.py::…[run_queue-args0]` compares two
  worker counts taken a moment apart and fails under load.

## Next

Stage 2, task 2.0. Read first: tasks.md § 2 and its preamble, design.md D-3, D-6, D-7, DD-2,
DD-3, DD-8, DD-9, specs/rp-typescript-client/spec.md (the run scenarios), inputs/recheck.md
(spike 2).

## Prompt

Act as the team lead. Deliver stage 2 of openspec/changes/typed-ts-client from handover.md, once
B6 stage 5 is merged on develop: start with task 2.0 in a worktree off develop.
