# Hand-over: graphql-rest-coverage, after the acceptance

## Done
The acceptance, `evidence/acceptance.md`, on the owner's standing words of 2026-12-20; the owner has not answered the report, `evidence/acceptance-report.md`. The documentation step is decided in `evidence/docs-owed.md`: one page, `docs/modules/ROOT/pages/howto/graphql.adoc`, eight points.
Merged PRs of this EPIC: #1301 (plan), #1307 (start), #1323, #1345, #1357, #1365, #1367 (stages 1 to 5), #1368 (acceptance report). All five build stages are in `develop`.

## Decided since the PLAN
D-19 to D-117 (evidence/decisions-log.md, Delivery decisions). Follow-up issue #1324 holds the findings under the floor, those of the demo included.

## Open
none

## Next
The documentation step, one step per session: the eight points of `evidence/docs-owed.md`, by `technical-writing`, with a cold reader on the changed sections (`evidence/cold-read.md`); then tick the points in #1324. After it, each in its own session: the archive of task 5.6 by `spec-stewardship` (with `make records-flip` for the planned rows of ADR-021), and the close-out. A `reject graphql-rest-coverage: …` of the owner still goes first.
For the session that archives: the requirement on the JSON-LD context in `specs/rp-graphql-surface/spec.md` does not say, as the page and D-15 do, that a client's alias inside the object is outside the promise; add "and an answer without aliases" to its last sentence but one.
After the archive, items of the lead's bot start work that waits for this EPIC, on the owner's decisions of 2026-12-28 and 2026-12-29. They are no part of the close, and neither is a release.
The worktree `.worktrees/graphql-rest-coverage` was removed after the merge: a new one needs `make install`, `make quality-tools` and `make quality-fetch`, and a gate a TMPDIR on /home.

## Prompt
On develop: start on opus (guardrails §5). Act as the roadmap lead. Take the next step of the close of openspec/changes/graphql-rest-coverage, the documentation step, from handover.md.
