# Hand-over: mcp-surface, after stage 3

## Done
Stage 3 (tasks 3.1 to 3.5), the last build stage, PR #1099 (merged by the merge command after this
note): the agent in the activity (`Activity.service_agent`, the PROV delegation, `ScopeGuard.agent`),
the write group (`create_aggregate`, `replace_aggregate`, `move_aggregate`), the delete group
(`delete_aggregate`), the how-to's write part (`howto/mcp.adoc`), `access-control.adoc` and the
manual feature `tests/manual/mcp_client.feature`.
Merged PRs of this EPIC: #965 (stage 1), #993 (stage 2), #1098 (task 3.1, into the stage branch),
#1099 (stage 3).

## Decided since the PLAN
DD-1 to DD-9 (design.md, Delivery decisions). New in stage 3: DD-8 (the impact of the agent in the
activity: `ScopeGuard` and `CallerGuard` CRITICAL by import fan-out, the edit additive) and DD-9
(the epic-end review: F3-1 fixed, the floor list; `openspec validate --strict` fails only on the
planning-time length warnings of the spec text).

## Open
none

## Next
The close of the EPIC (no build stage is left): the acceptance report, then on the owner's
`accept mcp-surface` the docs stage, the archive and the close-out. Read first: tasks.md § 4
(4.1 the notice to the first consumer's owner, nothing sent without consent; 4.2 the manual feature
against a deployment with the identity provider), design.md DD-5, DD-7 and DD-9 floor lists (the
close reads them again), `evidence/`. Notes carried into the close, none a blocker:

- The floor lists of DD-5, DD-7 and DD-9 hold every finding not fixed; the largest are the
  `mcp_writes` paths that re-state `DocumentApi`'s create, replace and remove (DD-9, design W2) and
  the stale `require_ceiling` name in tasks.md (DD-1: it is `within_ceiling`).
- `make test-containers` was not run in stage 3 (no adapter changed).
- `tests/manual/mcp_client.feature`'s `history` step assumes the activity can be read.
- The how-to and `access-control.adoc` were checked for the names the stage touched; a whole-page
  check of `access-control.adoc` is owed at the docs stage.

## Prompt
Act as the team lead. Close the EPIC mcp-surface from openspec/changes/mcp-surface/handover.md: write the acceptance report.
