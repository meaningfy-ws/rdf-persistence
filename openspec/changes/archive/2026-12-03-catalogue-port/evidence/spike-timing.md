# Spike timing: catalogue-port stage 0 (DEC-10, Q-20)

Probe: `evidence/probes/probe_catalogue_timing.py`, run once to completion on the fixture of
`tests/perf/store/catalogue_fixture.py` (1,226 aggregates: 800 books, 200 pamphlets, 100 magazines,
126 authors; each graph holds 22 statements: a label and a description in two languages, a code, six
string slots, two references, two owned parts). Fuseki 5.6.0 test container (`fuseki`), TDB2,
`-Xmx512m`, on a shared developer machine; Python client `FusekiStore`. Each row: 3 warm-ups, then
20 runs; median and p95 by nearest rank (the 19th of 20). Times include the HTTP round trip and the
parse of the answer, as the library does it. The by-hand run on the consumer's demo is the lead's.

Command: `uv run --all-extras python openspec/changes/catalogue-port/evidence/probes/probe_catalogue_timing.py temp/spike-results.json`

## Numbers

| | Measurement | Median ms | p95 ms |
|---|---|---:|---:|
| a1 | today's CONSTRUCT (`listing_query`), 100 items | 120.1 | 312.2 |
| a2 | today's CONSTRUCT, all 1,226 items (`LIMIT` raised in the text, the plan caps at 200) | 885.5 | 1039.5 |
| b | framing of one full item (Book frame, toy context) | 1.8 | 2.0 |
| c1 | summary SELECT, page of 100, with the total | 74.3 | 126.3 |
| c2 | summary SELECT, all 1,226, with the total | 222.5 | 339.9 |
| d1 | one frame of a summary page of 100 | 25.2 | 30.9 |
| d2 | one frame of a summary page of 200 | 38.9 | 52.0 |
| **c+d** | **summary page of 100: SELECT, then one frame (measured together)** | **95.4** | **156.1** |
| e1 | lookup `d` (1 char), every class, labels only, two reads | 103.3 | 148.2 |
| e2 | lookup `dun` (3), every class, labels only | 78.1 | 98.1 |
| e3 | lookup `chronicl` (8), every class, labels only | 80.5 | 108.9 |
| e4 | lookup `d`, every class, labels + marked slots | 160.6 | 199.2 |
| e5 | lookup `dun`, every class, labels + marked | 94.0 | 122.0 |
| e6 | lookup `chronicl`, every class, labels + marked | 102.6 | 123.0 |
| e7 | lookup `d`, one class, labels only | 72.0 | 89.6 |
| e8 | lookup `dun`, one class, labels only | 52.4 | 68.1 |
| e9 | lookup `chronicl`, one class, labels only | 59.8 | 82.9 |
| e10 | lookup `d`, one class, labels + marked | 116.1 | 130.1 |
| e11 | lookup `dun`, one class, labels + marked | 64.7 | 86.0 |
| e12 | lookup `chronicl`, one class, labels + marked | 55.8 | 83.7 |
| f | count with a keyset filter | 26.9 | 31.6 |
| **g** | **full keyset walk of 1,226, pages of 200, one frame per page, no COUNT** | **870.9** | **1029.7** |
| h | jena-text | skipped | skipped |

(e) times lookup's two reads together (D-14, D-17): the ranked hits (`LIMIT 10`), then the label
slot of the hits and one frame. Marked slots here are `description` and the code.

## Verdict against DEC-9, judged on p95

- **Summary page of 100, (c)+(d): 156.1 ms p95 against 300 ms. Met**, with about half the budget left.
- **Full walk of 1,226 with framing, (g): 1029.7 ms p95 against 1 s. Missed by 3 %**; the median, 871 ms,
  is inside. An earlier complete pass of the same walk code (before the summary query of (c) and (d) was
  corrected) read 602.9 ms median and 731.7 ms p95 on a quieter machine, so the result is within the
  noise of a shared machine: treat it as borderline. It is a SELECT and framing cost only: the NDJSON
  serialisation and the HTTP stream of the real route come on top, so the real stream will read slower.
  DEC-10 applies to it as written (Q-20): the stages go on unchanged and the p95 above is EPIC B's
  trigger; the perf guard's asserted median for the stream stays 1 s, or the measured median x 1.2 as
  design.md#perf-guard says if the lead rules DEC-10 applied.

## What the numbers say

- Framing one summary page is cheap (25 ms for 100, 39 ms for 200): D-6's one frame per page holds. The
  full-body framing of (b) is 1.8 ms per item, so framing 100 full bodies one by one would cost about
  180 ms: the summary is cheaper by a long way on the wire and in the frame.
- The summary SELECT with the total costs 74 ms for 100 and 223 ms for all 1,226. The walk spends most of
  its time in the seven keyset SELECTs, not in framing.
- Today's CONSTRUCT (a) is 120 ms for 100 items and 886 ms for all of them, mostly the transfer and the
  parse of 27,000 triples.
- Lookup stays between 52 and 161 ms median over every class and slot set; the one-character text over
  every class with marked slots is the worst case (161 ms median, 199 ms p95). The text length matters
  little beyond the first character. `rp_lookup` marks cost about 1.3 to 2 times the labels-only query.

## (h) jena-text: skipped

The vendored image's admin refused the assembler: `POST /$/datasets` with `evidence/probes/fuseki-text.ttl`
as a `text/turtle` body answered `400 Service configuration from an upload file not supported`. A
multipart upload of the same file answered `400 Service configuration from a multipart upload not
supported` (debug run, same container image). Neither the Lucene smoke test nor any query ran, so
nothing is known about Lucene in the jlink image; no stage waits on it (Q-23). A later attempt would
have to place the assembler in `$FUSEKI_BASE/configuration/` through the compose file, which this task
does not touch.

## Departures and limits

- The fixture is raw RDF with the toy library's vocabulary for the label, description, code, `writtenBy`,
  `sequelOf`, `chapter`; the six string slots are `lib:slot1` to `lib:slot6`, which the toy context does
  not name. Framing times come from the toy context and frames, with one `@type`-list summary frame that
  is the probe's own, as the generated summary frame does not exist yet.
- `a2` raises the `LIMIT` in the query text; `ListPlan` caps a page at 200.
- Hidden graphs: one graph that matches nothing, so the `FILTER NOT IN` is evaluated.
- The summary SELECT of the first full pass was wrong (the page was not limited inside the union with the
  total), so its (c) and (d) rows were discarded; the table is the second, complete pass. Rows a, b, e, f
  and g of the first pass read alike (g: 603 / 732 ms).
