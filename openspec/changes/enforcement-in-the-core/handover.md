# Hand-over: enforcement-in-the-core, before stage 3

## Done

- **Stage 1** (#838, #845; released in 0.32.0 and 0.33.0) and **the critical fix** (#855, DD-20).
- **Stage 2** (this PR, `feat!: check access in the session for a caller`): tasks 0.2, 2.0a to
  2.0e, 2.1 to 2.6. A session opened for a caller checks every named read, every listing and
  lookup, and every commit below the surface (`ScopeGuard` port, `CallerGuard`, the `guard`
  keyword, `kit.caller_session` / `checked_session` / `guard`, the checked bus). Review in
  [evidence/stage-2-review.md](evidence/stage-2-review.md); fix pass DD-34 to DD-36; checker
  verdict pass. Gates: `make check-all` and `make test-containers` green.

## Decided since the PLAN

DD-1 to DD-36 (design.md, Delivery decisions). Those that bind stage 3:

- **DD-33** (owner): the lead decides as it would recommend, records each call in design.md, pushes
  and has the coordinator merge on green local gates (`make check-all`, `make check-spec` on the
  rebased head); CI is ignored for now. No releases.
- **DD-36**: an enumeration (a list plan with no `iris`, or any text lookup) needs
  `require_listing`; a plan that names its IRIs keeps those the caller may read.
- Still binding: DD-6 (a relation role never enters a read decision), DD-18 (verbs that decide on
  the user's roles check `within_ceiling`; the guard checks nothing inside trusted blocks),
  DD-31/DD-32 (cascade and system reach).

## Open

- **Stage 3 is already built** on `feat/enforcement-in-the-core-3` (worktree
  `.worktrees/enforcement-3`): 3.1 (`CallerGuard.held`, the assignee condition), 3.2
  (`require_principal(..., agent=)`, the Zitadel `act` evidence in
  [evidence/agent-token.md](evidence/agent-token.md)), 3.3 (event-stream pins), 3.4 (docs, settled
  in 3.5), plus a pin that an observer's queued command runs checked. Left for 3.5: merge this
  stage's final head, full gates, the review set, the checker, the PR
  (`feat: bound service agents and assignees by the policy`).
- **Follow-ups for the epic-end review:** the assignee test appears three times
  (`CallerGuard._assigned`, `Transitions._relations`, `held`); the follower set-up two feature step
  modules share; L1-W1 (re-parenting to launder a delete, also `fine-grained-access`); L23-S5;
  stage 1 part one's diff, DD-18's under-the-floor items, #855.
- **Owner items at the close:** the acceptance demo, the #864 decision, P-0004/P-0060
  reconciliation, 4.1 and 4.2 (nothing sent without consent), the archive.
- **Gates the task gate misses:** `make scenario-map` after a new marked test; the size ceilings
  (`test_module_size.py`, none may rise, DD-30); a new worktree needs `uv sync --all-extras` (lead)
  before its builder runs a gate. Start a long gate with the longest background limit.

## Next

Stage 3 close (3.5), then the epic close (4.x). Read first: tasks.md §3 and §4; design.md DD-33 to
DD-36; `specs/rp-access/spec.md`.

## Prompt

Act as the team lead. Close stage 3 of openspec/changes/enforcement-in-the-core from handover.md:
in `.worktrees/enforcement-3`, merge develop (after stage 2's merge), run `make check-all` and
`make test-containers`, the review set, the checker, then the PR. Then the epic close (4.x).
Builder guards word for word in every brief. Ask the coordinator for the reindex slot.
