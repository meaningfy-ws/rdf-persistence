# Review cost: themes-follow-features

From `session-retrospective`'s digest of the last 4 days' transcripts, 2026-12-25. Counts are lower
bounds; `-` means not recorded.

| stage | role | lens | risk | runs | units | cost | findings | accepted | critical |
|---|---|---|---|---|---|---|---|---|---|
| 1 | reviewer | design | - | 1 | - | - | 2 | 0 | 0 |
| 1 | tester | - | - | 1 | - | - | 3 | 0 | 0 |
| 2 | reviewer | correctness | - | 1 | - | - | 5 | 0 | 0 |
| 2 | reviewer | design | - | 1 | - | - | 1 | 0 | 0 |
| 3 | reviewer | correctness | - | 1 | 319563 | 0.42 | 3 | 1 | 1 |
| 3 | reviewer | design | - | 1 | 243738 | 0.32 | 2 | 0 | 0 |
| 3 | checker | - | - | 1 | 156806 | 0.21 | 2 | 1 | 1 |

The digest missed four runs whose result lines are in the pull request bodies:

| stage | role | lens | findings | accepted | critical | source |
|---|---|---|---|---|---|---|
| 1 | reviewer | correctness | 4 | 1 | 1 | #1233 |
| 1 | checker | - | 1 | 1 | - | #1233 |
| 2 | tester | - | 2 | 2 | - | #1238 |
| 2 | checker | - | 4 | 2 | - | #1238 |

No `RECALL MISS` or `SKIP MISS` line names this EPIC.
