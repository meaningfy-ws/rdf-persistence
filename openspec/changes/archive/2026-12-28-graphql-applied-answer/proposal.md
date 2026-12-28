<!-- Parents: the review of pull request 1300 (openspec/changes/archive/2026-12-27-graphql-request-limits);
     openspec/specs/rp-graphql-surface. -->

# EPIC: an applied mutation is answered as applied when its answer fails

## Appetite

**TINY.** One fault, and one unreliable test beside it.

## Why

A GraphQL mutation that is stored, but whose answer then cannot be made, answers `null` with an
internal error. That reads as refused, so a user may send it again and store it twice. An applied
mutation whose answer is too large is already answered as applied. The owner decided on 2026-12-28
that this is fixed before release 0.43.0: "Yes, fix both first". The second of the two, a slow query,
needs no change of the toolkit (evidence/slow-query.md).

## Solution outline

A mutation is noted as applied as soon as it is stored, before its answer is made. One whose field
is then `null` gets the short answer of `graphql-request-limits` DEC-4.

## Key decisions

- **DEC-1:** the short answer is the one of an answer that is too large, by the same code: status 200,
  the object with the `id`, `version` and `__typename` that were selected, and an error with
  `extensions.applied` and no problem. Its message says only that the answer failed. The cause is
  logged as an internal error, also when it is of a kind that would refuse a request.
- **DEC-2:** a mutation that was not applied keeps its own error, also beside one that was.

## Rabbit-holes

- Guessing from the finished answer what was stored: a failed answer holds nothing to guess from.

## No-gos

- No new limit or setting; no change to the HTTP API, MCP or gated SPARQL.
- A store that fails while the change is being stored, or when the stored aggregate is read back just
  after, still answers as an error, as on the HTTP API, which shares that code. The client cannot tell
  whether it was stored.

---

## What Changes

- A GraphQL mutation that is stored but whose answer fails keeps its object, with an error that says it
  is applied, instead of `null` with an internal error.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-graphql-surface`: a new requirement, "An applied mutation is answered as applied".

## Impact

`api/entrypoints/graphql_calls.py`, `graphql_routes.py`, and the new `graphql_answers.py`, split from
`graphql_bounds.py`; the page on GraphQL and the changelog. No interface changes.
