<!-- Parents: openspec/specs/rp-graphql-surface; driver DR-9; ADR-006 (API contract); the archived
     change gated-sparql-graphql (its no-gos and open issues are this EPIC's scope).
     Seeds and questions: inputs/qa.md, inputs/seeds/. -->

# EPIC: GraphQL as a full contract: writes, typed reads, subscriptions

**Golden-thread parent:** capability `rp-graphql-surface`, driver DR-9, ADR-006 and ADR-020, the
record `graphql-second-contract` adds.

**Starts after:** `graphql-second-contract` archived, the architecture change (DEC-1). Until
then this EPIC has no `design.md`, `tasks.md` or spec deltas.

**Extends:** `rdf_persistence/api/entrypoints/graphql_schema.py`, `graphql_calls.py`,
`graphql_routes.py`, `graphql_bounds.py`; reuses `mcp_writes.py`, `surface_reads.py` and
`rdf_persistence/events/services/event_stream.py`.

## Why

**The situation as it is** (`develop` after PR #1264). A deployment can switch on one GraphQL
endpoint per tenant, built from the model at start-up. It reads well: one aggregate, a page, and
references followed in batches, under the same access rules as REST. It stops there:

- It writes nothing. A GraphQL client needs REST for every create, change, move and delete, though
  the calls that write with REST's checks already exist for MCP.
- Its filter is a list of name and value strings, so a typing mistake is found at run time, and it
  refuses part of what a REST listing takes: the cursor, the collection conditions.
- A page of a parent class shows only the parent's fields, never those of the sub-classes on it.
- A model with a name GraphQL cannot carry stops the start-up, and the model has no way round it.
- A client polls for changes, and there is no schema file from which to generate a typed client.
- One known fault remains in the page read: an aggregate deleted while its page is being read makes
  the whole page fail (`graphql_calls.py`, `_kept`).

This was the decision of the first change, not an accident: ADR-006 calls GraphQL a read-only
backup. The owner now wants create, read, update and delete over it, with everything that was
deferred or left out, and the known faults fixed (`inputs/seeds/owner-request-2026-12-25.md`).

## Appetite

**VERY LARGE**, four stages, each releasable alone. It cuts across one surface: its read schema, a
new write path, a subscription path and a published contract. It adds no store query, no access rule
and no listing condition.

## Kind

`development`: it extends one existing surface in the existing layers, with its tests and docs.

## Solution outline

**How it should be.** A consumer that switches GraphQL on gets, from its model alone, a contract
that does for aggregates what REST does. Whatever GraphQL refuses, REST refuses, for the same reason;
whatever it writes is stored as REST would store it. Four stages:

1. **Complete reads.** Each served class has a typed `where` and `orderBy` with every condition a
   REST listing takes, and pages by the listing's cursor as well as by offset. A parent class is an
   interface, so each item on a mixed page shows its own fields. A name GraphQL cannot carry is
   served under a mapped name. The remaining faults are fixed.
2. **Writes.** Each concrete served class has mutations to create, update and delete it, and to move
   it where it has a workflow. Inputs are typed from the model. Update, delete and move need the
   version the client read. Writing is switched on by the deployment, apart from reading.
3. **Subscriptions.** A client follows the changes of a tenant over server-sent events, fed by the
   event stream the toolkit already has, and reads the changed aggregate in the same message.
4. **A published contract.** A command prints the schema as SDL, and a how-to generates a typed
   client from it with a standard tool.

**Success measure.** Input: a parity table in the tests, one row per aggregate operation REST serves
(read one; list with each condition, sort and cursor; create; replace; delete; move; follow changes).
Each row runs over REST and over GraphQL on the same model and data, in memory and against the store
container; it extends `tests/feature/surface_parity.feature`. REST's replace is compared with a
GraphQL update that names every slot. Baseline today: read-one passes; list passes without the
cursor, `held_by`, `not_held_by` and `deep`; every other row has no GraphQL side. Target: each row has
the same stored result, the same refusal and the same problem document. Not allowed as a way to reach
it: a GraphQL-only path that skips a check REST makes; an access decision in a GraphQL module;
removing a row; marking a row `xfail`.

**Demo.** On the tutorial model, with GraphQL and its writes on: create a book; read it back with a
typed filter; update only its title and see that the rest is unchanged; repeat with the old version
and see the refusal; watch the change arrive on a subscription in a second terminal; delete the book;
then print the schema, generate a TypeScript client from it and compile it.

## Key decisions

The lessons (L-n) are in `inputs/seeds/framework-lessons-2026-12-25.md`.

- **DEC-1** GraphQL becomes a full second contract, which contradicts ADR-006. An
  architecture change of its own records that first, and this EPIC starts after it. Because: the fit
  check refuses a development change that edits `architecture/`; tried with the real command, it
  answered "needs an architecture shape". So: `graphql-second-contract` writes ADR-020, which
  narrows ADR-006 (its REST half stands), and corrects the building-block table; this EPIC
  edits nothing under `architecture/`. Not: the record in this EPIC's first stage, as the first draft
  had it; it cannot pass.
- **DEC-2** A GraphQL client does not hold the whole document, so a full replace would
  silently delete what it did not select. Mutations are create, update, delete, and move where the
  class has a workflow; update changes only the slots it names (left out: unchanged; `null`: cleared).
  Update, delete and move require the version read. Because: every model-driven layer surveyed that
  writes updates this way (L-1), and the version check is known practice (L-3). So: one shared write
  call is added that reads, merges and replaces under that version. Not: replace alone, as REST has
  it; its cost is data loss by omission.
- **DEC-3** A second write surface can drift from the first. A mutation calls the write services REST
  and MCP call and decides nothing itself. Because: one decision point (`enforcement-in-the-core`),
  and the general advice is the same (L-9). So: no validation, access or version rule in a GraphQL
  module.
- **DEC-4** A refused write needs an error form. It answers `null` for its field and an
  entry in `errors` that carries the REST problem document, as a refused read does. Because: one error
  form on the surface, already published. Not: typed errors in the mutation's result, which most
  frameworks read here prefer (L-2); its cost is a second error form beside the first. In both cases
  mutation fields are nullable, so that one refusal does not hide the writes that succeeded.
- **DEC-5** The untyped `filter` finds mistakes late. Typed `where` and `orderBy` take its place, with
  one input object per slot and exactly the conditions a REST listing takes. Because: generic filter
  languages are warned against by their own authors (L-4). So: a new operator is a new listing
  condition on every surface, in its own change.
- **DEC-6** Pages by offset shift when data changes. A page takes the listing's own `cursor` and
  answers its `next_cursor`, beside `limit` and `offset`. Because: REST has it already and GraphQL
  only refuses it (L-6). Not: Relay connections; their cost is a second page shape for one client
  family.
- **DEC-7** Subscriptions need a transport. They use server-sent events on the GraphQL route, in the
  "distinct connections" mode of the graphql-sse protocol, on top of the existing event stream.
  Because: the token stays in the header, the stream already re-reads access and ends an old
  connection, and existing clients speak the protocol (L-10). Not: WebSocket; its cost is a second
  transport, the token in the first message and an origin check.
- **DEC-8** A client generator needs the schema. A command prints it as SDL and a how-to generates a
  client with a standard tool. Because: that is what the frameworks do (L-11). So: this reverses the
  "no SDL artefact" no-go of `gated-sparql-graphql`; the schema is still built at start-up and the SDL
  derived from it. Not: a route for the SDL, as the first draft had it; generators read introspection
  or a file.
- **DEC-9** The server library stays `graphql-core`. Because: it builds a schema from a model in
  code, prints it and runs subscriptions; the other libraries add a second source of types or a layer
  not needed (`gated-sparql-graphql` DEC-7 stands).
- **DEC-10** One request stays inside the tenant of its path. Because: the tenant is
  the security boundary of every surface.
- **DEC-11** Some model names are not valid in GraphQL. `-` becomes `_`; the model can state the
  GraphQL name itself; what is still invalid or clashes stops the start-up with a message that says
  how to name it. Because: TopBraid's rule, and a guessed name would change as the model grows (L-5).
  Not: automatic numbers or prefixes.
- **DEC-12** A write on a parent class is ambiguous. Only concrete classes that REST lets a client
  write have mutations; a class the service writes itself has none. Because: PostGraphile and
  Ontotext do the same (L-7), and `mcp_writes.py` already refuses the second kind.
- **DEC-13** A deployment that reads over GraphQL today must not start writing after an upgrade.
  Writes and deletes are two settings, off by default, as MCP has them (`allow_writes`,
  `allow_deletes`). With them off, the schema has no such mutation.
- **DEC-14** `filter` is removed in the release that brings `where`, with an upgrade
  note (**BREAKING**). Because: the endpoint is an optional extra, off by default, and two filter forms
  must be kept equal. Not: one release with both, `filter` marked deprecated.

## Rabbit-holes

- **What ADR-020 fixes.** The record states, in the owner's reading, what DEC-2, DEC-4 and DEC-10
  decide, that there is no GraphQL-LD and that the endpoint is off by default, and it cites those
  three by number. This EPIC cannot change any of them, or renumber them: that takes an architecture
  change and a new reading.
- **The page the record points to.** Three architecture pages say that
  `docs/modules/ROOT/pages/howto/graphql.adoc` tells what the endpoint serves today, and link to it by
  its title, "Read aggregates over GraphQL". The page keeps its path, and every stage brings it up to
  date in the same pull request. Its title stays, unless the PLAN finds that the links follow it.
- **The archive makes the record present.** ADR-020 names the parity table as its confirmation, and
  the rows ADR-0020 and DR-9 are planned with this change as `realised_by`. So the last stage closes
  with every row of the table passing, and the archive runs
  `make records-flip CHANGE=graphql-read-write`, which the fit check does not see.
- **A concrete parent class.** A GraphQL type is an object or an interface, never both. The object
  keeps the name clients use today and the interface gets another; the PLAN settles which parents
  become interfaces, mixins included.
- **Owned parts of several classes in an input.** An input cannot be an interface. The PLAN chooses
  the input form before it types anything else in stage 2.
- **Update and what the caller cannot see.** The merge must not drop a value hidden from the caller,
  and must not tell the caller that it is there. Owned parts and lists are replaced whole; no merging
  inside them.
- **Nested writes.** An input is one aggregate with its owned parts, as a REST body is. Changing a
  referenced aggregate inside another's mutation is out.
- **Several mutations in one request.** They run in order and each commits alone (L-8). A client that
  needs one transaction has `rp-transactions` on REST.
- **Resuming a subscription.** The protocol says nothing about it; the event stream can resume from a
  last event id. Offer that if it costs nothing, invent nothing.
- **Subscription filters.** Start with all changes of the tenant that the caller may read.

## No-gos

- No query or write across tenants; no store other than the tenant's own.
- No GraphQL-LD: no wire format, no query with a JSON-LD context.
- No access, validation or version decision in a GraphQL module; no surface less guarded than REST.
- No batch import, file upload, collection, comment, history or administration call over GraphQL: the
  contract covers aggregates.
- No Relay connections, federation, gateway or persisted queries.
- No server library other than `graphql-core`; no WebSocket transport; no cost weights.
- No GraphQL client generator of the toolkit's own.
- No new listing condition, store query or access rule.
- No change to a REST or MCP route, status or body; no partial update on REST.
- No edit under `architecture/` (DEC-1); the flip of the two rows is the archive's step.
- No consumer terms in package code, tests or pages.

---

## What Changes

- `rp-graphql-surface`: typed `where` and `orderBy` per served class, replacing `filter`
  (**BREAKING**); the listing's cursor; interfaces for parent classes; mapped names.
- `rp-graphql-surface`: a `Mutation` type with create, update, delete and move, behind two settings.
- `rp-graphql-surface`: a `Subscription` type over the tenant's changes.
- `rp-graphql-surface`: a command that prints the schema; a how-to for a generated client.
- Faults (`inputs/qa.md` S-4): a page survives an item deleted under it; the missing error-matrix
  tests; the condition list repeated between GraphQL and MCP.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-graphql-surface`: from a read-only endpoint to reads, writes, subscriptions and a published
  schema.

## Impact

- Code: `rdf_persistence/api/entrypoints/graphql_*.py`; the shared write calls (today in
  `mcp_writes.py`) with one new update call; two settings; one command for the SDL.
- API: `filter` is removed (**BREAKING**); the GraphQL route gains mutations and a
  server-sent-events answer.
- Dependencies: none new.
- Docs: `howto/graphql.adoc`, `architecture/api.adoc` and `architecture/access-control.adoc` under
  `docs/`, the answer "How do I read aggregates over GraphQL?" of `questions.adoc`, which says
  "read-only", the HTTP and settings reference, the upgrade notes.
- Not here: ADR-006, ADR-020 and the building-block table, which `graphql-second-contract`
  changes.

## As delivered

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 complete reads | #1286 | as shaped | a page item's version is read with its document (D-31); a fault of the Fuseki store in `contains` over a path is fixed, over REST too (D-26) |
| 2 writes | #1287 | as shaped | a class with no slot a client writes has no create or update (D-45); a document that holds an integer of about 22 digits or more cannot be updated, as REST refuses its read (D-42) |
| 3 subscriptions | #1288 | as shaped | none |
| 4 a published contract | #1289 | as shaped | with writes on, only a mutation may send large variables (D-69) |
| acceptance | #1290 | taken by the lead on the owner's standing words (D-74) | the owner did not type the verdict |
| docs | #1291 | three index pages and one slide (D-75) | none |

Of the success measure: the parity table is a file of its own, `tests/feature/graphql_parity.feature`,
beside the one the measure says it extends (D-18). A caller whose only right is on one aggregate uses
GraphQL for it, as over REST (D-20).

Left to the owner, unchanged here: section 7 of `evidence/acceptance-report.md`. The findings under
the floor are in issue #1285. Each D-n from D-21 on is in `evidence/decisions-log.md`, the earlier
ones in `design.md`.
