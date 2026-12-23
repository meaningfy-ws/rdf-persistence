# Review cost: oversized-modules

From `session-retrospective`'s digest of the last 4 days' transcripts, 2026-12-23. Counts are
lower bounds. Only the runs with result lines are measured; `-` means no usage was recorded.

| stage | role | lens | risk | runs | units | cost | findings | accepted | critical |
|---|---|---|---|---|---|---|---|---|---|
| 1 | reviewer | correctness | - | 1 | - | - | 3 | 0 | 0 |
| 1 | reviewer | design | - | 1 | - | - | 1 | 0 | 0 |
| 1 | checker | - | - | 1 | - | - | 0 | 0 | 0 |
| 2 | reviewer | correctness | - | 1 | 113114 | 0.15 | 2 | 0 | 0 |
| 2 | reviewer | design | - | 1 | 113114 | 0.15 | 0 | 0 | 0 |
| 2 | checker | - | - | 1 | 236711 | 0.32 | 0 | 0 | 0 |
| 3 | reviewer | correctness | - | 2 | 207603 | 0.28 | 4 | 0 | 0 |
| 3 | reviewer | design | - | 2 | 207603 | 0.28 | 1 | 0 | 0 |
| 3 | checker | - | - | 2 | 225580 | 0.31 | 0 | 0 | 0 |
| 4 | reviewer | correctness | risk | 1 | 206048 | 0.29 | 1 | 0 | 0 |
| 4 | reviewer | design | risk | 1 | 170440 | 0.24 | 1 | 0 | 0 |
| 4 | checker | - | risk | 1 | 182042 | 0.26 | 0 | 0 | 0 |

The report printed two `RECALL MISS` lines for stage 1. They are not this EPIC's: `rounds.tsv`
shows they come from a `second-store-1` session whose mark line named `oversized-modules`. Those
rows are left out above. No `SKIP MISS` line.
