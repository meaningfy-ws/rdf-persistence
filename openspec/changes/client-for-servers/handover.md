# Hand-over: client-for-servers, after the acceptance report (close, step 1)

## Done
Stages 1 and 2 merged (#1139, #1143). The acceptance report is `evidence/acceptance-report.md`
(close PR `docs: client-for-servers acceptance report`): all 29 scenarios of the three delta specs
pass on `develop` at `949370998`, `make check-map CHANGE=client-for-servers` passes. The first run
of `tests/integration/client` failed only for missing `node_modules` in a fresh worktree; after
`make client-deps web-deps` it ran green (15 passed).

## Open
none

## Next
Close, step 2, in this order (`epic-delivery`, *The close*):
1. Write `evidence/acceptance.md` quoting the standing acceptance (owner, 2026-12-20: "Merge
   whatever possible, accept all, and execute next via bot").
2. The docs stage if owed (the how-to and testing pages were written inside stages 1 and 2, so
   likely "no docs owed" in `evidence/docs-owed.md`).
3. The archive per `spec-stewardship`, including the Purpose rewrite of
   `specs/rp-typescript-client` (the runtime is "in the folder its entry names", and the fake) and
   the check of the `dev` group's `uvicorn` line (D-12).
4. The close-out: `closeout.py client-for-servers`.

Owner to-dos outside the repository, not done: tell the consumer in #983 that the multipart half is
the how-to's pass-through; the coordinator updates the ninth-wave rows W9-1 and W9-4 of
`openspec/changes/README.md`.

## Prompt
On develop: start on sonnet. Act as the team lead. Run step 2 of the close of
openspec/changes/client-for-servers from handover.md.
