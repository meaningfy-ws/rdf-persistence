# Review cost: gated-sparql-graphql

From `session-retrospective`'s digest of the last 4 days' transcripts, 2026-12-22. Counts are
lower bounds: the digest warned of 11.3% unknown transcript records. A `-` cost is a run known
from its result line only; a `-` stage is a run that named none.

| stage | role | lens | runs | units | cost | findings | accepted | critical |
|---|---|---|---|---|---|---|---|---|
| - | reviewer | correctness | 1 | 67867 | 0.09 | 3 | 0 | 0 |
| - | reviewer | design | 1 | 67867 | 0.09 | 0 | 0 | 0 |
| - | reviewer | security | 1 | 204697 | 0.27 | 4 | 0 | 0 |
| 1 | checker | - | 1 | 82334 | 0.11 | 0 | 0 | 0 |
| 1 | reviewer | correctness | 1 | - | - | 3 | 0 | 0 |
| 1 | reviewer | design | 1 | - | - | 0 | 0 | 0 |
| 1 | reviewer | security | 1 | - | - | 4 | 1 | 1 |
| 2 | checker | - | 1 | 246556 | 0.33 | 1 | 1 | 1 |
| 2 | reviewer | correctness | 1 | 194999 | 0.26 | 6 | 1 | 1 |
| 2 | reviewer | design | 1 | 194999 | 0.26 | 2 | 0 | 0 |
| 2 | reviewer | security | 1 | 351226 | 0.48 | 3 | 1 | 1 |
| 2 | tester | - | 1 | 566077 | 0.77 | 3 | 0 | 0 |
| 3 | checker | - | 1 | - | - | 6 | 0 | 0 |
| 3 | late | security | 1 | - | - | 3 | 3 | 3 |
| 3 | reviewer | correctness | 2 | - | - | 2 | 2 | 1 |
| 3 | reviewer | security | 2 | - | - | 2 | 2 | 2 |
| 3 | tester | - | 1 | - | - | 5 | 5 | 5 |
| 4 | checker | - | 1 | - | - | 3 | 0 | 0 |
| 4 | reviewer | correctness | 1 | - | - | 4 | 4 | 0 |
| 4 | reviewer | security | 1 | - | - | 2 | 1 | 1 |
| 4 | tester | - | 1 | - | - | 3 | 2 | 2 |

No `RECALL MISS` and no `SKIP MISS` line for this EPIC.
