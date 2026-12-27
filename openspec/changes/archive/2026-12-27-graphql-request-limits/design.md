# Design: graphql-request-limits

> Derives from: EPIC `graphql-request-limits` (proposal.md, DEC-1 to DEC-5).

## Decisions

- **PD-1 Counting the `contains` texts.** `http_list_request`, which the HTTP listing, MCP and every
  GraphQL page pass, counts one listing's. For the whole GraphQL query, the checked query first runs
  with a resolver that reads nothing and counts the pairs of each page (`pairs_of`). graphql-core
  itself then resolves the aliases, fragments, directives, variables and nested conditions, so the
  count is of what would run.
- **PD-2 Measuring an answer.** The body is encoded piece by piece and given up at the first piece past
  the limit, so a text repeated many times is never written out in full.
- **PD-3 The short answer of a mutation.** The request keeps the identifier and version of what each
  mutation left. Over the size, the finished body is cut: under an applied mutation every field but
  `id`, `version` and `__typename` becomes `null`. It is sent whatever its size, since the depth, root
  field and body limits bound what is left.

## Error matrix

| Case | Answer |
|---|---|
| An HTTP listing with more `contains` texts than the maximum | 400 `bad-query`; nothing is read |
| MCP's `list_aggregates` with more | the tool's error, with the same problem |
| A GraphQL query with more | 200, `errors` and no `data`; nothing is read |
| A query's answer over the size | HTTP 400, the problem of a bad query, over JSON and server-sent events |
| A mutation's answer over the size | 200; an applied mutation keeps its object, with `extensions.applied`; a refused one is `null` with its problem |
| A subscription's message over the size | `data.activities` is `null`, with the problem and the activity's `id`; the stream goes on |

## Test plan

`tests/unit/api/test_graphql_request_limits.py`, one test per row and per way round the count; the
server-sent events in `tests/unit/api/test_graphql_sse.py`; the MCP row in
`tests/unit/api/test_mcp_calls.py`; the row of the scenario "a limit" in
`tests/feature/graphql_read.feature`.
