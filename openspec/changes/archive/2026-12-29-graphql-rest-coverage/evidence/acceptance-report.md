# Acceptance report: GraphQL covers most of the REST API (`graphql-rest-coverage`)

Written 2026-12-29 on `develop` at `6ad40c683`, after the last build stage. **Every criterion passes, with
the exceptions named in rows 6, 12 and 14** of section 5.

## 1. In short

The toolkit offers GraphQL (a query language for web clients) beside its ordinary web interface, REST.
Until now GraphQL could read, list, change and follow documents, and a client had to go back to REST for the
rest: who changed a document, its comments, handing it to a colleague, search, or which buttons to show. Now a
client does all of that over GraphQL alone, except sending and fetching the bytes of a file and the few things
that stay on REST, a list the lead drew up and you confirmed (ADR-021). Access rules, checks and refusals are
those of REST. A document read over GraphQL can also be turned into RDF.

## 2. What was done

- Stage 1, everything REST allows on one document: which actions are allowed, moves of a document the
  service writes, deleting a collection with its members, the record of a file.
  [PR 1323](https://github.com/meaningfy-ws/rdf-persistence/pull/1323)
- Stage 2, what stands around a document: history, moves, assignments, what refers to it, collections,
  members, comments. [PR 1345](https://github.com/meaningfy-ws/rdf-persistence/pull/1345)
- Stage 3, working together: comment, reply, assign, take, drop, and who can be assigned.
  [PR 1357](https://github.com/meaningfy-ws/rdf-persistence/pull/1357)
- Stage 4, a search box: lookup by label and search by text, each hit leading to its document.
  [PR 1365](https://github.com/meaningfy-ws/rdf-persistence/pull/1365)
- Stage 5, a published JSON-LD context, the file that lets a client read an answer as RDF.
  [PR 1367](https://github.com/meaningfy-ws/rdf-persistence/pull/1367)

## 3. How it was done

GraphQL calls the code REST calls and decides nothing itself. One table of tests, the parity table, does each
act over both and compares what is stored, answered and refused. A separate tester attacked the riskiest part
of each stage. Three reviews read each of the first four stages, and three read the last one together with
the whole change.

## 4. Decisions to vet

"D-n" are entries of [the decisions log](decisions-log.md) and of [the design](../design.md).

| Decision and its consequence | Recommendation |
|---|---|
| D-8, D-10: the toolkit keeps its new `rp...` field names and `Rp...` type names for itself. With GraphQL on, a model that uses one of them does not start until it states another name; the upgrade notes list them. | Keep |
| D-2, D-29: over the assistant interface (MCP), a move that was stored but cannot be read back is now answered as stored; before, it was reported as refused. | Keep |
| D-39: a class with a required part that has nothing to send can be created over REST, not over GraphQL. Such a model is rare. | Keep |
| D-64: if a collection holds a member of a class that is not served, the whole list of members fails, as on REST. | Keep |
| D-66, D-102: a list or a search counts as one read in a request's budget, whatever the service reads to answer it, and one request may hold ten of them by default. Each search reads through the tenant's data; the how-to advises a lower number for large tenants. | Keep |
| D-74, D-84: a comment that is stored is answered as stored, even if reading it back fails; if the answer is too large to send, the client gets an error that says "applied" and names the comment. | Keep |
| D-97: a list can still be ordered by date of creation or change, although those fields left the documents. | Keep |
| D-110: three rare cases in which the RDF of a document is refused or differs from REST's are named on the page, not removed. | Keep |

You decided these yourself while it was built: a move only where REST offers it (D-55), who is asking and
whether names were read (D-56), assignees see comments for their role (D-77), and four always-empty fields
removed (D-91). Before the building you accepted the short names `allowed_actions`, `held_roles` and
`content_url`, which can stop a start-up (OQ-4), and the extra reads they cost in a list (OQ-2).

## 5. Demo and assessment

**What was run.** On 2026-12-29, on the test library with GraphQL, its writes and its deletes on, against a real
Fuseki (the graph database). The [demo](demo-transcript.md) went through one GraphQL client; its people and data
were set up before, over REST, and the sign-in service and the file store were stand-ins. Then a fresh agent,
which had not seen this change, [read a book as RDF](rdf-reader-transcript.md) from the how-to page.

**What was seen.**

- An editor opened a book, saw the allowed actions, who changed it and what refers to it.
- A reviewer wrote a comment for reviewers only. The author, reading the same book, did not see it.
- The editor took the book, handed it to someone from the list of assignable people, and found it again
  through search with its title in the same request.
- A librarian deleted a shelf with its two members; all three were gone.
- The 11 steps gave no error, and all 15 requests went to the GraphQL address.
- The reader got 22 facts (triples) about the book, its author and its parts; each is also in REST's RDF.

This was the second run of the demo. In the first, the reviewer did not see their own comment, because the
set-up defined the role "reviewer" twice; section 7 names what that showed. The reader's first query was refused
for its depth, and the reader also looked at the service's schema, which the scenario did not foresee.

**Against the plan.** "DEC-n" are the key decisions of [the proposal](../proposal.md).

| # | Criterion | Evidence | Result |
|---|---|---|---|
| 1 | Success measure: of 46 REST capabilities, 22 covered and 3 partly, and what the caller may do with a document (allowed actions, held roles) | the parity table and the plan's count, read again by an independent checker | pass |
| 2 | Each capability added has a parity row with the same result and the same refusal | `tests/feature/graphql_parity.feature`, in memory and against Fuseki; gates below | pass |
| 3 | Not reached by a forbidden way: no row removed, none marked as expected to fail, none counted in memory only | the same file: 202 lines added, none removed | pass |
| 4 | No access, validation or version decision in a GraphQL module (DEC-6) | the reviews of each stage and of the whole change | pass |
| 5 | Demo, all steps, with no REST call | [demo](demo-transcript.md) | pass |
| 6 | A document of an answer can be read as RDF (DEC-12) | [the reader](rdf-reader-transcript.md); 8 parity rows | pass, within the limits of D-108 and D-110; the reader used the schema beside the page |
| 7 | What stays on REST stays there: the list of DEC-4, prefixes and the upload handshake | the schema has no field for them | pass |
| 8 | Comments and assignments come with the write switch, deletes with the delete switch; no new setting or limit (DEC-5, DEC-11) | settings unchanged; schema tests | pass |
| 9 | History, comments and the like are fields of their own, and typed hits count in the budget (DEC-7, DEC-8) | the schema; parity | pass |
| 10 | A class the service writes gets its move, where REST offers it, and no create or update (DEC-9); a file's record has an update and a delete | schema tests of stage 1 | pass |
| 11 | The faults of issue 1285 that DEC-10 names are repaired first | stages 1 and 2 | pass |
| 12 | REST and MCP do not change | their tests; the changelog | pass, but for D-56 and D-77, which you asked for (with D-77 a refused delete can also name such a comment, D-79), and MCP's answer to a stored move, a repair in the accepted plan (D-2) |
| 13 | Nothing under `architecture/` edited, no new dependency, no new store query | the files the stages changed | pass |
| 14 | No breaking change | the upgrade notes | pass, but for D-55 and D-91, which you asked for, the three short names, which you accepted (OQ-4), and the reserved `rp...` and `Rp...` names of the accepted plan (D-8, D-10) |

**The gates.** On `52a72b11c`: `make check-all`, run in two halves, passed (15,878 unit, 837 feature and 3,095
generator tests; 8 tests skipped there for want of a tool were run apart and passed). On `9ea7ad81a`:
`make test-containers` passed (920 tests, the parity table among them). That commit had one red unit test,
repaired in `52a72b11c`; only that test and the decisions log changed between the two (D-114). An earlier
container run of the stage had one red, a Zitadel test that reads a search filled with a delay; it passed in the
later run.

**The check.** An independent checker read this report against its sources and ran no test. It found no defect
hidden behind a pass, and several statements that were wrong or too strong; they are corrected.

## 6. Measurements

| Measure | Before | Target or limit | Now |
|---|---|---|---|
| REST capabilities covered over GraphQL, of 46 | 5, and 4 partly | 22, and 3 partly | 22, and 3 partly |
| Size of the answer that describes the schema | 239,833 bytes | 10,485,760 bytes, the limit of an answer | 276,849 bytes |

Method and further figures: [figures](figures.md).

## 7. Left open

- **Found by the demo, not looked into further:** the access rules accept a role that is defined twice, and then
  treat it unevenly: the person may comment, but does not count as holding the role. The loader of the policy
  file is documented to refuse this; rules made in code are not checked.
- **The how-to page has gaps, no error:** no example of a hand-over; the list of assignable people does not say
  that it shows granted roles, not held ones; the RDF section does not name the depth limit, show a text
  with languages, or say that an empty field gives no fact.
- **You already decided, not on `develop` yet:**
  - an assignee who may modify a document can hand it to another person (D-100, issue 1324);
  - the model check refuses a comment class with an address of its own (D-50, issue 1324);
  - GraphQL and MCP refuse an update that makes a document larger than REST accepts (D-58);
  - a write that was stored is no longer reported as failed. Until then, a client that repeats such a create
    can store it twice (D-30, [PR 1337](https://github.com/meaningfy-ws/rdf-persistence/pull/1337)).
- **Probably still open, by reading only:** the assistant's move tool may still move a document whose move REST
  does not offer; D-55 closed this for GraphQL (issue 1324).
- The smaller findings of all reviews, none critical, are in
  [issue 1324](https://github.com/meaningfy-ws/rdf-persistence/issues/1324).
- No client has used the new fields yet: the order of the stages rests on the toolkit's own React layer, not on
  a consumer's stated need (DEC-2).
- Still to do: the acceptance, the documentation step, the archive and the clean-up of the branch. No
  release is part of this change.

## 8. Your answer

Reply `accept graphql-rest-coverage` or `reject graphql-rest-coverage: <what is wrong>`. Without an answer,
the next session of the lead applies your standing acceptance of 2026-12-20 ("Merge whatever possible, accept
all, and execute next via bot"); a `reject` still counts afterwards.
