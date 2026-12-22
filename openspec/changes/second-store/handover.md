# Hand-over: second-store, after stage 1

## Done
Stage 1 (the spike, tasks 1.1 and 1.2), PR #1200, draft, **not merged**. Task 1.3 is open.
Merged PRs of this EPIC: none.

## Decided since the PLAN
D-10 to D-13 (evidence/decisions-log.md, Delivery decisions).

## Open
Go or stop (task 1.3). GraphDB 10.8.14 fails S-6 and S-7 (evidence/spike.md), and task 1.2 stops
the EPIC on either. Answer `answer second-store: a`, `b` or `c`.

- **a (recommended): go on GraphDB, after two plan changes.** S-6: the service writes
  `BIND (CONCAT(STRUUID(), SUBSTR(STR(?rp_graph), 1, 0)) AS ?rp_new)`; it gave distinct tokens on
  both stores (the test suite was not run with it). This is OQ-4: a service query changes, no
  behaviour does. S-7: the adapter times the request itself and refuses an answer that took the
  timeout or longer; **not built or tested**, so a short re-spike of S-7 comes first.
- **b: drop GraphDB and spike Oxigraph** (DEC-5's alternative).
- **c: park the EPIC.**

Read before choosing a (spike.md, S-8): GraphDB Free is for non-production use only, so a consumer
needs a paid licence in production; only the 10.x line runs without registration, and its
maintenance is not established; the licence takes effect on first use, which the spike's runs
already were; the online licence text lets Ontotext compile usage statistics on Free users.

## Next
Stage 1, task 1.3; on a go, stage 2, task 2.1. Read first: evidence/spike.md, tasks.md §1 and §2.
Kept until the answer: the probe scripts in `.worktrees/second-store-spike/temp/` and the local
image `ontotext/graphdb:10.8.14`.

## Prompt
On feature/second-store: start on sonnet. Act as the team lead. Record the owner's answer to the
Open question of openspec/changes/second-store/handover.md (task 1.3), then do what it says.
