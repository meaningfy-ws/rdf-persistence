<!-- Parents: issues #1193, #1198 and #1199; openspec/specs/rp-service-api, rp-sparql-surface.
     Retrospective: the fixes of #1193 and #1198 were written before this change (P-0020). -->

# EPIC: no partial answers, no banned roots

## Appetite

**TINY.** Three bug fixes in the read path, with their tests.

## Why

- **#1193:** the reads that list, look up or search hid a banned graph, not its root. A root with a
  second typed aggregate graph, as an import can bring, was still shown to a caller banned from it.
- **#1198:** Fuseki that passes the timeout after its 200 cuts the answer and says so only in its
  last line. Gated SPARQL returned the part it got as a success.
- **#1199:** `query_within` decoded a compressed answer twice, so every gated query failed behind a
  store or proxy that compresses.

## Solution outline

A root's own graph decides whether the root is shown, in listings, lookup, search and the dataset
of gated SPARQL. `query_within` refuses a body that ends with Fuseki's own mark, and rebuilds the
response without `content-encoding`.

## Key decisions

- **DEC-1:** a cut answer is the refusal a query past its time already gets, not a new problem.
- **DEC-2:** the filter is written only when the caller has hidden graphs, so the listing query of
  every other caller is unchanged.

## Rabbit-holes

- GraphDB cuts an answer without any mark: `graphdb-store` owns it.

## No-gos

- Refusing a second typed graph at import.
- Any change to a public interface.

---

## What Changes

- `persistence/services/listing_query.py`, `lookup_query.py`, `search_query.py` and
  `api/services/gated_sparql.py`: the filter on the root's own graph.
- `persistence/adapters/sparql_protocol.py`: the cut answer and the compressed answer.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-service-api`: "A collection filter is joined inside the listing query" loses its known gap
  #1193.

`rp-sparql-surface` already refuses a query that runs past its time; #1198 and #1199 make the code
hold it.

## Impact

Callers with a read Prohibition no longer see such a root. Gated SPARQL refuses a cut answer it
used to return. No signature changes and nothing to regenerate.
