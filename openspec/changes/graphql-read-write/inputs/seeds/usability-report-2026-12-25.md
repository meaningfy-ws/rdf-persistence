# Is the GraphQL API usable today?

**Verdict: usable with gaps.** On `origin/develop` (`f5e192fd5`, version 0.42.1) the how-to alone gets
a consumer to a working list, filter, paging and nested query, on the in-memory store and on a real
Fuseki. It is read-only. Before relying on it for large nested pages, read gaps 1 and 2.

## What a consumer gets

- **Switch:** install the extra `rdf-persistence[graphql]` and pass
  `toolkit=ToolkitSettings(graphql={"enabled": True})` to `install_service`. Off by default. It can
  also come from `RP_GRAPHQL__ENABLED=true`, through `settings_from_env`.
- **Endpoint:** `POST /{tenant_segment}/{t}/rp-graphql`, one per tenant. No `GET`; not in OpenAPI.
- **Schema:** built at start-up from the LinkML model; nothing to write or generate. Each served
  class gives `book(id:)` and `bookPage(filter, limit, offset)`. Owned parts are nested types, and
  a reference to a served class is followed to that aggregate.
- **Not there:** mutations and subscriptions, both by design.
- **Access:** a bearer token and `read` on the tenant. Each aggregate is then read through the same
  checked session as REST, so roles, prohibitions and protected slots apply.
- **Limits:** depth 4, 10 root fields, 200 aggregates and 16384 body bytes per request (settings);
  200 selected fields (fixed); a page holds at most 200 items.

The rest of `gated-sparql-graphql` is the separate SPARQL endpoint. Its allow-lists, timeout and
concurrency limit do not apply to GraphQL.

## What I ran

The consumer app is `examples/first-api` from this checkout, served by uvicorn. No shipped example
has an aggregate that refers to another, so I added chapters and an `Author` class to its model.
I ran it on the in-memory store, then on my own Fuseki 5.6.0 container. Both gave the same results.

| Request | Answer |
|---|---|
| Start with the extra missing | `ImportError` naming the extra to install |
| Route when switched off | 404 |
| Standard introspection query | 200, full schema, no mutation or subscription type |
| `{ bookPage { total items { id label } } }` | 200, `total: 4`, 4 books |
| Filter `label~`=`dune`, `sort`=`label`, `limit: 2`, offset 0 then 2 | 200, `total: 3`; "Children of Dune", "Dune"; then "Dune Messiah" |
| `book(id:) { label chapters { number } written_by { label } }` | 200, Dune, chapters 1 and 2, Frank Herbert |
| No token | 401 `invalid-token` |
| Bob, no grant on the library | 404 `not-found` |
| Bob, may read the library but is barred from Dune, reads Dune | 200, `book: null`, error "Forbidden" with a 403 problem |
| Bob lists books, also barred from one author | Dune left out, `total: 3`; that author `null` with an error, the rest intact |
| Unclosed query | 200, `Syntax Error: Expected Name, found <EOF>.` with its location, no data |
| Unknown field `titel` | 200, `Cannot query field 'titel' on type 'Book'. Did you mean 'label'?` |
| Body that is not JSON | 422 `invalid-body` |
| Mutation | 200 with an error, no data |
| Query 5 deep | 200, `the query nests deeper than 4`, no data |
| The how-to's two curl commands, with only host, path, token and id replaced | both work |

**Tests:** 168 passed, 0 failed, in the 10 unit and feature files that cover GraphQL, run once in two
halves. A first try stopped at collection because my environment lacked the `mcp` extra; it ran no
test. No container test names GraphQL.

**Timings** on Fuseki, median of 3, load average about 20 on 20 cores (another worker was running
`make check-all`), so treat them as rough:

| Request | Time |
|---|---|
| 50 books, GraphQL / the same REST listing | 144 ms / 151 ms |
| 50 books, each with its own author | 787 ms (REST: the listing plus 50 single reads, about 1000 ms) |
| 100 books, each with its own author | 1511 ms |

## Gaps, most harmful first

1. **Nested pages stop being complete at 200 aggregates.** Items and followed references share the
   budget. 150 books with their authors gave 50 authors and 100 `null`s with errors, under HTTP 200.
   A client that ignores `errors` shows missing authors as if there were none. Documented, but easy
   to miss. Use pages of 100 or fewer for one reference per item, or raise `max_aggregates` (up to 1000).
2. **References are read one at a time**, so time grows with every distinct reference: about 13 ms
   each here. Batching is only a note in the archived tasks. The how-to does not mention the cost.
   GraphQL also has no timeout or concurrency setting, unlike SPARQL, and the docs do not say so.
3. **A whole number over 32 bits cannot be read.** `pages: 3000000000`, which REST accepted on
   create, came back `null` with "Internal error" and a stack trace in the log. Documented in one line.
4. **GraphQL has no automated test on a real store.** My Fuseki run found no difference, but nothing
   guards it.
5. **No shipped example shows it.** Neither example switches GraphQL on or has the `written_by` and
   `chapters` the how-to queries; those are in the toolkit's test library. No tutorial covers it.
6. **The default depth allows one reference from a page.** `bookPage > items > written_by > label` is
   already 4. A second hop needs `max_depth` 5 or more. The how-to does not spell this out.
7. **Filters are untyped name and value strings**, so a wrong slot name fails at run time (with a
   clear message), not in the client's tooling. The generated TypeScript client does not cover GraphQL.
8. **Browser use needs the consumer's own CORS set-up**: a preflight request got 405. The toolkit
   sets no CORS for REST either, but the GraphQL how-to does not mention it.
9. **Multivalued parts have no fixed order.** Chapters came back as 1, 2 or 2, 1. Not in the how-to.

## Issues

No open issue matches "graphql"; the only match is #887, closed. The findings left unfixed at
delivery (D-25 in the archived design) were to go in one follow-up, and I found no such issue. They
include gap 3, and a page that fails whole if a book is deleted while it is being read (I did not
reproduce that one). D-25's other fault, a null variable for a defaulted argument, did not reproduce
for `limit`.

#1198 and #1199 are open on `query_within`, which the SPARQL endpoint uses. GraphQL does not call it.

## Not checked

- Installing from the release tag: I used this checkout as the source.
- A real identity provider: tokens came from the testkit's signer, checked by the real verifier.
- An agent caller, protected slots, class hierarchies, language strings: read in the docs, not run.
- Load from several clients at once, and tenants larger than about 155 books.
- A GraphQL client library or browser tool; I sent plain HTTP and the standard introspection query.

## Clean-up

My container and servers are stopped, the container is removed, and no tracked file changed. Left in
this worktree, both git-ignored: `.venv`, and `temp/gql/` with this report, the app, `probe.py` and
`probe-fuseki.log` (every request and answer).
