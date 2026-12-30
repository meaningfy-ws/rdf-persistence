# Review cost: comment-activity-graph

From `session-retrospective`'s digest of the last 4 days' transcripts, 2026-12-30. Counts are lower
bounds: the digest did not recognise 10.9% of the transcript lines. `-` means not recorded; no run of
this change has a recorded size or cost.

| stage | role | lens | risk | runs | units | cost | findings | accepted | critical |
|---|---|---|---|---|---|---|---|---|---|
| 1 | checker | - | - | 2 | - | - | 4 | 3 | 3 |
| 1 | reviewer | correctness | - | 1 | - | - | 5 | 1 | 1 |
| 1 | reviewer | design | - | 1 | - | - | 2 | 0 | 0 |
| 1 | tester | - | - | 1 | - | - | 1 | 1 | 1 |
| 2 | reviewer | correctness | risk | 1 | - | - | 5 | 2 | 2 |
| 2 | reviewer | design | risk | 1 | - | - | 4 | 1 | 1 |
| 2 | reviewer | security | risk | 1 | - | - | 2 | 1 | 1 |
| 2 | tester | - | risk | 1 | - | - | 4 | 4 | 4 |
| 3 | checker | - | risk | 1 | - | - | 5 | 3 | 3 |
| 3 | late | security | risk | 1 | - | - | 1 | 1 | 1 |
| 3 | reviewer | correctness | risk | 1 | - | - | 4 | 4 | 0 |
| 3 | reviewer | design | risk | 1 | - | - | 4 | 3 | 0 |
| 3 | reviewer | security | risk | 1 | - | - | 3 | 3 | 0 |
| 3 | tester | - | risk | 1 | - | - | 3 | 2 | 2 |
| docs | checker | - | - | 2 | - | - | 12 | 11 | 11 |

The `critical` column is the digest's own count and reads high: for the `docs` row the decisions log
has one Critical (D-64). Recall: correctness 3 of 3, design 1 of 1, security 1 of 2. The digest
reports no recall miss and no skip miss for this change.
