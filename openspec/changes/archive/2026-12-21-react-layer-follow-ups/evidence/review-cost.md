# Review cost: react-layer-follow-ups

Counts from the delivery's `result:` lines (`evidence/decisions-log.md`, Delivery decisions), written by hand
on 2026-12-21; the usage report was not run, so there is no cost estimate. Counts only, never text.

| Stage | Role | Lens | Runs | Findings | Accepted | Critical |
|---|---|---|---|---|---|---|
| 1 | reviewer | correctness | 1 | 4 | 1 | 1 |
| 1 | reviewer | design | 1 | 0 | 0 | 0 |
| 1 | checker | - | 1 | 1 | 1 | 0 |
| 2 | reviewer | correctness | 1 | 5 | 0 | 0 |
| 2 | reviewer | design | 1 | 6 | 0 | 0 |
| 2 | checker | - | 1 | 0 | 0 | 0 |

Epic total: 6 runs, 16 findings, 2 accepted, 1 Critical. No tester (no security surface). The stage 2
checker passed an epic whose scenario map was incomplete (14 scenarios, found by `make check-map`, D-11) and
a UI test the changed layer broke (found by the full gates, D-12): the checker's brief did not name
`check-map` or the `ui` lane.
