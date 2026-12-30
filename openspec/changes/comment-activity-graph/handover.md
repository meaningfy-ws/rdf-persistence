# Hand-over: comment-activity-graph, after stage 1

## Done
Stage 1, PR #1390 (merged by the merge command after this note).
Merged PRs of this EPIC: #1376 (the plan), #1390.

## Decided since the PLAN
D-11 to D-25, evidence/decisions-log.md, Delivery decisions. D-21 replaces D-19.

## Open
none

## Next
Stage 2, task 2.1. Read first: tasks.md §2, design.md D-1 to D-5 and D-10, D-11 to D-25 of the decisions log.

First commit of stage 2: add these to tasks.md §3 as tasks, before any build (from #1389; no scope change):
- Scenario map: rows for the four scenarios #1389 names. `tests/unit/iris/test_iris_policy.py:142-178` tests much of three of them, marked at requirement level only. Not tested: a service with such a policy refuses to start. "A tenant is deleted" has no test and design.md D-1 says none is needed: add a small one or drop the scenario.
- `howto/iri-policy.adoc:73-75`: the comment activity graph, the `/comments` ending, the refusal of a root that meets the graph; and in the upgrade text the two policies of D-24 and D-25. Task 3.8 does not list them.
- design.md D-1: the row on key queries is wrong for file keys (`key_reads.py:17`, `tenant_sweep.py:40`), and `ApplicationDatabase.refuse_objects` has no row.
- The first docstring line of `Iris.require_roots_apart`, and the regenerated Python API page: name the comment activity graph. With the how-to page.

Only when the file is open anyway: the repeated `FROM` cases of test_gated_sparql.py (task 2.10), the stray blank line in test_inv_4_restore.py. Not in this change: the activity-template part of the root check for a `Tenancy` built directly (D-22).

Wording, for every brief: no file, commit, issue or pull request says that comment activity can be seen today, or how; a finding of that kind goes to the lead only. No release before stage 3 and the close are merged and the owner says yes.
Before a full gate, check with `ps` that no other one runs on the machine. `make check-all` took about 30 minutes; the stage also runs `make test-containers`.

## Prompt
On feature/comment-activity-graph, merged up with develop: Start on opus. Act as the team lead. Deliver stage 2 of openspec/changes/comment-activity-graph from handover.md.
