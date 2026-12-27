# Review cost: graphql-read-write

From `session-retrospective`'s digest of the last 4 days' transcripts, 2026-12-27. Counts are lower
bounds: the digest did not recognise 10.4% of the transcript lines. `-` means not recorded.

| stage | role | lens | risk | runs | units | cost | findings | accepted | critical |
|---|---|---|---|---|---|---|---|---|---|
| 2 | checker | - | - | 1 | 534498 | 0.91 | 3 | 0 | 0 |
| 2 | reviewer | correctness | - | 1 | 674127 | 1.15 | 3 | 0 | 0 |
| 2 | reviewer | design | - | 1 | 431314 | 0.74 | 10 | 0 | 0 |
| 3 | checker | - | risk | 1 | 432764 | 0.86 | 0 | 0 | 0 |
| 3 | reviewer | correctness | risk | 1 | 358720 | 0.71 | 2 | 0 | 0 |
| 3 | reviewer | design | risk | 1 | 411297 | 0.82 | 10 | 0 | 0 |
| 3 | reviewer | security | risk | 1 | 356122 | 0.71 | 3 | 0 | 0 |
| 4 | checker | - | - | 1 | 250610 | 0.55 | 1 | 0 | 0 |
| 4 | reviewer | correctness | - | 1 | 464825 | 1.03 | 4 | 4 | 0 |
| 4 | reviewer | design | - | 1 | 374107 | 0.83 | 6 | 1 | 0 |
| 4 | reviewer | security | - | 1 | 708133 | 1.57 | 3 | 2 | 0 |
| 4 | tester | - | - | 1 | 1321970 | 2.92 | 0 | 0 | 0 |

The digest has no row for stage 1, nor for the testers of stages 1 to 3 and the cold readers. In
stages 2 and 3 its 0 under accepted and critical is unknown, not zero: the bodies of #1286 to #1288
hold the counts. It reports no recall miss and no skip miss for this change.
