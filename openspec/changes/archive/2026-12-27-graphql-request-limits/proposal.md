<!-- Parents: section 7 of the acceptance report of graphql-read-write
     (openspec/changes/archive/2026-12-27-graphql-read-write/evidence/acceptance-report.md);
     openspec/specs/rp-graphql-surface; openspec/specs/rp-service-api. -->

# EPIC: the two missing request limits

## Appetite

**TINY.** Two limits, their settings and their tests.

## Why

A caller who may read a tenant can send any number of `contains` texts in one GraphQL query or one
HTTP listing, each a text filter in the store, and can ask GraphQL for one long text under many
aliases, which makes an answer of any size. The owner decided on 2026-12-27 that both limits come
before the next release, and that the first also applies to the HTTP API: "Yes, with an upgrade note".

## Solution outline

A listing with more `contains` texts than `limits.max_contains` is refused before anything is read,
and so is a GraphQL query whose pages together carry more. A GraphQL answer over
`graphql.max_result_bytes` is refused as gated SPARQL refuses its own. What a mutation stored is still
answered as stored.

## Key decisions

- **DEC-1:** one setting, at most 50 `contains` texts, with repeats: per listing over HTTP and MCP,
  which share the check, and over the whole query in GraphQL. 50 is the most distinct values one
  condition of a listing already takes (`MAX_VALUES`), and a search form sends a few.
- **DEC-2:** a GraphQL answer holds at most 10485760 bytes (10 MiB), the default of
  `sparql.max_result_bytes`: about 10 KiB for each of the 1000 aggregates a request may read.
- **DEC-3:** a query over the size gets SPARQL's answer, HTTP 400 with the problem of a bad query.
- **DEC-4:** a mutation cannot be refused after it was applied. Each applied one keeps its object, cut
  to `id`, `version` and `__typename`, with an error that says it is applied, gives the identifier and
  version, and carries no problem. Rejected: `null`, which means refused (graphql-read-write), and an
  HTTP error, which invites a retry.
- **DEC-5:** a subscription's message over the size is sent as `null` with the problem, under its own
  `id`, and the stream goes on. Rejected: ending the stream, since a client that resumes would meet
  the same message for ever.

## Rabbit-holes

- Counting on the document's text: variables, fragments and lists get round it.

## No-gos

- No cost weights and no other limit; nothing else of issue 1285.
- No size limit on the answers of the HTTP API or MCP; no change to gated SPARQL.

---

## What Changes

- **BREAKING** A listing over HTTP or MCP with more than 50 `contains` texts is refused as a bad query,
  and so is a GraphQL query with more. Setting `limits.max_contains`.
- **BREAKING** A GraphQL answer over 10 MiB is refused. Setting `graphql.max_result_bytes`.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-graphql-surface`: "GraphQL bounds what a request costs" gains the `contains` texts; a new
  requirement bounds the size of an answer.
- `rp-service-api`: a new requirement bounds the `contains` texts of a listing.

## Impact

`persistence/services/list_parameters.py` and its callers `api/entrypoints/document_api.py` and
`surface_reads.py`; `api/entrypoints/graphql_bounds.py`, `graphql_calls.py`, `graphql_routes.py`,
`graphql_sse.py`; the two settings schemas and their generated files; the pages on GraphQL, MCP, the
HTTP API and the settings, the upgrade notes and the changelog. A client over a limit is now refused,
unless the service raises the setting.
