# Acceptance report: GraphQL as a full contract (`graphql-read-write`)

Written 2026-12-27 by the team lead, at the end of the last build stage. The results of the two full
test runs are in the pull request that brings this report: `make check-all` (everything in memory)
and `make test-containers` (against a real Fuseki, the graph database). The stage merges only if both
pass.

## 1. In short

The toolkit has an optional GraphQL endpoint (a query language for web clients), off until a
deployment switches it on. It could only read, with untyped filters, and a client had to go back to
the ordinary web interface (REST) to change anything. Now a client can read with typed conditions,
create, update, move and delete documents, follow the changes of a tenant (one customer's data
space) as they happen, and generate typed code from a printed schema. Access rules, checks and
refusals are those of REST.

## 2. What was done

- Stage 1, complete reads: typed conditions, order, paging by cursor, sub-classes on one page. It
  removes the old `filter`, which breaks clients that use it; the upgrade notes say what to write
  instead. [PR 1286](https://github.com/meaningfy-ws/rdf-persistence/pull/1286).
- Stage 2, writes, behind two settings that are off by default:
  [PR 1287](https://github.com/meaningfy-ws/rdf-persistence/pull/1287).
- Stage 3, following changes over server-sent events:
  [PR 1288](https://github.com/meaningfy-ws/rdf-persistence/pull/1288).
- Stage 4, the command `rp-graphql-schema` and a page that generates a TypeScript client from what it
  prints: the pull request that brings this report.

## 3. How it was done

GraphQL decides nothing itself: each read, write and refusal goes through the code REST uses. One
table of tests does each act over both and compares what is stored, what is answered and what is
refused. Tests came first, a separate tester attacked each risky part, and each stage had code and
security reviews.

## 4. Decisions to vet

Taken by recommendation or in delivery. "D-n" are entries of [the decisions log](decisions-log.md)
and of [the design](../design.md).

| Decision and its consequence | Recommendation |
|---|---|
| D-20: a person whose only right is on one document can use GraphQL for that document, as over REST. Until now the endpoint refused them. | Keep |
| D-31: the version of an item on a page is read with the item, so that a later update cannot overwrite a change made between the two reads. | Keep |
| D-42: a document with a whole number of about 22 digits or more cannot be updated over GraphQL. REST refuses its own read of it too. | Keep; repair with REST's |
| D-57: when a client accepts both JSON and an event stream equally, it gets JSON. | Keep |
| D-58: when a stream breaks on an unexpected error it closes without an end mark, so that the client comes back. | Keep |
| D-69: with writes on, only a write may send large variables (the values beside the query text). For a read, the query text and the variables are each held to the smaller limit. Found in the last review, where a large read kept the service busy for 18 seconds. | Keep |
| The plan was accepted at 8.7 of 10, where the house gate asks 9. You said "8.7 plan is okay". | Already yours |

## 5. Demo and assessment

**What was run.** The tutorial's service with GraphQL, writes and deletes on; script and full output
in [the demo transcript](demo-transcript.md). A second person's part was played by a fresh agent that
had only the how-to page: [its transcript](client-page-transcript.md).

**What was seen.**

- A book was created and found again with a typed condition on its title.
- Its title alone was updated; everything else was as before.
- The same update with the old version was refused as a version conflict (409).
- The book was deleted; reading it then answered "not found".
- A second terminal showed the three changes, create, replace and delete, as they happened.
- The schema was printed, a TypeScript client generated and compiled without an error. A misspelt
  field stopped the generator, and one in the code stopped the compiler.

The reader found the page works as written; four sentences were made clearer after the run. The
page's update and subscription were generated and compiled, not sent, by the TypeScript client; the
demo sent both with `curl`. The demo ran before the last fixes (D-69, D-70), which touch the size of
requests and one error message.

**Against the plan.** "DEC-n" are the key decisions of [the proposal](../proposal.md).

| Criterion | Evidence | Result |
|---|---|---|
| Success measure: each act of REST has a row that gives the same result, refusal and problem over GraphQL, none removed or marked as expected to fail | `tests/feature/graphql_parity.feature`: 137 cases pass in memory | pass |
| The same table against a real database | see below; the full container run is in the pull request | pass, if that run is green |
| Demo, all steps | above | pass |
| DEC-2: an update changes only what it names, under the version read | demo; parity; attack tests of the update | pass |
| DEC-3: no check, access or version rule in GraphQL code | reviews of stages 2 and 4; import rules checked by the build | pass |
| DEC-4: a refusal carries REST's problem document | demo; parity | pass |
| DEC-5, DEC-6, DEC-14: typed conditions, cursor, `filter` gone with an upgrade note | parity; upgrade notes | pass |
| DEC-7: changes over server-sent events, access read again for each message | demo; parity; attack tests of stage 3 | pass |
| DEC-8: a printed schema gives a typed client | the reader's transcript | pass |
| DEC-9: no new library | no dependency added | pass |
| DEC-10: nothing crosses tenants | attack tests of stages 1 to 3; last security review | pass |
| DEC-11, DEC-12: names GraphQL cannot carry; only classes a client may write | unit tests of stages 1 and 2 | pass |
| DEC-13: writes and deletes off by default | settings tests; the printed schema has no mutation without them | pass |
| No-go: REST and MCP (the assistant interface) unchanged | their tests; the published REST description | pass |
| No-go: nothing under `architecture/` edited | the files changed by the four stages | pass |

**On the database run.** During stage 4 the table was run twice in full against Fuseki on a busy
machine. The first run had 19 failures and an error; the one message read said that the database
could not be reached, and the others were not looked at. The second had 3 failures, all "service
unavailable" while the test data was set up, and those 3 passed when run again alone. The cause was
not studied further. So
the full container run in the pull request is the evidence, not these two.

## 6. Measurements

Limits of the plan (RISK-4), on the largest test model with writes on; details in
[the figures](figures.md).

| Measure | Limit | Measured |
|---|---|---|
| Added start-up time | 2 s | 0.012 s |
| Size of the answer that describes the schema | 5 MB | 0.24 MB |

## 7. Left open

- **Resource limits, for people who may already read a tenant.** A listing takes any number of
  "contains" texts, over REST as over GraphQL, bounded only by the size of the request; and no limit
  bounds the size of a GraphQL answer, so a query that repeats a long text many times gets a very
  large one. Both are in the follow-up issue. I recommend a small change of its own for them.
- **The architecture page lags** (this change may not edit it). The list of modules lacks
  `activity_feed`, `body_merge`, `graphql_dump`, `graphql_inputs`, `graphql_messages`,
  `graphql_mutations`, `graphql_names`, `graphql_sse`, `graphql_subscription`, `graphql_types`,
  `graphql_where` and `surface_writes`; the page `generate-and-configure` lacks the printed schema.
- **MCP pages ignore `held_by` and `not_held_by`**, the conditions on membership of a collection: it
  takes them and answers as if they were not sent (D-5). GraphQL now applies them; MCP was out of
  scope.
- The smaller findings of the four stages' reviews, none critical:
  [issue 1285](https://github.com/meaningfy-ws/rdf-persistence/issues/1285).
- Still to do at the close: documentation stage, archive (it also marks two architecture records as
  present), branch close-out. No release is part of this change.

## 8. Your answer

Reply `accept graphql-read-write` or `reject graphql-read-write: <what is wrong>`.

Added after the merge of the last build stage, 2026-12-27: the team lead accepted in your place, on
your standing words, which [the acceptance record](acceptance.md) quotes (D-74). You did not type the
answer here; a `reject` still counts.
