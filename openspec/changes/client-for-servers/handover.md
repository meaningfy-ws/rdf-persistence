# Hand-over: client-for-servers, after stage 1

## Done
Stage 1 (tasks 1.1 to 1.6), PR #1139 (merged by the merge command after this note). The red
workflow tests on develop were fixed first in PR #1135, outside this EPIC.
Merged PRs of this EPIC: #1139.
Review (correctness and design, no Critical) and the stage check passed. Four Warnings are under
the floor, not fixed, for a later look: (1) `steps/writes.py` `_service_path` uses
`os.path.relpath`, so a Windows run would write `\` in the imports (D-3 says POSIX); (2)
`config.py` `_refuse_client_folder` lets control characters through, which the `typescript` pattern
refuses; (3) no test for the client folder inside, or around, the TypeScript folder, and
`rp_react/` is compared as text, never compiled; (4) `networkErrorsAs` turns a `TypeError` abort
reason into `ApiError` 503. Still to do from `tasks.md` "Open issues": tell the consumer in #983
that the multipart half is the how-to's pass-through.

## Decided since the PLAN
D-1 to D-8 (evidence/decisions-log.md, Delivery decisions).

## Open
none

## Next
Stage 2, task 2.1 onward (2.1 and 2.2 on disjoint files, then 2.3 docs, 2.4 close with
`make test-containers`). Read first: tasks.md §2, design.md D-6 and D-7, specs/rp-typescript-client
(the fake) and specs/rp-testkit. The template and the TypeScript staging now live in
`steps/writes.py` and `extensions/typescript/files.py` (decision D-2).

## Prompt
On branch feat/client-for-servers-2 (off develop): start on sonnet. Act as the team lead. Deliver
stage 2 of openspec/changes/client-for-servers from handover.md.
