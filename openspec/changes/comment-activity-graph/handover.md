# Hand-over: comment-activity-graph, after stage 2

## Done
Stage 2, PR #1392 (merged by the merge command after this note).
Merged PRs of this EPIC: #1376 (the plan), #1390, #1392.

## Decided since the PLAN
D-11 to D-38, evidence/decisions-log.md, Delivery decisions. D-21 replaces D-19; D-35 is the owner's and widens DEC-2.

## Open
none

## Next
Stage 3, the last, tasks 3.1 to 3.12. Read first: tasks.md §3, design.md D-2, D-6 to D-9 and the worked examples, D-24 to D-38 of the decisions log.

Before the build:
- The migration follows the placement rule as amended (D-33 to D-35): task 3.5 first brings the table of design.md D-7 to it. `rp:Activity` in D-2 and D-7 is stored as `prov:Activity`; that type stays. The allow-list of what stays is `v.SESSION_FILLED_PREDICATES`; the delegation is told by its subjects, not by its predicates, as a nested value may use the same ones.
- Take the points of #1389 under "With stage 3 of the change" into the tasks that open those files (3.6, 3.8, 3.9, 3.10); no scope change.
- `architecture/modules/architecture/pages/index.adoc:622` lists the modules and lacks `outbox_queries` and `record_placement`. A change there needs a decision id line for `make check-integrity`, and the owner's reading if it is a planned or present record.
- The golden files of `tests/feature/golden/record_parity/` stay unchanged to the end of the EPIC.
- Before the pull request: `make check-map CHANGE=comment-activity-graph`, and the epic-end review set.

Wording, for every brief: no file, commit, issue or pull request says that comment activity can be seen today, or how; a finding of that kind goes to the lead only. No release before stage 3 and the close are merged and the owner says yes.
Before a full gate, check with `ps` that no other one runs on the machine. The stage also runs `make test-containers`.

## Prompt
On feature/comment-activity-graph, merged up with develop: Start on opus. Act as the team lead. Deliver stage 3 of openspec/changes/comment-activity-graph from handover.md.
