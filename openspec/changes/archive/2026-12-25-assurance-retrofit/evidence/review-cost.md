# Review cost: assurance-retrofit

From `session-retrospective`'s digest of the last 4 days' transcripts, 2026-12-25. Counts are lower
bounds; `-` means not recorded.

| stage | role | lens | risk | runs | units | cost | findings | accepted | critical |
|---|---|---|---|---|---|---|---|---|---|
| 3 | reviewer | correctness | - | 1 | 147899 | 0.20 | 2 | 0 | 0 |
| 3 | reviewer | design | - | 1 | 117467 | 0.16 | 1 | 0 | 0 |
| 3 | reviewer | security | - | 1 | 105286 | 0.15 | 1 | 0 | 0 |
| 3 | tester | - | - | 1 | 378355 | 0.52 | 0 | 0 | 0 |
| 3 | checker | - | - | 1 | 97921 | 0.14 | 1 | 1 | 1 |
| 4 | reviewer | correctness | - | 1 | - | - | 6 | 1 | 1 |
| 4 | reviewer | design | - | 1 | - | - | 0 | 0 | 0 |
| 4 | tester | - | - | 1 | - | - | 9 | 1 | 1 |
| 4 | checker | - | - | 1 | - | - | 1 | 1 | 1 |
| 5 | reviewer | correctness | - | 1 | 422298 | 0.54 | 4 | 0 | 0 |
| 5 | reviewer | design | - | 1 | 260758 | 0.34 | 2 | 0 | 0 |
| 5 | reviewer | security | - | 1 | 319390 | 0.41 | 3 | 0 | 0 |
| 5 | checker | - | - | 2 | 383218 | 0.49 | 4 | 0 | 0 |

Stages 3 and 5 ran the deep review on a recorded risk (D-7, D-14); the digest carries no risk flag
for them. The reviewer's and the tester's accepted finding of stage 4 is one defect (D-11).

The digest has no row for stage 1 (review skipped as a small stage, D-1) and stage 2 (D-5 and D-6
give its review and tester findings: three minor each, none accepted). The docs stage had no review
run (D-24).
