# Acceptance report: gated SPARQL and GraphQL (`gated-sparql-graphql`)

Written 2026-12-22 by the team lead, on `develop` after both stages. **Verdict: not ready for
acceptance. One criterion fails** (section 5), so standing acceptance does not apply.

## 1. In short

The toolkit answered only its ordinary web (REST) interface. It now has two more read-only
endpoints, both off until a deployment switches them on. SPARQL (the query language of RDF data)
lets a person who may read a whole tenant (one customer's data space) ask questions across
documents, including who changed what. GraphQL (a query language for web clients) reads a document
and the documents it refers to in one request. Both use the same access rules as REST, with one gap
in SPARQL: in one kind of data model, a query can read a value that REST never shows.

## 2. What was done

- Stage 1, the SPARQL endpoint: [PR 1182](https://github.com/meaningfy-ws/rdf-persistence/pull/1182).
- Stage 2, the GraphQL endpoint: [PR 1183](https://github.com/meaningfy-ws/rdf-persistence/pull/1183).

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
| D-20: five weaker findings on SPARQL were left unfixed. One of them is the failure below. | Fix that one now; keep the other four for the follow-up |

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

**The failure.** A SPARQL query may declare a base address and then use shortened addresses. The
toolkit's check and the database expand them differently when the base is of the `urn:` kind. A
property marked internal (never shown) whose address is of that kind can then be read by a caller
who may read the whole tenant. A probe on Fuseki returned the hidden value; the same probe with an
`https` address was refused. The toolkit's own internal properties use `https` addresses, so only a
data model with `urn:`-style internal properties is exposed. The endpoint is off by default and in
no release (latest: 0.41.0). The fix proposed in stage 1 is to refuse the `BASE` declaration.

**Against the plan.** "DEC-n" numbers are the key decisions in [the proposal](../proposal.md).

| Criterion | Evidence | Result |
|---|---|---|
| Need: query data and audit across documents in SPARQL | demo; parity tests | pass |
| Need: one GraphQL request reads a document and its references | demo; `graphql_read.feature` | pass |
| Need and no-go: nothing shows what REST hides; no internal value | probe above | **fail** (SPARQL) |
| DEC-1: the earlier GraphQL plan absorbed | archived 2026-12-05; scenarios in the new specification | pass |
| DEC-2, DEC-3: the database gets only the readable graphs | stage 1 tests on Fuseki and unit tests; demo | pass |
| DEC-4: only a checked subset of queries, so no hidden value is reached | probe above | **fail** |
| DEC-5: off by default; whole-tenant readers only | route tests; demo | pass, as amended by D-18 |
| DEC-6: time, size, graph count and concurrency bounded | settings and limit tests | pass; the time limit is the database's, not a total for the transfer |
| DEC-7, DEC-8: optional library; schema built from the model; no writes | dependency and schema tests; demo | pass |
| DEC-9: GraphQL reads through the checked session, bounded | call tests | pass |
| DEC-10: one set of error answers | route tests | pass, with three cases answering "internal error" (section 7) |
| DEC-11: addresses per tenant, absent when off, no access decision in them | route and layer tests; demo | pass |
| DEC-12: one new database method | type check and tests | pass |
| DEC-13: two stages | PRs 1182 and 1183 | pass |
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

- **The failure above**, to be fixed before any release that contains these endpoints.
- One follow-up, not yet filed, for the findings left unfixed in both stages (D-20 and D-25 in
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

Standing acceptance needs every criterion to pass, so it needs your answer. Recommended:
`reject gated-sparql-graphql: refuse BASE in gated SPARQL, with a test`, which plans one small fix
stage. The other answer is `accept gated-sparql-graphql`, taking the gap as a known limit.
