# Review cost: graphql-contract-scope

From `session-retrospective`'s digest of the last 2 days' transcripts, 2026-12-28. Counts are lower
bounds; `-` means not recorded.

| stage | role | lens | risk | runs | units | cost | findings | accepted | critical |
|---|---|---|---|---|---|---|---|---|---|
| 1 | checker | - | - | 1 | 222373 | 0.37 | 6 | 0 | 0 |
| 1 | reviewer | correctness | - | 1 | - | - | 2 | 1 | 1 |

Where the digest differs from the record:

- the review reported no Critical finding, so its 1 under `critical` is a miscount;
- it has no row for the design lens, which the same reviewer ran: 1 finding, 1 accepted (#1297);
- the checker's row is the verifier of the acceptance report. The digest found no count of accepted
  findings (`NO COUNT`); all six were accepted.

The reviewer's units and cost are unknown, not zero. The digest reports no recall miss and no skip miss
for this change.
