# Hand-over: client-for-servers, after stage 2 (the last build stage)

## Done
Stage 2 (tasks 2.1 to 2.4), PR #1143 (merged by the merge command after this note): the generated
typed fake `rp_client_fake.ts`, the testkit's loopback launcher (`serve_on_loopback`, `Loopback`,
`LoopbackError`; `uvicorn` in the `testkit` extra), the how-to section "Test against the API's own
types". Merged PRs of this EPIC: #1139, #1143. Every build box of `tasks.md` is ticked.
Gates on the head commit named in the PR body: `make check-all` and `make test-containers` green,
run locally (CI is advisory). Develop moved twice while the gates ran (both times a `CHANGELOG.md`
conflict, kept both entries), so the gates ran again each time (D-15, D-17, D-18). Review
(correctness and design) found no Critical; the stage check passed.
Under the floor, not fixed (D-14 in `evidence/decisions-log.md`): fake tests miss "most literals
wins", re-answer, URI-decoding, query-ignored and problem+json cases; no misuse case for a method
the path lacks; `decodeURIComponent` can throw before a call is recorded; `Loopback.app` is `Any`
(D-7 said generic); the success path does not close the listening socket explicitly.

## Decided since the PLAN
D-1 to D-18 (evidence/decisions-log.md, Delivery decisions). D-16: `Loopback` is a plain read-only
class, not a dataclass (the model guard refuses a hand-written one). D-17: the loopback join waits
at least 10 s, as the old fixture did.

## Open
none

## Next
Close of client-for-servers, in a fresh session, in this order (`epic-delivery`, *The close*, and
`tasks.md`): the acceptance report (`evidence/acceptance-report.md`, close PR
`docs: client-for-servers acceptance report`, never merged by the lead until the owner answers
`accept client-for-servers`); then the docs stage if owed (the how-to and testing pages were
written inside stages 1 and 2, so likely "no docs owed" in `evidence/docs-owed.md`); the archive
per `spec-stewardship`, which also rewrites the Purpose of `specs/rp-typescript-client` (the
runtime is "in the folder its entry names", and the fake) and checks the `dev` group's `uvicorn`
line (D-12); the close-out (`closeout.py client-for-servers`). Owner to-dos outside the
repository: tell the consumer in #983 that the multipart half is the how-to's pass-through; the
coordinator updates the ninth-wave rows W9-1 and W9-4 of `openspec/changes/README.md`.

## Prompt
On develop: start on sonnet. Act as the team lead. Run the close of openspec/changes/client-for-servers
from handover.md: the acceptance report first.
