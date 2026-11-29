# Hand-over: generic-api-collection-routes, after stage 2

## Done
Stage 1 (#494, #486, #488), PR #513. Stage 2 (#487), PR #520 (merged after this note), rebased on
#511 and #512. The change is complete; next are the archive and the spec sync (a docs PR), then
closing the issues.

## Decided since the PLAN
D-1 to D-17 and both challenge records (design.md, `## Delivery decisions`), for the developer's
validation.

## Open
- The review floor of both stages and the checkers' cold-reader notes: #516.
- DEC-12's trigger (an in-use guard that sees a batch's pending writes): #515.
- Acceptance: offered to the developer with the final summary (`evidence/acceptance.md`).
- The consumer change `v2-03-collection-management` has no issue (only its shaping PR #166 in
  mapping-workbench-v2): it learns what shipped from this change and the release notes.

## Next
Archive: `openspec archive generic-api-collection-routes --yes`, row 25 of
`openspec/changes/README.md` to delivered, on a docs branch with its own PR.

## Prompt
Act as the team lead. Close openspec/changes/generic-api-collection-routes from handover.md:
archive and sync the specs, set row 25 delivered, close #494, #486, #488 (#513) and #487 (#520).
