# Search timing: the probe and the perf guard (search D-8, DEC-12)

Run once by the lead in task 2.3 on 2026-12-07, on the shared dev machine (20 cores) during a
window the session coordinator booked: no other test lane of this repository or of the
co-scheduled one was running. A third repository's short quality checks were not coordinated.
The load average was 16.4 when the perf lane started (falling from earlier runs), 4.0 when the
probe started and 4.5 when it ended.

## Probe

`uv run --all-extras python openspec/changes/search/evidence/probes/probe_search_timing.py
temp/search-timing.json`, on the `fuseki` test container. Query time only: `SparqlCatalogue`
through a `FusekiStore`, no HTTP. Each row is the median and the 95th percentile (nearest rank)
of 20 runs after 3 warm-ups, over every class of the fixture.

| Row | 1,226: median ms | 1,226: p95 ms | 12,260: median ms | 12,260: p95 ms |
|---|---:|---:|---:|---:|
| lookup `d` | 71.0 | 94.2 | 747.5 | 775.3 |
| lookup `dun` | 37.7 | 49.5 | 395.7 | 420.3 |
| search `desert` | 33.2 | 38.2 | 305.1 | 315.9 |
| search `desert planet` | 34.2 | 35.5 | 323.6 | 335.3 |
| search `long description catalogue entry` (every searchable entry matches) | 56.1 | 59.1 | 577.9 | 591.6 |
| search `desert planet`, `lang=en` | 35.2 | 36.6 | 337.7 | 352.6 |

Search scales about linearly with the aggregates (about ten times the time at ten times the
size). Its worst case, four words matching 10,000 of 12,260 entries, is 578 ms. Lookup's
one-letter `d`, at 748 ms, is the slowest row of the table.

## Perf guard

`make test-perf`, through the route on the 1,226 fixture: `rp-search?text=desert%20planet` over
every class, 20 runs after 3 warm-ups. Median 95.0 ms, p95 109.9 ms. This median is
`SEARCH_FIRST_MEDIAN_MS`, so the guard allows up to 142.5 ms. Lookup's guard in the same run held
(88.6 ms against its 225 ms bound: TC-2.3-3).

## Verdict

No row's median exceeds 1,000 ms at 12,260, so the text-index EPIC is not opened (DEC-12).
F-P1A-019 (search is a scan of the search slots) is measured and within budget. The todo stays
open for the guard's trigger.
