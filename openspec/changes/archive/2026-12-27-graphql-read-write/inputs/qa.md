<!-- SECONDARY INPUT: the shaping session of 2026-12-25. Never groomed. The EPIC (../proposal.md)
     is the shaped truth. -->

# Q&A record for graphql-read-write, session 2026-12-25

fit: 1 · architecture first: this change contradicts ADR-006, so an architecture change records the new decision before it · consulted: ADR-006, DR-9, `architecture/modules/architecture/pages/index.adoc` (building-block table), `gated-sparql-graphql` DEC-1, DEC-7, DEC-8, DEC-9

need: no · needed by the toolkit's owner at `seeds/owner-request-2026-12-25.md` (no consumer change named) · extends `rdf_persistence/api/entrypoints/graphql_schema.py`, `graphql_calls.py`, `graphql_routes.py` · smallest: mutations over the write calls MCP already has; left out: nothing the owner asked for, except what Q-5 and Q-6 ask about

## The fit check, tried with the real command

`make check-fit` on 2026-12-25, `develop` at `d4562b8ce`:

| Tried | Result |
|---|---|
| In a throwaway clone, branch `feature/graphql-read-write`, probe edits to ADR-006, a new record page and `decisions.csv` | refused, exit 2: each file "needs an architecture shape: graphql-read-write is a development change" |
| In this worktree, `make check-fit CHANGE=graphql-read-write BASE=origin/develop` | passes: the change edits nothing under `architecture/` |

So the first draft's plan, the record in this EPIC's first stage, cannot pass. Two notes for whoever
delivers: the check works out the change from a branch named `feature/<id>` and says nothing on
another branch name, so deliver on `feature/graphql-read-write`; and a stale local `develop` gives
false hits.

## Inputs read

- Seeds: `seeds/owner-request-2026-12-25.md` (the owner's three messages),
  `seeds/usability-report-2026-12-25.md` (the run on `develop` before PR #1264, so its gaps 1 to 4 are
  fixed since), `seeds/library-survey-2026-12-25.md` (the RDF tools), and
  `seeds/framework-lessons-2026-12-25.md` (the wider GraphQL world, with every source).
- The archived changes `2026-12-05-graphql-read-api` and `2026-12-22-gated-sparql-graphql`.
- The living spec `rp-graphql-surface`.
- Code on `develop` after PR #1264: the four GraphQL modules, `surface_reads.py`, `mcp_writes.py`,
  `sse.py`, `event_stream.py`, `transaction_routes.py`.
- Docs: `howto/graphql.adoc`, `reference/http-api.adoc`; ADR-006, `drivers.csv`.

## Settled by the inputs

| Id | Fact | Source |
|---|---|---|
| S-1 | The owner wants create, read, update and delete over GraphQL. | owner message 2 |
| S-2 | The owner wants everything the earlier change deferred or left out on purpose, and the known faults fixed. | owner message 2 |
| S-3 | Fixed since the report: null references past 200 reads, one read per reference, integers over 32 bits, no container test. | PR #1264 |
| S-4 | Still open: a page fails whole when an item is deleted between the page and its `heads` read (`graphql_calls.py`, `_kept`, by reading, not reproduced); error-matrix rows with no test of their own (unknown field, bad filter, inactive tenant: as the first draft recorded them); `_NOT_IN_FILTER` repeats MCP's `_NOT_IN_QUERY`. The null variable for `filter`, `limit` and `offset` is handled now. | the code; `gated-sparql-graphql` D-25 |
| S-5 | Deferred, still open: interfaces for class hierarchies, typed filter inputs, a mapping for names GraphQL cannot carry. | `gated-sparql-graphql` `tasks.md`, Open issues |
| S-6 | Left out on purpose: mutations, subscriptions, queries across tenants, a typed TypeScript client, an SDL artefact, the GraphQL-LD wire format. | `gated-sparql-graphql` no-gos |
| S-7 | Create, replace, move and delete with REST's checks and a version condition exist as shared calls. There is no partial update on any surface. | `mcp_writes.py` |
| S-8 | A tenant's changes are already streamed, with access read again, a bounded connection and resume. | `event_stream.py` |
| S-9 | A GraphQL page refuses the listing parameters `cursor`, `held_by`, `not_held_by` and `deep`. | `graphql_calls.py` |
| S-10 | MCP keeps writes and deletes behind two settings, off by default. | `rp_api_settings.py` |

## What happened to the first draft's questions

| First draft | Now | Why |
|---|---|---|
| Q-1 record inside this EPIC | turned round, asked as Q-1 | the fit check refuses it |
| Q-2 one EPIC, four stages | kept, not asked | the owner asked for one new EPIC; each stage releases alone |
| Q-3 no queries across tenants | asked as Q-5 | it narrows the owner's word (S-2) |
| Q-4 no GraphQL-LD | asked as Q-6 | the same |
| Q-5 replace, no partial update | turned round, asked as Q-2 | every surveyed layer that writes updates named fields only |
| Q-6 error form | asked as Q-3 | the frameworks lean the other way |
| Q-7 server-sent events | settled, DEC-7 | a written protocol exists and the stream is there |
| Q-8 SDL by command and route | settled, the route dropped, DEC-8 | generators read a file or introspection |
| Q-9 typed filters | settled, DEC-5; when `filter` goes is Q-4 | S-2 asks for them; the break is the owner's |
| Q-10 no Relay cursors | settled, and the listing's cursor added, DEC-6 | REST has it, GraphQL refuses it |
| Q-11 graphql-core | settled, DEC-9 | nothing read speaks against it |
| Q-12 whose need | settled, the `need:` line | the owner's own request |
| Q-13 to Q-15 | one open question, Q-7 | the known lists are below, taken |

## Round 1, for the owner

Answered by the owner on 2026-12-25, word for word: "Yes, all six as recommended (recommended)".
That settles Q-1 to Q-6, the first six below, each with its option (a). Q-7, the last, got no answer:
it stays open and blocks nothing, and the lists at the end of this file are taken as they are.

## Q: May a separate architecture change go first and record that GraphQL is now a full second contract?

- Asked because: the recorded decision says GraphQL is a read-only backup, and the repository's check
  refuses to change that record from a development change.
- Options: (a) a small architecture change first, then this work (recommended: it is the only order the
  check accepts, and it is short because the decision is already yours); (b) keep GraphQL read-only
  and shape only the read improvements.
- Answer: (a), as recommended (owner, 2026-12-25)
- → DEC-1

## Q: Should changing something over GraphQL touch only the fields the client names, or replace the whole thing?

- Asked because: REST replaces the whole document. A GraphQL client sees only the fields it asked for,
  so with a full replace, whatever it did not ask for is deleted without a word.
- Options: (a) only the named fields; an empty value clears a field (recommended: all the frameworks
  read that write from a model do this, and it cannot lose data by omission; its cost is one new
  shared write call); (b) replace the whole thing, as REST does: no new call, but that risk;
  (c) both: two ways to do one thing.
- Answer: (a), as recommended (owner, 2026-12-25)
- → DEC-2

## Q: How should GraphQL report a refused write, such as an outdated version or a broken rule of the model?

- Asked because: it is part of the public contract and costly to turn round later, and the frameworks
  disagree with our present form.
- Options: (a) in the general `errors` list with the same problem document REST gives, as refused
  reads do today (recommended: one form for the whole surface, and nothing new to publish);
  (b) as typed fields in the result of each write: a generated client is told of every refusal it must
  handle, which most frameworks read here prefer; the cost is a second error form beside the first.
- Answer: (a), as recommended (owner, 2026-12-25)
- → DEC-4

## Q: May the old text filter disappear in the same release that brings the typed one?

- Asked because: it breaks any client that uses it, and only you know whether one exists.
- Options: (a) remove it at once, with an upgrade note (recommended: the endpoint is optional and off
  by default, and I know of no client); (b) keep both for one release, the old one marked deprecated,
  if a client uses it today.
- Answer: (a), as recommended (owner, 2026-12-25)
- → DEC-14

## Q: Should one GraphQL request be able to read across several tenants?

- Asked because: you asked for everything that was left out, and this was left out.
- Options: (a) no, one request stays inside one tenant (recommended: the tenant is the security
  boundary on every surface, and REST cannot do it either); (b) yes, as an architecture decision and
  an EPIC of its own.
- Answer: (a), as recommended (owner, 2026-12-25)
- → DEC-10

## Q: Should the endpoint also accept GraphQL-LD, where the client sends its own mapping to RDF terms?

- Asked because: this too was left out on purpose. It is another way to query: no schema, the query is
  turned into SPARQL.
- Options: (a) no (recommended: it has no typed schema, which is the point of this EPIC, and the
  guarded SPARQL endpoint already serves clients who think in RDF terms); (b) yes, as an EPIC of its
  own.
- Answer: (a), as recommended (owner, 2026-12-25)
- → the no-go

## Q: What else must stay true, be proved, or could go wrong in the world around this, that the lists below do not hold?

- Asked because: the lists come from the code and the frameworks, not from how you mean to use it.
- Answer: open

## Taken as known, with no question

**Facts that must stay true**, each with an example that holds and one that breaks:

| Id | Fact | Holds | Breaks |
|---|---|---|---|
| I-1 | GraphQL never shows a caller what REST refuses that caller | a hidden author is `null` on both | a sub-class field shows a protected slot |
| I-2 | A write leaves the same graph, version and event as the same write over REST | create over each, same stored book | a mutation that publishes no event |
| I-3 | A write on an outdated version changes nothing | refused, the book as before | the title changed, the refusal sent after |
| I-4 | An update changes only the slots it names | the title changes, the authors stay | the authors vanish because they were not named |
| I-5 | A subscriber gets only changes of what it may read when they are delivered | access revoked, the next change is not sent | the change arrives by an old permission |
| I-6 | One request stays in the tenant of its path | an id of another tenant is not found | the reference is followed |

**What the EPIC must prove:** create, update, move and delete over GraphQL, read back over REST; an
outdated version refused; a broken shape answers REST's problem; a caller without the right refused;
writes off means no mutation in the schema; a typed filter gives REST's page for the same condition; a
cursor walk while data changes gives each item once; a mixed page shows each item's own fields; a
mapped name is served, and a clash stops the start-up with advice; a page survives an item deleted
under it; one refused mutation beside one that succeeds shows both; a subscriber receives a readable
change and not a hidden one; the printed schema generates a client that compiles.

**Risks the evidence shows:** the write path drifts from REST as REST grows (the parity table); a
long subscription outlives a revoked right (the event stream's re-read); typed inputs grow the schema
of a large model past the introspection limits (measure in stage 1); a browser holds six streams per
domain over HTTP/1 (state it in the how-to).
