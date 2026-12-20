# Review cost: mcp-surface

From `session-retrospective`'s `epic_report.py` over the sessions of the last 20 days, run
2026-12-20. Counts and estimated cost only, never text. Cost is an estimate (weighted tokens);
stage 3 has no cost: its transcripts carried no usage when read.

| Stage | Role | Lens | Runs | Units | Cost (USD) | Findings | Accepted | Critical |
|---|---|---|---|---|---|---|---|---|
| 1 | checker | - | 1 | 152912 | 0.31 | 0 | 0 | 0 |
| 1 | reviewer | correctness | 1 | 171231 | 0.35 | 9 | 0 | 0 |
| 1 | reviewer | design | 1 | 171231 | 0.35 | 0 | 0 | 0 |
| 1 | reviewer | security | 1 | 240272 | 0.49 | 3 | 0 | 0 |
| 2 | checker | - | 1 | 117273 | 0.26 | 0 | 0 | 0 |
| 2 | reviewer | correctness | 1 | 131326 | 0.29 | 7 | 2 | 2 |
| 2 | reviewer | design | 1 | 131326 | 0.29 | 0 | 0 | 0 |
| 2 | reviewer | security | 1 | 161853 | 0.36 | 2 | 0 | 0 |
| 3 | reviewer | correctness | 1 | - | - | 7 | 1 | 1 |
| 3 | reviewer | design | 1 | - | - | 9 | 0 | 0 |
| 3 | tester | - | 1 | - | - | 2 | 1 | 1 |

Epic total: 11 runs, 1277425 units, about 2.72 USD, 39 findings, 4 accepted, 4 Critical.
Signals: recall for `correctness` 1.00 (3/3); no `RECALL MISS` and no `SKIP MISS` line for this epic.
The rows differ in places from the DD lists (the script counts result lines, the design counts
reviewer runs); the design is the record of what was decided.
