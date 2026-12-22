# Acceptance report: gated SPARQL and GraphQL (`gated-sparql-graphql`)

Written 2026-12-22 by the team lead, on `develop` after both stages; updated the same day after fix
stage 3. **Verdict: ready for acceptance. Every criterion passes**, with one limit on how far the
SPARQL check is proven (section 8).

## 1. In short

The toolkit answered only its ordinary web (REST) interface. It now has two more read-only
endpoints, both off until a deployment switches them on. SPARQL (the query language of RDF data)
lets a person who may read a whole tenant (one customer's data space) ask questions across
documents, including who changed what. GraphQL (a query language for web clients) reads a document
and the documents it refers to in one request. Both use the same access rules as REST. The first
version of this report found a way for a SPARQL query to read a value REST never shows; you rejected
on it, and the fix stage closed it together with five further ways found while fixing.

## 2. What was done

- Stage 1, the SPARQL endpoint: [PR 1182](https://github.com/meaningfy-ws/rdf-persistence/pull/1182).
- Stage 2, the GraphQL endpoint: [PR 1183](https://github.com/meaningfy-ws/rdf-persistence/pull/1183).
- Stage 3, the fix of the SPARQL check: [PR 1186](https://github.com/meaningfy-ws/rdf-persistence/pull/1186).

## 3. How it was done

For SPARQL, the query is sent unchanged to the database together with the list of the data sets
(graphs) the caller may read, after a check that refuses writes and ways round that list. For
GraphQL, the shape of the answers is built from the data model at start-up, and every document is
read through the same access check as REST. Each stage had tests first, code and security review and
an independent check.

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
| D-29: the fix refuses more than you asked: `BASE`, and also some rarely needed ways of writing a query (short relative addresses, character codes, escaped names, and some patterns in an existence test outside a filter). A client writing these gets a refusal that says why. | Keep |

## 5. Demo and assessment

**What was run.** The toy library (the toolkit's example model) with both endpoints switched on,
over a real Fuseki database (the graph database the toolkit uses), by a temporary script that was
not committed.

**What was seen.**

- SPARQL listed three books and named both users who had changed them.
- After one book was forbidden to the caller, REST and SPARQL listed the same two books, and the
  audit question returned nothing.
- GraphQL returned each book with its author in one request, and left the forbidden book out.
- A query with a free property position and a write were refused; a GraphQL write was refused.
- With both switched off, both addresses answered "not found".

**The failure found, and its fix.** The toolkit checks a query's text with one reader and the
database reads the same text with another. Where the two disagreed, a hidden value passed. The first
case was a declared base address of the `urn:` kind. Review and attack tests in stage 3 then found
five more, among them ones that reached the toolkit's own internal properties and made the database
call another server. All six are now refused; 26 attack queries run against a real Fuseki, and none
gets through. The demo above was not re-run after stage 3; the SPARQL feature tests pass. The
endpoint is off by default and in no release (latest: 0.41.0).

**Against the plan.** "DEC-n" numbers are the key decisions in [the proposal](../proposal.md).

| Criterion | Evidence | Result |
|---|---|---|
| Need: query data and audit across documents in SPARQL | demo; parity tests | pass |
| Need: one GraphQL request reads a document and its references | demo; `graphql_read.feature` | pass |
| Need and no-go: nothing shows what REST hides; no internal value | stage 3 attack tests on Fuseki | pass for every route tried (section 8) |
| DEC-1: the earlier GraphQL plan absorbed | archived 2026-12-05; scenarios in the new specification | pass |
| DEC-2, DEC-3: the database gets only the readable graphs | stage 1 tests on Fuseki and unit tests; demo | pass |
| DEC-4: only a checked subset of queries, so no hidden value is reached | unit cases and stage 3 attack tests | pass for every route tried (section 8) |
| DEC-5: off by default; whole-tenant readers only | route tests; demo | pass, as amended by D-18 |
| DEC-6: time, size, graph count and concurrency bounded | settings and limit tests | pass; the time limit is the database's, not a total for the transfer |
| DEC-7, DEC-8: optional library; schema built from the model; no writes | dependency and schema tests; demo | pass |
| DEC-9: GraphQL reads through the checked session, bounded | call tests | pass |
| DEC-10: one set of error answers | route tests | pass, with three cases answering "internal error" (section 7) |
| DEC-11: addresses per tenant, absent when off, no access decision in them | route and layer tests; demo | pass |
| DEC-12: one new database method | type check and tests | pass |
| DEC-13: two stages | PRs 1182 and 1183; stage 3 added by your rejection | pass |
| No-gos: no writes, no cross-tenant query, no new client or schema files | refusal tests; demo | pass |
| No-go: REST unchanged | REST tests; only the GraphQL request shape added to the published component list | pass |
| No-gos: no consumer terms; earlier plan's folder not edited | documentation check | pass |
| Appetite MEDIUM, two stages; documentation and specifications | how-tos for both; `make check-docs` passed | pass |

The full test run on this PR's head commit is recorded in the PR body. The container tests were not
re-run here, as no database adapter changed since stage 1 ran them.

**Files both stages changed** were read together after the merge: documentation, change log,
settings pages and wiring agree. One code comment in `.importlinter` (the layer rules) still says
stage 2 is to come.

## 6. Measurements

- Graphs per query (limit 5000): 1000 took 0.03 to 0.05 s, 5000 took 0.14 to 0.47 s.
- A runaway query with a 1 s limit was stopped within 3 s.
- A nested 14 KiB query was checked in under 0.01 s.
- GraphQL response time: no measure taken.

## 7. Left open

- **The limit in section 8.** The lasting remedy is to send the database a query rebuilt from what
  was checked, not the client's own text. It is not planned.
- From stage 3, harmless (no value is reached): two odd spellings are still accepted where they only
  affect how a result is written, and one test file's description is out of date (D-29).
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

Every criterion passes, so your standing acceptance applies once this report is merged; no answer is
needed for that.

**Read this limit first.** The protection is a list of refused forms. Six ways past it were found in
one day, five of them only by deliberate attack; all are closed, but nothing proves there is no
seventh, and the two readers were not tested with random input. Before switching SPARQL on for
callers you do not trust, consider the rebuild in section 7. If you do not accept the endpoint on
these terms, answer `reject gated-sparql-graphql: send the database a rebuilt query`.

Release PR 1041 was held for the failure above. That reason is gone; releasing is your call.
