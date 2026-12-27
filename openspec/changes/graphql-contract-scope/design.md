<!-- PLAN (design half). PLAN = this file + tasks.md. -->

> Derives from: [`proposal.md`](proposal.md) (EPIC `graphql-contract-scope`), DEC-1 to DEC-6.

## Context

`REC` = `architecture/modules/architecture/examples`, `PAG` = `architecture/modules/architecture/pages`,
`DOC` = `docs/modules/ROOT`.

**The architecture question.** How far does the GraphQL contract reach, and what does it leave to
REST? Answer: aggregates and what hangs on them; nine things stay on REST alone; one JSON-LD
context, no GraphQL-LD (DEC-1 to DEC-3). **Driver:** DR-9 (N-9), present; it carries no number and
none is added. **Use cases in scope:** the stages of `graphql-rest-coverage` as shaped (its
proposal, the table of five stages). **Constraints:** the No-gos; a present row is never edited;
only the owner records a reading.

**Records touched:** ADR-0021 (new), DR-9 (a second row), ADR-0020 (page wording only).

**What is known from a trial, and what is not.** The precedent `graphql-second-contract` tried the
same set of edits on a local branch
(`openspec/changes/archive/2026-12-26-graphql-second-contract/design.md`, Context): with the rows as `draft`, a new
decision page, its navigation line and a pointer in the older record, `make check-records`,
`check-fit` and `check-docs` pass; `make check-integrity` fails until the lines of D-4 exist, then
passes; with the rows `planned` and no reader, `check-records` asks for `read_by` and `read_on`.
This plan was not tried: the planning worktree has no environment. One thing differs from the
precedent and is untried: a `shapes` cell with two ids, which `check_records.py` reads by
splitting the cell on spaces. Tasks 1.1 and 1.2 run the checks, and the error matrix says what to
do if the cell is refused.

## Decisions

### D-1 The rows wait for the owner as drafts

A planned row must name its reader and the day, which no agent may write. So the tasks add both
rows as `draft`, on which the checks pass, and the owner's step (task 1.3) makes them `planned`.
The two rows, complete:

```csv
ADR-0021,The GraphQL contract covers aggregates and what hangs on them,draft,graphql-rest-coverage,,,reviewed,Read by the owner on the architecture page,L2,decisions/adr-021-graphql-contract-scope.adoc,
DR-9,"<the title of the present DR-9 row, unchanged>",draft,graphql-rest-coverage,,,reviewed,Read by the owner on the architecture page,consumer need N-9,ADR-0020 ADR-0021,SH-2,
```

The first goes last in `REC/decisions.csv`; the second directly under the present DR-9 row in
`REC/drivers.csv`. The delivery pull request does not merge while a row is `draft`. Not: `planned`
rows with the owner's name filled in by the builder; its cost is a reading nobody made.

### D-2 Every new sentence is true before and after `graphql-rest-coverage`

That change may edit nothing under `architecture/`; its archive flips the rows, not the pages. So
no new sentence says "planned", "not yet" or what GraphQL serves today; the status paragraph points
to `howto/graphql.adoc` for that. A sentence on what GraphQL can do has "the contract" as its
subject ("the contract covers comments"), never "GraphQL", "the endpoint" or "the service" ("the
service publishes a context"): the contract is decided, the endpoint is built in stages.

### D-3 What ADR-021 says, word for word

File `PAG/decisions/adr-021-graphql-contract-scope.adoc`. `<today>` is the day of the edit. The
date in the status line is the day the owner accepted this text (`inputs/qa.md`, the open
question). No task starts before that answer; if it comes on a later day than 2026-12-27, the lead
corrects the date here and in D-5 before task 1.1. The page, complete:

```asciidoc
= ADR-021: The GraphQL contract covers aggregates and what hangs on them
:description: What the GraphQL contract covers beyond one aggregate, how an answer is read as RDF, and what stays on REST, not GraphQL.
:page-quadrant: explanation
:page-checked: <today>

Status: *Accepted* (owner, 2026-12-27). It widens
xref:decisions/adr-020-graphql-second-contract.adoc[ADR-020]: everything that record decides stands. The
change `graphql-rest-coverage` builds what this record adds, and the contract is complete when that change
is archived. What the endpoint serves today is in
xref:ROOT:howto/graphql.adoc[Read aggregates over GraphQL].

== Context

xref:decisions/adr-020-graphql-second-contract.adoc[ADR-020] made GraphQL a full API "for aggregates". A
user also works with what hangs on an aggregate: its history, its comments, who holds it, what refers to
it, and the search that finds it. Under ADR-020 alone a client goes to REST for these, so it needs two
APIs for one screen. Before this record, nothing said what the contract leaves to REST, so a client could
not tell a gap from a decision. The driver is N-9.

== Decision

The contract covers aggregates and what hangs on them:

* the aggregate itself, as ADR-020 decides, with the move of every class under a workflow and the delete
  of a collection with its members;
* what a caller may do with an aggregate: the actions the server allows and the roles the caller holds;
* the context of an aggregate: its history, the moves and the assignments made, what refers to it, the
  collections that hold it, its members and its comments;
* the work on an aggregate: comment, reply, assign, take and drop, and the list of who can be assigned;
* finding an aggregate: lookup by label and search across classes;
* the document of a file and the address of its content, without the bytes.

Under the contract, nine things stay on REST, not GraphQL:

. file bytes, up and down;
. the dump and the restore of a tenant;
. the RDF representations and JSON-LD bodies;
. the streamed listing;
. the public model documents;
. listing and creating tenants;
. the whole replace of a document, and the write that ignores the version;
. tenant administration and grants;
. the atomic batch.

To offer one of the nine in the contract takes a new decision. What is on neither list, as the prefix
registry and an upload handshake, is not decided here.

The contract has no GraphQL-LD: no query written with a JSON-LD context and no RDF wire format. Beside
that, the contract includes one published JSON-LD context for the field names of the aggregate types.
Under the contract, an aggregate object that selects `id` can be read as JSON-LD with that context; the
answer itself does not change.

== Consequences

[cols="1,1",options="header"]
|===
|What the contract decides |Its cost

|The contract gives what hangs on an aggregate through the calls REST uses, and refuses what REST refuses
|Each family of fields is one more thing to keep equal to REST

|Nine things stay on REST, not GraphQL
|A client that needs one of them keeps a REST call

|The contract includes a JSON-LD context and leaves the answer plain JSON
|The contract covers the aggregate object, not the whole answer; a client that wants RDF applies the context itself

|The contract still leaves out GraphQL-LD
|A client that needs a query in RDF terms uses the gated SPARQL endpoint
|===

== Alternatives weighed

The contract stays at aggregates::
Not taken: a client would need REST on every screen that shows history, comments or search.

The contract covers everything REST does::
Not taken: bytes and streams do not fit one JSON answer, tenant administration carries the highest
access risk, and nobody asked for it.

`@context` inside the answer::
Not taken: a GraphQL answer has a fixed form.

== Confirmation

The owner's reading confirms the decision. The parity table that `graphql-rest-coverage` names as its
success measure confirms the contract.

== Sources

`graphql-contract-scope` DEC-1 to DEC-3; `graphql-rest-coverage` DEC-1, DEC-4 and DEC-12.
```

### D-4 Each edited source file has its decision line on the delivery branch

`make check-integrity` accepts a change under `architecture/` only from a line that the delivery
branch itself adds; this file will already be on `develop` and does not count. So the task that
edits a file adds its line, full path and all, to `evidence/decisions-log.md` under
`## Delivery decisions`:

| Path under `architecture/modules/architecture/` | Line | Task |
|---|---|---|
| `examples/decisions.csv` | `D-1 <path>: ADR-0021 added` | 1.1 |
| `pages/decisions/adr-021-graphql-contract-scope.adoc` | `D-3 <path>: new page` | 1.1 |
| `pages/decisions/adr-020-graphql-second-contract.adoc` | `D-5 <path>: ADR-0020 wording only` | 1.2 |
| `pages/decisions/index.adoc` | `D-5 <path>: the lines of ADR-020 and ADR-021` | 1.2 |
| `examples/drivers.csv` | `D-1 <path>: DR-9, a row beside the present one` | 1.2 |

### D-5 The other places, word for word

| Place | New text |
|---|---|
| ADR-020, a new last sentence of the status paragraph (after `…[Read aggregates over GraphQL].`) | `Widened by <ADR-021>: the contract also covers what hangs on an aggregate, and nine things stay on REST, not GraphQL.` |
| `PAG/decisions/index.adoc`, the ADR-020 row, second cell | `GraphQL is a full API for aggregates beside REST, of equal standing, off by default. Narrows ADR-006 and D-1; widened by <ADR-021>.` |
| `PAG/decisions/index.adoc`, new last row | `<ADR-021>`; `The GraphQL contract covers aggregates and what hangs on them; nine things stay on REST, not GraphQL; one JSON-LD context, no GraphQL-LD. Widens ADR-020.`; `Accepted (owner, 2026-12-27)` |
| `DOC/nav.adoc`, after the ADR-020 line | `** xref:architecture:decisions/adr-021-graphql-contract-scope.adoc[ADR-021: The GraphQL contract covers aggregates and what hangs on them]` |
| `DOC/pages/questions.adoc`, a new question after "Is GraphQL a backup of the REST API?" | `*What does GraphQL leave to REST?*::` `By decision, nine things: file bytes, the dump and the restore of a tenant, the RDF representations, the streamed listing, the public model documents, listing and creating tenants, the whole replace of a document, tenant administration and the atomic batch. See <ADR-021>; what the endpoint serves today is in <Read aggregates over GraphQL>.` |

`<ADR-021>` is a link: `xref:decisions/adr-021-graphql-contract-scope.adoc[ADR-021]` under `PAG`,
`xref:architecture:decisions/adr-021-graphql-contract-scope.adoc[ADR-021]` under `DOC`.
`<Read aggregates over GraphQL>` is `xref:howto/graphql.adoc[Read aggregates over GraphQL]`, as in
the question above it. In ADR-020 nothing else changes, its description, its Decision and its
consequence table included: they say what was decided then, and "leaves out GraphQL-LD" still
holds. `:page-checked:` moves to the day of the edit on each edited page that has it.

Left as they are, because they stay true: the building-block row of `PAG/index.adoc` ("ADR-020
decides the contract: a full API beside REST") and the log row D-1 of
`docs/modules/ROOT/pages/architecture/open-decisions.adoc`, which is not this plan's D-1. A reader goes
from there to ADR-020 and on to ADR-021.

### D-6 The manual checks are scenarios

The demo, INV-1, INV-3 and the owner's reading are the `@manual` scenarios of
`features/graphql-contract-scope.feature`; no test runner binds them. The lead runs the first three
in task 1.3, step 1, on the site built with `make build-docs`; the last one is the owner's step.

## Algorithm / approach

Two writing tasks, one review, then the owner's step, in one pull request. Every step can be
repeated: a second run finds the row or the sentence already there.

## Invariants

*Search S*, for the subjects of D-2, run once the files of the task are staged with `git add`:
`git diff --cached origin/develop -- architecture docs/modules/ROOT | grep -n -i -E '^\+.*(graphql|endpoint|service|context) (serves|publishes|covers|offers|gives|includes|has|writes|reads)'`.
The hits expected and allowed are the pointers to the how-to page, "what the endpoint serves today":
one after task 1.1, in the status paragraph of ADR-021, and a second after task 1.2, in the new question.
INV-1 is about a sentence that says what GraphQL offers; a sentence about a user, a client or an
alternative not taken is outside it.

| Id | Invariant | Kind | Example | Write paths that can break it | Home | Test |
|---|---|---|---|---|---|---|
| INV-1 | No sentence this change adds that says what GraphQL offers has GraphQL, the endpoint, the service or the context as its subject: its subject is the contract | state | holds: "the contract covers comments"; breaks: "the service publishes a context" | create: ADR-021, the new question; update: the ADR-020 pointer, the decisions page; replace: none; delete: none; bulk or import: none; internal: none | pages | builder, by reading and by search S: 1.1 for create, 1.2 for update; then the `@manual` scenario "no sentence claims what is not built" |
| INV-2 | ADR-020 decides what it decided | state | holds: one sentence added to the status paragraph; breaks: its Decision or its table edited | create: none; update: ADR-020; replace: none; delete: none; bulk or import: none; internal: none | page of ADR-020 | builder, 1.2: `git diff` of the page shows the pointer and the date only |
| INV-3 | The things that stay on REST alone are the same nine in ADR-021, in the new question and in `graphql-rest-coverage` DEC-4 | state | holds: nine items, each found in the other two; breaks: the question names eight, or adds the prefix registry | create: ADR-021, the new question; update: none; replace: none; delete: none; bulk or import: none; internal: none | ADR-021, the numbered list | builder, 1.2: counts the three lists side by side; then the `@manual` scenario "the same nine things" |

The new question shortens four items ("file bytes", "the RDF representations", "the whole replace of a
document", "tenant administration"); each is still one of the nine.

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| `graphql-rest-coverage` is no longer open at delivery | The lead looks for the folder `openspec/changes/graphql-rest-coverage/` on `develop` before task 1.1 and again before the owner reads; `make check-records` sees it only once the rows are `planned` | Stop; the lead asks the owner |
| `make check-records` refuses the `shapes` cell with two ids | task 1.2, its done-when | Stop; the lead asks the owner. No other form of the cell is tried |
| A row is changed after the owner's reading | `make check-records` asks for a new reading | The owner repeats task 1.3, steps 4 to 5 |
| The owner asks for another wording | the owner says so on the open question, or at task 1.3 | Change the text here and on the page, then task 1.3 |
| An `architecture/` file has no line in the log | `make check-integrity` names it | Add the line of D-4 |
| `make check-docs` asks for something this plan does not name (an alias, an index line) | task 1.1 or 1.2 | Do what the message asks, as ADR-020 has it, and log it as a delivery decision; if it needs a file outside D-4 and D-5, stop and ask the lead |

## Risks / Trade-offs

- **RISK-1**, accepted in the proposal: the contract is recorded and `graphql-rest-coverage` is
  dropped. `make check-records` then fails.
- **RISK-2**, mitigated by D-2: a reader takes the decision for a built feature. The status
  paragraph points to what is served today.
- **RISK-3**, accepted in the proposal: a stage is dropped and the record covers more than is built.
- **RISK-4** The owner's reading comes late and holds the PLAN of `graphql-rest-coverage`. Accept:
  the lead asks for it the day the review closes; nothing else waits.

## Open Questions

One, the proposal's: the owner's answer on the text of D-3. No task starts before it.
