# Acceptance report: gated SPARQL and GraphQL (`gated-sparql-graphql`)

Written 2026-12-22 by the team lead; updated the same day after fix stages 3 and 4. **Verdict: every
criterion passes on `develop`, for every route tried. It does not pass in the released 0.42.0:** that
release carries the stage 3 check, which lets a SPARQL query read values REST never shows.

## 1. In short

The toolkit answered only its ordinary web (REST) interface. It now has two more read-only
endpoints, both off until a deployment switches them on. SPARQL (the query language of RDF data)
lets a person who may read a whole tenant (one customer's data space) ask questions across
documents, including who changed what. GraphQL (a query language for web clients) reads a document
and the documents it refers to in one request. Both use the same access rules as REST.

**Act on this:** do not switch SPARQL on with 0.42.0. The fix (stage 4) is merged into `develop` and
is in no release yet. In 0.42.0 the endpoint is off by default.

## 2. What was done

- Stage 1, the SPARQL endpoint: [PR 1182](https://github.com/meaningfy-ws/rdf-persistence/pull/1182).
- Stage 2, the GraphQL endpoint: [PR 1183](https://github.com/meaningfy-ws/rdf-persistence/pull/1183).
- Stage 3, `BASE` and five further ways past the SPARQL check:
  [PR 1186](https://github.com/meaningfy-ws/rdf-persistence/pull/1186).
- Stage 4, the check rebuilt on lists of what is allowed:
  [PR 1188](https://github.com/meaningfy-ws/rdf-persistence/pull/1188).

PR 1184 (this report after stage 3, saying every criterion passed) was merged, and 0.42.0 was
released ([PR 1041](https://github.com/meaningfy-ws/rdf-persistence/pull/1041)), before stage 4
was merged.

## 3. How it was done

For SPARQL, the toolkit cuts the client's text into the pieces it knows, writes the query again from
them, checks it, and sends the database only that text with the list of data sets (graphs) the
caller may read. A query may name only the properties the data model serves and those of the
change history. Anything on no list is refused. For GraphQL, the shape of the answers is built from
the data model at start-up, and every document is read through the same access check as REST. Each
stage had tests first, code and security review and an independent check.

## 4. Decisions to vet

These were taken during delivery. "D-n" numbers are entries in
[the decisions log](decisions-log.md).

| Decision and its consequence | Recommendation |
|---|---|
| D-18: a caller allowed to read only some documents gets "not found" from SPARQL, not "forbidden", as REST does. The signed-off specification was amended. | Keep |
| D-24: a GraphQL request may select at most 200 fields; this is fixed in code, not a setting. | Keep |
| D-26: GraphQL pages refuse three list filters they would otherwise silently ignore. | Keep |
| D-16: a very large SPARQL query (about 100 patterns) is refused by the query reader's own limit. | Keep; the how-to says so |
| D-23: in GraphQL a hidden referenced document reads as empty with an error, and whole numbers are limited to 32 bits. | Keep; fix the number limit in the follow-up |
| D-20: five weaker findings on SPARQL were left unfixed. One of them, `BASE`, is now fixed (D-28). | Keep the other four for the follow-up |
| D-30 (replaces D-29): the database never reads the client's text. Names with accents or other non-ASCII letters, character codes and `BASE` are refused, as are functions other than the basic type conversions. | Keep |
| D-31: a query may name only properties the model serves and those of the change history. Data stored under any other property, and all map-location (GeoSPARQL) queries, are refused. It was agreed while the endpoint was unreleased; 0.42.0 has since released it without this rule, so the next release refuses some queries 0.42.0 accepts. | Keep, and say so in the release notes (the change log already does) |

## 5. Demo and assessment

**What was run.** The toy library (the toolkit's example model) with both endpoints switched on,
over a real Fuseki database (the graph database the toolkit uses), by a temporary script that was
not committed. This was after stage 2.

**What was seen.**

- SPARQL listed three books and named both users who had changed them.
- After one book was forbidden to the caller, REST and SPARQL listed the same two books, and the
  audit question returned nothing.
- GraphQL returned each book with its author in one request, and left the forbidden book out.
- A query with a free property position and a write were refused; a GraphQL write was refused.
- With both switched off, both addresses answered "not found".

The demo was not re-run after stages 3 and 4; the SPARQL feature tests pass.

**The two failures found, and their fixes.**

1. The toolkit checked a query's text with one reader and the database read the same text with
   another; where they disagreed, a hidden value passed (a declared base address, then five more
   ways). Stage 3 refused all six.
2. Stage 4's review found that a stock Fuseki computes some ordinary-looking properties by its own
   code (`rdfs:member`, the GeoSPARQL relations), and so reads hidden values without the query
   naming them. **This is what 0.42.0 ships.** It matters where a model hides such data: an internal
   numbered-list entry (`rdf:_1` and so on) or a hidden map coordinate. No model in this repository
   does; a consumer's model was not checked.

Every way found is now a test, and the attack queries against a real Fuseki all fail.

**Against the plan**, on `develop`. "DEC-n" numbers are the key decisions in
[the proposal](../proposal.md).

| Criterion | Evidence | Result |
|---|---|---|
| Need: query data and audit across documents in SPARQL | demo; parity tests | pass |
| Need: one GraphQL request reads a document and its references | demo; `graphql_read.feature` | pass |
| Need and no-go: nothing shows what REST hides; no internal value | stages 3 and 4 attack tests on Fuseki | pass for every route tried (section 8); fails in 0.42.0 |
| DEC-1: the earlier GraphQL plan absorbed | archived 2026-12-05; scenarios in the new specification | pass |
| DEC-2, DEC-3: the database gets only the readable graphs | stage 1 tests on Fuseki and unit tests; demo | pass |
| DEC-4: only a checked subset of queries, so no hidden value is reached | unit cases, comparison and attack tests | pass for every route tried (section 8); fails in 0.42.0 |
| DEC-5: off by default; whole-tenant readers only | route tests; demo | pass, as amended by D-18 |
| DEC-6: time, size, graph count and concurrency bounded | settings and limit tests | pass; the time limit is the database's, not a total for the transfer |
| DEC-7, DEC-8: optional library; schema built from the model; no writes | dependency and schema tests; demo | pass |
| DEC-9: GraphQL reads through the checked session, bounded | call tests | pass |
| DEC-10: one set of error answers | route tests | pass, with three cases answering "internal error" (section 7) |
| DEC-11: addresses per tenant, absent when off, no access decision in them | route and layer tests; demo | pass |
| DEC-12: one new database method | type check and tests | pass |
| DEC-13: two stages | PRs 1182 and 1183; stages 3 and 4 added after your rejection and hold | pass |
| No-gos: no writes, no cross-tenant query, no new client or schema files | refusal tests; demo | pass |
| No-go: REST unchanged | REST tests; only the GraphQL request shape added to the published component list | pass |
| No-gos: no consumer terms; earlier plan's folder not edited | documentation check | pass |
| Appetite MEDIUM, two stages; documentation and specifications | how-tos for both; `make check-docs` passed | pass |

The full local test run passed on the head of PR 1188, after `develop` (with 0.42.0) was merged into
it. The container tests were not re-run, as no database adapter changed since stage 1 ran them.

## 6. Measurements

- Graphs per query (limit 5000): 1000 took 0.03 to 0.05 s, 5000 took 0.14 to 0.47 s.
- A runaway query with a 1 s limit was stopped within 3 s.
- A nested 14 KiB query was checked in under 0.01 s (measured before stage 4).
- GraphQL response time: no measure taken.
- Random queries in stage 4, run before the property list (D-31) was added: the tester generated
  66,560 and reported no leak; the reviewer's 1,479 were all refused.

## 7. Left open

- When a query offers two alternative properties across two data sets, Fuseki can answer "success"
  with a cut-off answer. This is a fault of the database, seen also without the toolkit's rewriting.
- One follow-up, not yet filed, for the findings left unfixed in stages 1 and 2 (D-20 and D-25 in
  [the design](../design.md#delivery-decisions)): no total time limit on a slow answer; no upper
  bound on the answer-size setting; a missing timeout scenario; GraphQL answers "internal error" for
  a number over 32 bits and for an empty value given to a defaulted argument; a page fails if a book
  is deleted while it is read; MCP (the assistant interface) pages ignore three filters; some
  missing tests and stale documentation lines.
- Later work listed in [the tasks](../tasks.md#open-issues): querying loaded files, very large
  tenants, per-property access in SPARQL, and GraphQL interfaces, batching, typed filters and name
  mapping.
- Still to do at the close: documentation stage, archive, branch close-out.

## 8. Your answer

Every criterion passes on `develop`, so your standing acceptance applies once this report is merged.
If you do not accept that, answer `reject gated-sparql-graphql: <what to change>`.

**What is not proven.**

- The database reads the rewritten query the same way the toolkit does.
- The database answers no served property by its own code or by inference. A stock Fuseki was
  tried; a differently configured one was not.

**Yours to decide, apart from acceptance:** whether to release the stage 4 fix now. Until then, keep
SPARQL switched off on 0.42.0. This report releases nothing.
