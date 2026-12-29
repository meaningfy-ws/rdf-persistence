<!-- Parents: openspec/specs/rp-graphql-surface; driver DR-9; ADR-020; the archived change
     graphql-read-write (its no-go on comments, history and collections is this EPIC's scope).
     Seeds and questions: inputs/qa.md, inputs/assessment.md, inputs/seeds/. -->

# EPIC: GraphQL covers most of the REST API

**Golden-thread parent:** capability `rp-graphql-surface`, driver DR-9, ADR-020.

**Starts after:** `graphql-contract-scope` archived (DEC-3).

**Extends:** `rdf_persistence/api/entrypoints/graphql_schema.py`, `graphql_mutations.py`,
`graphql_calls.py`, `graphql_types.py`; reuses `surface_reads.py`, `surface_writes.py`, the
`Collaboration` service (`rdf_persistence/collaboration/services/collaboration.py`) and the kit
calls `kit_files.py`, `kit_collaboration.py`, `kit_lookup.py`.

## Why

**The situation as it is** (`develop` at `88cc73ea6`). GraphQL does for one aggregate what REST
does: list, read, create, update, delete, move, follow changes. Everything else a user does with a
document needs REST. Of the 46 route capabilities of REST, GraphQL covers 5 and half-covers 4
(`inputs/assessment.md`, section 2). A client that chooses GraphQL still calls REST to:

- see who changed a document, what refers to it, and which collections hold it;
- read and write comments, hand a document over, take it or drop it;
- search across classes, or look a document up by its label;
- learn which actions the server will accept, so that it shows no button the server refuses;
- move a document of a class the service writes, delete a collection with its members, or change
  and delete a file's document.

The owner wants GraphQL to be a serious second API and plans to try it on a first client soon
(`inputs/qa.md`, S-1 and S-3). With the gaps above, that client would need two APIs for every screen.

## Appetite

**LARGE**, four stages and a small fifth. Each stage is of use when merged
alone. It widens one surface with fixed families of fields over service calls that exist. It adds no
store query, no access rule, no setting and no write path.

## Kind

`development`: it extends one existing surface in the existing layers, with its tests and docs.

## Solution outline

**How it should be.** A client does over GraphQL alone everything a user does with documents, except
sending and fetching file bytes. Whatever GraphQL refuses, REST refuses, for the same reason; whatever
it writes is stored as REST stores it. The owner chose this scope, *balanced* (DEC-1).

| Stage | What a client can do after it, with no later stage | Capabilities (assessment rows) |
|---|---|---|
| 1 Aggregates complete | Everything REST allows on one document, bytes aside: move a service-written class, delete a collection with its members, read `allowed_actions` and `held_roles`, change and delete a file's document, get the address of its content. Three known faults of the write path are fixed first (DEC-10) | 8, 9, X8, 22 as a pointer, 24, 25 |
| 2 Reads around an aggregate | Show the context of a document: history, moves made, assignments made, what refers to it, the collections that hold it, its members of any class, its comments | 10 to 15, 19 |
| 3 Collaboration writes | Discuss and hand over work: comment, reply, assign, take, drop, with the list of who can be assigned | 16, 17, 18, 20 |
| 4 Lookup and search | A search box: hits across classes, each a typed aggregate whose fields the client selects | 38, 39 |
| 5 A JSON-LD context for the field names | Read an aggregate of an answer as RDF | part of X1 |

**The order, and what it rests on.** The only client this repository shows is its own generated React
layer (`rdf_persistence_generation/templates/typescript/rp_react/`), which calls REST; its calls are
listed in `inputs/qa.md`. On every detail screen it reads `Allowed-Actions` and `Held-Roles`. Its
panels read the referrers, the comments and the moves made, and write moves and comments. It calls
no history, assignment, lookup or search route; its search box is a filtered listing, which GraphQL
has. So a client that moves from that layer to GraphQL needs stage 1 first, then the referrers,
comments and moves of stage 2, then the comments of stage 3. Nothing in the repository shows a need
for stage 4, so it is last; assignments ride with stage 3 because they share its switch and its
service. This is an inference from the toolkit's layer, not a consumer's stated need (DEC-2). To
confirm the order, the owner would name the client and supply the REST calls it makes today.

**Success measure.** Input: the parity table `tests/feature/graphql_parity.feature`, one row per
capability, run over REST and over GraphQL on the same model and data, in memory and against the
store container. Baseline today, as `inputs/assessment.md` counts: of the 46 route capabilities, 5
covered and 4 partly; the behaviour X8 missing. How many of them have a row today, the PLAN counts.
Target: 22 covered and 3 partly, of 46, and X8 covered. The three that stay partly covered, by
decision: the summary listing (row 3), the whole replace (6), the file content, given as an address
(22). Each capability added has a row with the same refusal and the same problem document on both
sides, and the same result: the same stored graph and activity for a write, the same items in the
same order with the same hidden count for a read whose items GraphQL types (DEC-8). Stage 5
adds one more row: invariant I-14 of `inputs/qa.md`. Not allowed as a way to reach it: a
GraphQL-only path that skips a check REST makes; an access, validation or version decision in a
GraphQL module; removing a row; marking a row `xfail`; counting a capability whose row runs in
memory only.

**Demo.** On the test library model (`tests/fixtures/library`, which has a workflow with assignees,
comments and collections), with GraphQL, its writes and its deletes on, in one GraphQL client and
with no REST call: open a book and see which actions are allowed; read who changed it and what
refers to it; write a comment for one role, and see as a caller without that role that the thread
does not hold it; take the book, then hand it to someone from the list of assignable people; find
it again through search and read its title in the same request; delete a collection with its
members.

## Key decisions

Rows and sections cited are those of `inputs/assessment.md`.

- **DEC-1** The assessment offers three scopes. The scope is *balanced*: what is inside the
  aggregate contract and what hangs on an aggregate. Because: the owner chose it on 2026-12-27
  (`inputs/qa.md`). So: stages 1 to 4; prefixes, administration, the batch and the upload handshake
  are no-gos.
- **DEC-2** No consumer has stated which gap it needs first. The stages follow what the toolkit's
  own React layer calls over REST. Because: the owner names two possible first clients and no list
  of needs, and this repository reads no consumer's code. So: the order stays until a client is
  named (the lead, 2026-12-27); a change of order before a stage is planned is no re-shape, since
  each stage stands alone.
- **DEC-3** ADR-020 decides "a full API for aggregates"; comments, history and search go beyond
  that wording. A SMALL architecture change, `graphql-contract-scope`, goes first: it records that
  the contract covers aggregates and what hangs on them, and what stays on REST (DEC-4). Because:
  the lead decided that the list is a recorded decision, and the fit check refuses a development
  change that edits `architecture/` (`graphql-read-write` DEC-1, tried with the real command). So:
  this EPIC edits nothing under `architecture/`. That change chooses the form: a present record is
  not edited in place, so it is a new record that widens ADR-020, as ADR-020 narrowed ADR-006. Its
  rows are planned and name this EPIC, so this proposal is on `develop` before that change is
  delivered, and this EPIC's archive makes them present (`make records-flip`), as in
  `graphql-second-contract` DEC-3. Neither change waits for the other's PLAN. Not: the record in
  this EPIC's first stage; it cannot pass.
- **DEC-4** A client must know what GraphQL does not offer. These stay on REST, by the lead's
  decision on the assessment's list, and `graphql-contract-scope` records them: file bytes up and
  down; the tenant dump and restore; the RDF representations and JSON-LD bodies; the streamed
  listing; the public model documents; listing and creating tenants; the whole replace and
  `If-Match: *`; tenant administration and grants; the atomic batch. Because: the first four do not
  fit one JSON answer, tenants are above the endpoint, the replace loses data by omission, and the
  last two carry the highest access risk or a second transaction rule (sections 3 and 6). So: to
  offer one of them later takes a new architecture decision. The prefix registry and an upload
  handshake are not on the list: they are out of this EPIC only, and a later change may add them.
- **DEC-5** Comments and assignments change no document, so they could have a switch of their own.
  They come with `allow_writes`; cascade and file deletes come with `allow_deletes`. Because: the
  lead decided it on the assessment's recommendation; a third switch is one more thing to set wrong. So: with a switch off, the schema
  has none of its mutations.
- **DEC-6** A second surface can drift from the first. Every new field calls the service call REST
  calls and decides nothing itself (`graphql-read-write` DEC-3). So: where REST states a need in its
  route, as `annotate` for a comment (`thread_routes.py`), the PLAN moves that statement to a call
  both surfaces share, and does not copy it.
- **DEC-7** History, comments and the like could be fields nested in every aggregate type. They are
  root query fields that take the aggregate's id. Because: the request budget counts aggregates, not
  store queries, so a nested `history` on a page of 200 would run 200 queries unseen; root fields are
  bounded per request already. Not: nested fields; their cost is a second budget.
- **DEC-8** A hit, a referrer or a member is a summary on REST. Over GraphQL it is typed as
  `RpAggregate`, read through the checked read a followed reference uses, and counted in the budget.
  Because: it is the one thing GraphQL does better here, and one read path keeps what a caller may
  see in one place.
- **DEC-9** `graphql-read-write` DEC-12 gives no mutation to a class the service writes. Such a
  class gets `move<T>` where it has a workflow, and still no create or update. Because: REST offers
  the move on every class under a workflow, and the edge's roles decide who may make it.
- **DEC-10** Issue 1285 lists findings under the floor; some grow with every new family. Three come
  first, in stage 1, because stage 1 edits the same functions: a class with two unrelated served
  ancestors, a stored move reported as refused, an input type with no field. Two come where they are
  first needed: one renderer for "a stored aggregate with its class and version" before stage 2
  types its items, and the parity world split before stage 1 adds rows. The rest stays in the
  issue, the two faults of the event stream and the other repeated rules included: this EPIC adds
  no subscription, no filter and no write form. This is narrower than the assessment's stage 0; the
  shaper settled it, as the lead asked.
- **DEC-11** New text and list arguments need the limits a request has. The maximum on "contains"
  texts and the bound on the size of an answer are built on `feature/graphql-request-limits` and are
  on `develop` before stage 1 is planned. Because: comments and history add free text to answers.
  So: this EPIC adds no limit; each new list argument takes an existing one, and each extra read
  counts in the existing budget of aggregates.
- **DEC-12** An answer is plain JSON with no way to read it as RDF. The service
  publishes one JSON-LD context for the GraphQL names of the aggregate types, as a public document
  beside `/context.jsonld`. With it, an aggregate object of an answer that selects `id` is JSON-LD.
  Because: the owner decided it on 2026-12-27, "as its small last stage" (`inputs/qa.md`); the
  names already equal the terms of the REST context but for mapped names, and it is model-derived
  data in a W3C form (`AGENTS.md`, principle 2). No client is recorded for it. So: it is
  derived at start-up from the name mapping the schema uses; `graphql-contract-scope` states it
  beside "no GraphQL-LD". Not: `@context` inside the answer; a GraphQL answer has a fixed form.

## Rabbit-holes

- **`allowed_actions` is not the value already at hand.** REST's headers come from the guard's
  `held`, the dropped GraphQL value from the policy (`inputs/qa.md`). The fields answer what the
  headers answer; the PLAN traces which call that is. They are fields of every aggregate, and an
  aggregate that selects `held_roles` costs its extra read in the budget (DEC-11).
- **Typed hits cost reads.** A search page of 50 hits is 50 checked reads. They count in the budget;
  a hit the caller may not read stays a counted hidden one, as on REST.
- **Comments have an audience.** The service filters by role. No type may give a second way to a
  comment: not through a referrer, a history entry or a nested field.
- **Who can be assigned lists people and roles.** Same need as REST, no wider.
- **File classes.** A file's document goes through `change_document` and `remove_with_files`, not
  through the aggregate write call; `content_url` is the REST address and gives no access by itself.
- **`If-Match` on assignments.** REST's `assign` takes a version, `take` and `drop` do not. Follow
  REST; add no version rule.
- **History types.** Reuse the `RpActivity` type of the subscription if it fits; do not invent a
  second form of an activity.
- **The parity world.** 997 lines today, and every stage adds rows. Split it once (DEC-10), keep
  each test in its lane, and move no assertion.
- **The JSON-LD envelope** (stage 5). `data`, the root fields, a page's `items`, `version` and a
  client's aliases are not terms. Promise the aggregate object; whether a whole answer can be made
  JSON-LD is the PLAN's to prove with a JSON-LD processor, or to leave out.
- **Public model documents.** A GraphQL-only client still fetches the shapes and workflows from
  their public addresses. That is by decision (DEC-4), not a gap.

## No-gos

Those of `graphql-read-write` stand, except "no … collection, comment, history … call over
GraphQL", which this EPIC lifts. Added or restated:

- No file bytes over GraphQL, neither multipart upload nor an upload handshake; no dump, restore or
  streamed listing; no RDF representation as a field.
- No tenant administration, grants, tenant listing or creation, and no prefix registry over GraphQL.
- No atomic batch and no transaction across mutation fields (DEC-4).
- No whole replace, no `If-Match: *`, no list of versions.
- No new setting or switch (DEC-5), no new limit (DEC-11), no new store query, access rule or
  listing condition.
- No nested history, comment or referrer field on an aggregate type (DEC-7).
- No summary read chosen by the selection (row 3), and no problem document for what the GraphQL
  types refuse (X6): both stay as they are.
- No GraphQL-LD: no query with a JSON-LD context, no RDF wire format. Stage 5 publishes a document
  and changes no answer.
- No change to a REST or MCP route, status or body. No GraphQL code in the generated React layer or
  the TypeScript client.
- No fix of an issue 1285 finding that DEC-10 does not name.
- No edit under `architecture/` (DEC-3). Nothing in a consumer's repository; no consumer terms in
  package code, tests or pages.

## Open questions

None. The four questions of the shaping (OQ-1 to OQ-4) were answered on 2026-12-27; each answer
and who gave it is in `inputs/qa.md`.

---

## What Changes

- `rp-graphql-surface`: `move<T>` for a class the service writes; `cascade` on the delete of a
  collection class; `allowed_actions` and `held_roles` on every aggregate; update and delete for file
  classes and `content_url` on them.
- `rp-graphql-surface`: root query fields for history, moves made, assignments made, referrers,
  collections of, members, comments and assignable people.
- `rp-graphql-surface`: mutations to comment, assign, take and drop, behind `allow_writes`.
- `rp-graphql-surface`: root query fields for lookup and search, with typed hits.
- `rp-graphql-surface`: a public JSON-LD context for the GraphQL names.
- Faults of issue 1285 named in DEC-10.
- `rp-discussion`: a role held only as an assignee counts for the comments of the assigned aggregate,
  over REST too (D-77, the owner's word).
- `rp-service-api`: the list of assignable people says who asks, and it and the comments say whether
  names were read (D-56, the owner's word).

**BREAKING** over GraphQL, all in the upgrade notes: `move<T>` is gone where REST offers no move (D-55)
and four fields that never had a value are gone (D-91), both on the owner's word; a model that uses one
of the toolkit's new `rp…` or `Rp…` names, or `allowed_actions`, `held_roles` or `content_url`, does not
start until it states another name (D-8, D-10, OQ-4). Everything else adds fields.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-graphql-surface`: from aggregates to aggregates and what hangs on them. The deltas are in
  `specs/rp-graphql-surface/spec.md`.
- `rp-discussion`: one requirement added (D-77).
- `rp-service-api`: one requirement added (D-56).

## Impact

- Code: `rdf_persistence/api/entrypoints/graphql_*.py`, `surface_reads.py`, `surface_writes.py`; the
  need of a comment moves from `thread_routes.py` to a shared call (DEC-6). Outside the
  entrypoints, stage 3 changed `discussion/services/discussion.py`, `access/services/identity.py` and
  the entrypoints' schema `rp_api_entrypoints.yaml` (D-56, D-77). No adapter changed.
- API: the GraphQL schema grows. REST changes in two places, on the owner's word (D-56, D-77). MCP
  answers a move that was stored but cannot be read back as stored (D-2).
- Dependencies: none new.
- Tests: `tests/feature/graphql_parity.feature` and its world, which is split (DEC-10).
- Docs: `howto/graphql.adoc`, `architecture/api.adoc` and the HTTP reference under `docs/`; the
  sentence that sends a client to REST for comments and history.
- Not here: ADR-020 and the record tables, which `graphql-contract-scope` changes; the two request
  limits and their upgrade note (DEC-11).

## As delivered

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 aggregates complete | #1323 | as shaped | a class with a required part that has nothing to send is created over REST only (D-39) |
| 2 reads around an aggregate | #1345 | as shaped | a move only where REST offers it (D-55) |
| 3 collaboration writes | #1357 | as shaped | who asks and whether names were read (D-56), and the comments for a role held only as an assignee (D-77), change REST too |
| 4 lookup and search | #1365 | as shaped | four always-empty fields removed (D-91); a list can still be ordered by their dates (D-97) |
| 5 a JSON-LD context | #1367 | as shaped | the promise holds within the limits the page names (D-108, D-110) |
| acceptance | #1368, #1369 | taken by the lead on the owner's standing words (D-117) | the owner has not answered the report |
| docs | #1370 | one page, `howto/graphql.adoc` (D-118) | none |

The success measure is met: 22 of the 46 capabilities covered, 3 partly, and X8.

Left out of this change: what section 7 of `evidence/acceptance-report.md` names, and the point of
D-118 on `assigned_to`. The findings under the floor and the points for the owner are in issue #1324.
Each D-n from D-19 on is in `evidence/decisions-log.md`, the earlier ones in `design.md`.
