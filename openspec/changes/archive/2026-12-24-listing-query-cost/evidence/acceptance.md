# Acceptance: listing-query-cost

Date: 2026-12-24. Verdict: **accepted with exceptions**.

The owner's answer, as relayed to the lead by the coordinating session: "Accept with exceptions", to
the question whether to accept with the red perf cases as recorded exceptions, or to measure on an
idle machine first.

What was shown: [`acceptance-report.md`](acceptance-report.md), covering stages 1 to 4 (PRs #1205,
#1216, #1221, #1225), its figures taken on Fuseki in a test container, none on an idle machine.

## Pass criteria

Times are medians in ms of three runs ([`figures.md`](figures.md)).

| Criterion | Target | Measured | Verdict |
|---|---|---|---|
| Page of 50 that a collection of 10,000 holds | at most 300, growing no faster than the collection | 110 to 165 | pass |
| Page of 50 that it does not hold | same | 251 to 259 (stage 4); 279 to 353 (stages 1 to 3) | exception |
| First page of referring items, 10,000 of them | at most 300 | 509 to 681 | exception |
| Refused delete of 499 authors | wholly below before; budget 10,400 | 6,020 to 7,396 | pass |
| Stream of 1,226 summaries | at most 1,045 | 523 to 700 | pass |
| Nested ("deep") page of 50, 10,000 held | at most 300, growing no faster than the collection | 369 to 395 | exception |
| Rule-based page of 50, 10,000 held | same | 279 to 351 | exception |
| Same answers as before (DEC-3) | equal items, order, counts, refusals | comparison tests, 686 container tests and the full check passed | pass, except D-9 |
| Figures from an idle machine (DEC-6) | required | none taken | exception |

## Recorded exceptions

| Exception | State | Record |
|---|---|---|
| Referring-items page over 300 ms | accepted as it is | D-14, OQ-3 |
| Nested ("deep") page over 300 ms; its speed test stays failing | accepted as it is | D-22, OQ-3 |
| Rule-based page over 300 ms in 1 of 3 runs; its speed test stays failing | accepted as it is | D-22, OQ-3 |
| "Does not hold" page: under 300 ms on the latest runs, over in 2 of 3 earlier ones | left open | D-11, OQ-3 |
| No figure from an idle machine | DEC-6 not met, accepted without it | DEC-6 |
