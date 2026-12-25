# Review cost: architecture-records-adoption

From `session-retrospective`'s digest of the last 4 days' transcripts, 2026-12-25. Counts are lower
bounds; `-` means not recorded.

| stage | role | lens | risk | runs | units | cost | findings | accepted | critical |
|---|---|---|---|---|---|---|---|---|---|
| 1 | reviewer | correctness | risk | 1 | 217307 | 0.29 | 3 | 1 | 1 |
| 1 | reviewer | design | risk | 1 | 217307 | 0.29 | 3 | 0 | 0 |
| 1 | tester | - | risk | 1 | 399671 | 0.53 | 2 | 0 | 0 |
| 1 | checker | - | risk | 1 | 139367 | 0.19 | 1 | 1 | 1 |
| 2 | reviewer | correctness | risk | 1 | 257044 | 0.37 | 1 | 0 | 0 |
| 2 | reviewer | design | risk | 1 | 242387 | 0.35 | 1 | 0 | 0 |
| 2 | reviewer | security | risk | 1 | 257449 | 0.37 | 1 | 0 | 0 |
| 2 | tester | - | risk | 1 | 432622 | 0.62 | 1 | 0 | 0 |
| 2 | checker | - | risk | 1 | 161102 | 0.23 | 1 | 0 | 0 |
| 3 | reviewer | correctness | - | 1 | 318787 | 0.68 | 1 | 0 | 0 |
| 3 | reviewer | design | - | 1 | 222677 | 0.47 | 3 | 0 | 0 |
| 3 | reviewer | security | - | 1 | 180646 | 0.38 | 2 | 0 | 0 |
| 3 | tester | - | risk | 1 | 770110 | 1.63 | 4 | 0 | 0 |
| 3 | checker | - | risk | 1 | 374748 | 0.79 | 3 | 3 | 3 |
| 3 | late | correctness | risk | 1 | - | - | 1 | 1 | 1 |
| 4 | reviewer | correctness | - | 1 | 492260 | 1.74 | 6 | 0 | 0 |
| 4 | reviewer | design | - | 1 | 510347 | 1.81 | 7 | 2 | 2 |
| 4 | checker | - | - | 1 | 116290 | 0.41 | 1 | 1 | 1 |
| 4 | late | - | - | 1 | - | - | 1 | 1 | 1 |

The digest matched ten of these runs to no count of the lead: the five of stage 2, the three reviews
and the tester of stage 3, and the `correctness` review of stage 4. Their 0 under accepted is unknown,
not none. The result lines of the pull requests give it: 1 for the checker of stage 2 (#1237), 4 for
the `correctness` review of stage 4 (#1265), 0 for the other eight (#1237, #1263).

The digest reports one recall miss, in stage 3 under `correctness`, with the checker as its source.
No stage remained that could get a second run.
