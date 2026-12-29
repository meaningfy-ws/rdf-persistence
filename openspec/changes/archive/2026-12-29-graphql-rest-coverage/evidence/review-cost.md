# Review cost: graphql-rest-coverage

From `session-retrospective`'s digest of the last 4 days' transcripts, 2026-12-29. Counts are lower
bounds: the digest did not recognise 10.8% of the transcript lines. `-` means not recorded; no run of
this change has a recorded size or cost.

| stage | role | lens | risk | runs | units | cost | findings | accepted | critical |
|---|---|---|---|---|---|---|---|---|---|
| 1 | checker | - | risk | 1 | - | - | 3 | 1 | 1 |
| 1 | reviewer | correctness | risk | 1 | - | - | 1 | 0 | 0 |
| 1 | reviewer | design | risk | 1 | - | - | 5 | 0 | 0 |
| 1 | reviewer | security | risk | 1 | - | - | 0 | 0 | 0 |
| 1 | tester | - | risk | 1 | - | - | 1 | 1 | 1 |
| 2 | reviewer | correctness | risk | 1 | - | - | 1 | 1 | 0 |
| 2 | reviewer | design | risk | 1 | - | - | 8 | 0 | 0 |
| 2 | reviewer | security | risk | 1 | - | - | 1 | 0 | 0 |
| 3 | checker | - | - | 2 | - | - | 4 | 4 | 4 |
| 3 | reviewer | correctness | - | 1 | - | - | 2 | 0 | 0 |
| 3 | reviewer | design | - | 1 | - | - | 5 | 0 | 0 |
| 3 | reviewer | security | - | 1 | - | - | 1 | 1 | 1 |
| 4 | checker | - | risk | 1 | - | - | 1 | 1 | 1 |
| 4 | reviewer | correctness | risk | 1 | - | - | 4 | 2 | 0 |
| 4 | reviewer | design | risk | 1 | - | - | 5 | 1 | 0 |
| 4 | reviewer | security | risk | 1 | - | - | 1 | 1 | 0 |
| 5 | checker | - | - | 1 | - | - | 1 | 1 | 1 |
| 5 | reviewer | correctness | - | 1 | - | - | 2 | 2 | 0 |
| 5 | reviewer | design | - | 1 | - | - | 6 | 0 | 0 |
| 5 | reviewer | security | - | 1 | - | - | 3 | 0 | 0 |
| 5 | tester | - | - | 1 | - | - | 4 | 3 | 3 |

The digest has no row for the checker of stage 2, the testers of stages 2 to 4 and the cold readers:
unknown, not zero. It reports no recall miss and no skip miss for this change.
