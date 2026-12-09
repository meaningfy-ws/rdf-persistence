# Hand-over: collaboration-for-clients, after stage 1

## Done
Stage 1 (assignees), PR #1038: take and drop in one request (`{member}/assignees/self`), the
assignable list (`{t}/rp-assignable`), display names through the identity port. Closes #976.

## Decided since the PLAN
DD-1 to DD-13 (design.md, Delivery decisions). For stage 2: DD-1 (no symbol of D-1 to D-6 moved;
#977's condition met, so `audience_roles` reads `roles_at` at tenant and aggregate level), DD-2
(E18 stays 403), DD-3 (builders without Serena, one worktree each), DD-8 F-1/F-2 (`named_principals`
answers `{}` for any identity failure: the thread page's `authors` relies on it).

## Open
- Follow-ups F-U1 to F-U8 (tasks.md, Follow-ups), none blocking stage 2.
- The later fix session #1021, #1014, #1010 waits for this stage's merge; F-U5 belongs with #1014.
- DD-13: `make test-containers` is red on develop, not by this stage: the rules fixtures of
  `tests/integration/store/test_collaboration.py` and `test_referenced_removal.py` append a tenant
  `reviewer` that the toy roles file defines since 9a18fc792 (InvalidRoleDefinition, 41 errors).
  Stage 2 runs that lane; it needs the fixture fix first or reads the lane's red as known.

## Next
Stage 2 (threads), task 2.1. Read first: tasks.md § 2 and its "Each stage starts" paragraph,
design.md D-3, D-5, D-6, D-7, Error matrix E14 to E21, DD-1 and DD-2; specs/rp-discussion,
specs/rp-service-api (the thread requirements). `served_class_of` is still in `mcp_calls.py`
(DD-1): task 2.3 moves it.

## Prompt
Act as the Meaningfy lead (team-lead, epic-delivery). Deliver stage 2 (threads) of
openspec/changes/collaboration-for-clients in rdf-persistence from its handover.md: worktree
.worktrees/collaboration-for-clients-2, branch feat/collaboration-for-clients-2 off develop.
