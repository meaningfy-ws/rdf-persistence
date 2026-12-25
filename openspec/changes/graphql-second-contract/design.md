<!-- PLAN (design half). PLAN = this file + tasks.md. -->

> Derives from: [`proposal.md`](proposal.md) (EPIC `graphql-second-contract`), DEC-1 to DEC-5.

## Context

`REC` = `architecture/modules/architecture/examples`, `PAG` = `architecture/modules/architecture/pages`,
`LOG` = `docs/modules/ROOT/pages/architecture/open-decisions.adoc`.

**The architecture question.** Is GraphQL the backup of REST or a full API beside it? Answer: a full
API, of equal standing (DEC-1). **Driver:** DR-9 (N-9), present; it carries no number and none is
added. **Use cases in scope:** the requirements of `openspec/specs/rp-graphql-surface/spec.md` as
built, and the parity rows of `graphql-read-write` as planned; `evidence/walkthrough.md` traces them.
**Constraints:** the No-gos; a present row is never edited; only the owner records a reading.

**Records touched:** ADR-0020 (new), DR-9 (a second row), ADR-0006 (page wording only).

**What a trial showed** (a local branch, deleted, 2026-12-25): with the rows of D-1 as `draft`, the
new page, its navigation line and the pointer in ADR-006, `make check-records`, `check-fit` and
`check-docs` pass. `make check-integrity` fails until the lines of D-4 exist, then passes. With the
rows `planned` and no reader, `check-records` asks for `read_by` and `read_on` on both rows.
`llms.txt` does not change.

## Decisions

### D-1 The rows wait for the owner as drafts

A planned row must name its reader and the day, which no agent may write. So the tasks add both rows as `draft`, on
which the checks pass, and the owner's step (task 1.4) makes them `planned`. The two rows, complete:

```csv
ADR-0020,GraphQL is a full API beside REST,draft,graphql-read-write,,,reviewed,Read by the owner on the architecture page,L2,decisions/adr-020-graphql-second-contract.adoc,
DR-9,"<the title of the present DR-9 row, unchanged>",draft,graphql-read-write,,,reviewed,Read by the owner on the architecture page,consumer need N-9,ADR-0020,SH-2,
```

The first goes last in `REC/decisions.csv`; the second directly under the present DR-9 row in
`REC/drivers.csv`. The delivery pull request does not merge while a row is `draft`. Not: `planned` rows with the owner's name
filled in by the builder; its cost is a reading nobody made.

### D-2 Every new sentence is true before and after `graphql-read-write`

That change may edit nothing under `architecture/`; its archive flips the rows, not the pages. So no
page says "planned", "not yet" or what GraphQL serves today; each points to `howto/graphql.adoc` for
that. The status line of ADR-020 reads:

> Status: *Accepted* (owner, 2026-12-25). It narrows ADR-006: the REST half of that record stands. The
> change `graphql-read-write` builds this contract, and the contract is complete when that change is
> archived. What the endpoint serves today is in "Read aggregates over GraphQL".

A sentence on what GraphQL can do has "the contract" as its subject ("the contract covers writes"),
never "GraphQL" or "the endpoint" ("GraphQL writes"): the contract is decided, the endpoint is built
in stages. `ADR-006` and the quoted title are links (`xref:decisions/adr-006-api-contract.adoc`,
`xref:ROOT:howto/graphql.adoc`).

### D-3 What ADR-020 says

File `PAG/decisions/adr-020-graphql-second-contract.adoc`; title `ADR-020: GraphQL is a full API
beside REST`; header as in ADR-019 without `:page-aliases:`; description `Why GraphQL is a full API for aggregates
beside REST, of equal standing, and what that costs a client.`; sections in this order:

| Section | Content |
|---|---|
| Context | ADR-006 kept GraphQL as a backup for deep nested reads; the owner now asks for "a serious second" API next to REST; the driver is N-9 |
| Decision | GraphQL is a full API for aggregates, of equal standing with REST. The contract covers reads, writes, subscriptions and a published schema. A deployment switches it on; it is off by default. REST does not change |
| Consequences | The table below, word for word; then how the contract meets N-9: it is published as a schema; it reports a refusal as REST's problem document in `errors`; it requires the version the client read for update, delete and move |
| Alternatives weighed | The two of the proposal, with their reasons |
| Confirmation | "The owner's reading confirms the decision. The parity table that `graphql-read-write` names as its success measure confirms the contract." |
| Sources | `graphql-second-contract` DEC-1; `graphql-read-write` DEC-2, DEC-4 and DEC-10; log row D-1 |

The consequence table of ADR-020, the proposal's four rows worded by D-2:

| What the contract decides | Its cost |
|---|---|
| The contract lets an update change only the fields the client names | It differs from REST, which replaces the whole document |
| The contract reports a refused write in the `errors` list, with REST's problem document | A generated client gets no typed refusal |
| The contract keeps one request inside one tenant | A client that needs two tenants sends two requests |
| The contract leaves out GraphQL-LD | A client that thinks in RDF terms uses the gated SPARQL endpoint |

### D-4 Each edited source file has its decision line on the delivery branch

`make check-integrity` accepts a change under `architecture/` only from a line that the delivery
branch itself adds; this file will already be on `develop` and does not count. So the task that edits
a file adds its line, full path and all, to `evidence/decisions-log.md` under `## Delivery decisions`:

| Path under `architecture/modules/architecture/` | Line |
|---|---|
| `examples/decisions.csv` | `D-1 <path>: ADR-0020 added` |
| `examples/drivers.csv` | `D-1 <path>: DR-9, a row beside the present one` |
| `pages/decisions/adr-020-graphql-second-contract.adoc` | `D-3 <path>: new page` |
| `pages/decisions/adr-006-api-contract.adoc` | `D-5 <path>: ADR-0006 wording only` |
| `pages/decisions/index.adoc` | `D-5 <path>: the lines of ADR-006 and ADR-020` |
| `pages/index.adoc` | `D-5 <path>: the GraphQL building block` |

### D-5 The other places, word for word

| Place | New text |
|---|---|
| ADR-006, end of the status paragraph | `Narrowed again by <ADR-020>: GraphQL is no longer the backup but a full API beside REST.` |
| `PAG/decisions/index.adoc`, ADR-006 | `... by negotiation; GraphQL was the backup until <ADR-020>. Log row D-1, narrowed and widened by ADR-005.` |
| `PAG/decisions/index.adoc`, new last row | `<ADR-020>`; `GraphQL is a full API for aggregates beside REST, of equal standing, off by default. Narrows ADR-006 and D-1.`; `Accepted (owner, 2026-12-25)` |
| `PAG/index.adoc`, building block | name `GraphQL, the second API beside REST, over the same schema and context`; status `built`; text `The endpoint is built, off by default; <Read aggregates over GraphQL> says what it serves today. <ADR-020> decides the contract: a full API beside REST.`; need `N-9` |
| `LOG`, row D-1, column "Now", at the end | `; narrowed by <ADR-020>` |
| `questions.adoc`, in the answer to "Which API contract does the toolkit serve?" | `A read-only GraphQL endpoint can be switched on` becomes `A GraphQL endpoint can be switched on`; `See <ADR-006>` becomes `See <ADR-006> and <ADR-020>` |
| `questions.adoc`, a new question after it | `*Is GraphQL a backup of the REST API?*::` `No: by decision it is a full API beside REST, of equal standing. See <ADR-020>; what it serves today is in <Read aggregates over GraphQL>.` |
| `nav.adoc`, after ADR-019 | `** xref:architecture:decisions/adr-020-graphql-second-contract.adoc[ADR-020: GraphQL is a full API beside REST]` |

`<…>` is a link: `xref:decisions/…` under `PAG`, `xref:architecture:decisions/…` under `docs/`. In
ADR-006 nothing else changes, its description and its Decision section included: they say what was
decided then. `:page-checked:` moves to the day of the edit on each page that has it.

### D-6 The manual checks are scenarios

The demo, INV-1 and the owner's reading are the `@manual` scenarios of
`features/graphql-second-contract.feature`; no test runner binds them. The lead runs the first three
in task 1.4, step 1; the last one is the owner's step.

## Algorithm / approach

Three writing tasks, one review, then the owner's step, in one pull request. Every step can be
repeated: a second run finds the row or the sentence already there.

## Invariants

*Search P*: `git grep -n -i -E 'backup|read-only' -- architecture`.

| Id | Invariant | Kind | Example | Write paths that can break it | Home | Test |
|---|---|---|---|---|---|---|
| INV-1 | No sentence under `architecture/` with GraphQL or the endpoint as its subject says that it writes, subscribes or publishes a schema | state | holds: "the contract covers writes"; breaks: "GraphQL writes aggregates" | create: ADR-020; update: the building block, the decisions page; replace: none; delete: none; bulk or import: none; internal: none | pages | builder, by reading: 1.1 for create, 1.2 for update; then the `@manual` scenario "no sentence claims what is not built" |
| INV-2 | The REST half of ADR-006 reads as before | state | holds: one sentence added; breaks: its Decision section edited | create: none; update: ADR-006; replace: none; delete: none; bulk or import: none; internal: none | page of ADR-006 | builder, 1.2: `git diff` of the page shows the pointer and the date only |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| `graphql-read-write` is no longer open at delivery | The lead looks for the folder `openspec/changes/graphql-read-write/` on `develop` before task 1.1 and again before the owner reads; `make check-records` sees it only once the rows are `planned` | Stop; the lead asks the owner |
| A row is changed after the owner's reading | `make check-records` asks for a new reading | The owner repeats task 1.4 |
| The owner asks for another wording | the owner says so before task 1.4 | Change the text, then task 1.4 |
| An `architecture/` file has no line in the log | `make check-integrity` names it | Add the line of D-4 |
| Search P finds a GraphQL line outside ADR-006, ADR-020 and the decisions-page line of ADR-006 | task 1.2 | On a page: the words that call it a backup or read-only become `the second API beside REST (<ADR-020>)`, and the log gets `D-5 <path>: GraphQL wording only`. In a `present` table row: stop; the lead asks the owner |

## Risks / Trade-offs

- **RISK-1**, accepted in the proposal: the contract is recorded and `graphql-read-write` is dropped.
  `make check-records` then fails.
- **RISK-2**, mitigated by D-2: a reader takes the decision for a built feature. The status line and
  the building block point to what is served today.
- **RISK-3** The owner's reading comes late and holds `graphql-read-write`. Accept: the lead asks for
  it the day the review closes; nothing else waits.

## Open Questions

None.
