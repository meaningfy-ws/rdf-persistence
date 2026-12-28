<!-- Parents: driver DR-9; ADR-020 (GraphQL is a full API beside REST).
     Seeds and questions: inputs/qa.md, inputs/seeds/. -->

# EPIC: The GraphQL contract covers aggregates and what hangs on them

**Golden-thread parent:** driver DR-9 (consumer need N-9), ADR-020.

**Starts after:** none. Its delivery needs the folder `openspec/changes/graphql-rest-coverage/` on
`develop` (DEC-4); it is there since pull request 1294.

**Extends:** `architecture/modules/architecture/pages/decisions/`, `decisions.csv`, `drivers.csv`.

## Why

ADR-020 decides that GraphQL is a full API "for aggregates". On 2026-12-27 the owner chose a wider
scope: GraphQL also covers what hangs on an aggregate, such as its history, its comments and the
search that finds it, and it gets a JSON-LD context for its names. The EPIC `graphql-rest-coverage`
builds that, but `make check-fit` refuses to change the record from a development change. Until the
record says so, that EPIC goes beyond a present decision and cannot be planned. Nothing recorded
says what GraphQL will never offer, so a client cannot tell a gap from a decision.

## Appetite

`SMALL`: one decision, recorded in the places that must state it. No new concept, no code.

## Kind

`architecture`

## Solution outline

One new decision record, ADR-021 (row `ADR-0021`), widens ADR-020. ADR-020 keeps everything it
decides and gets one pointer to the new record. The decisions page, the navigation and the common
questions name the new record. The exact text of every edit is in `design.md`.

**What ADR-021 records.**

| Part | What it says | Whose decision |
|---|---|---|
| Scope | The contract covers aggregates and what hangs on them: the aggregate itself, what a caller may do with it, its context, the work on it, finding it, and the document of a file | the owner, 2026-12-27 |
| What stays on REST alone | Nine things, listed in DEC-2. To offer one over GraphQL takes a new decision | the lead, on the assessment's list; the owner's reading of the record confirms it |
| RDF | No GraphQL-LD. Beside that, one published JSON-LD context for the field names of the aggregate types; an answer keeps its form | the owner, 2026-12-27 |

**Alternatives it weighs.** Three: the contract stays at aggregates; the contract covers everything
REST does; `@context` inside the answer. Their reasons are in the record (`design.md`, D-3).

**Success measure.** Inputs: the pages and tables under `architecture/` that state what the GraphQL
contract covers, and `questions.adoc`. Baseline: one record, ADR-020, says "for aggregates"; no
place lists what stays on REST; no place names a JSON-LD context for GraphQL. Target: ADR-021 says
all three; ADR-020, the decisions page, the navigation and one common question lead to it; and
`make check-records`, `check-integrity` and `check-docs` pass with the rows ADR-0021 and DR-9
planned. Not allowed as a way to reach it: editing a present row in place; changing what ADR-020
decides; stating as built what `graphql-rest-coverage` has yet to build; recording the reading in
the owner's place.

**Demo.** A reader opens ADR-020, follows one link in its status paragraph and reads on ADR-021
what the contract covers, the nine things that stay on REST alone and how an answer is read as RDF.

## Key decisions

- **DEC-1** ADR-020 says "for aggregates", and the owner now wants more. ADR-021 records that the
  contract covers aggregates and what hangs on them. Because: the owner chose the scope *balanced*
  on 2026-12-27 (`inputs/seeds/owner-answers-2026-12-27.md`). So: the record names six groups and
  leaves each field to `graphql-rest-coverage`; the list of who can be assigned, which that EPIC
  builds, is in the group of work on an aggregate.
- **DEC-2** A client must know what the contract will not offer. ADR-021 lists what stays on REST
  alone: file bytes up and down; the dump and the restore of a tenant; the RDF representations and
  JSON-LD bodies; the streamed listing; the public model documents; listing and creating tenants;
  the whole replace of a document and the write that ignores the version; tenant administration and
  grants; the atomic batch. Because: it is `graphql-rest-coverage` DEC-4, the lead's decision on
  the assessment's list. So: to offer one of the nine later takes a new architecture decision; what
  is on neither list, as the prefix registry, is not decided. Not: an open list; a client could not
  rely on it.
- **DEC-3** ADR-020 leaves out GraphQL-LD and gives no way to read an answer as RDF. ADR-021 keeps
  "no GraphQL-LD" and adds one published JSON-LD context for the field names of the aggregate
  types. Because: the owner decided it on 2026-12-27, "as its small last stage"
  (`graphql-rest-coverage` DEC-12). So: the record promises the aggregate object of an answer, not
  the whole answer. Not: `@context` inside the answer.
- **DEC-4** The wider contract is decided, not built. The new rows are *planned*, with
  `realised_by` naming `graphql-rest-coverage`, and become present when that change is archived
  (`make records-flip`). Because: present means true now. Not: naming this change; its archive
  would mark the contract present before anything is built.
- **DEC-5** ADR-020 is a present record and still holds. ADR-021 *widens* it and leaves the cell
  `supersedes` empty; ADR-020 gets one pointer in its status paragraph and nothing else. Because:
  that cell means the whole record is replaced; ADR-020 narrowed ADR-006 in the same way. Not:
  editing the Decision of ADR-020; a present decision changes for wording only.
- **DEC-6** An architecture decision traces to a driver by a relation cell. A planned DR-9 row
  beside the present one names `ADR-0020 ADR-0021` in `shapes`; its sentence does not change. Not:
  a new driver; no new need was stated.

## Rabbit-holes

- **The owner's reading.** The new rows need `read_by` and `read_on`, and the changed tables a new
  `make page-read`. Only the owner records these; the delivery stops there.
- **Claiming what is not built.** The record is read before `graphql-rest-coverage` builds
  anything. Every sentence has the contract as its subject and holds on both days.
- **The list drifts.** Nine things are named in ADR-021, in one common question and in
  `graphql-rest-coverage`. They must be the same nine.

### Risks

| Id | Risk | Likelihood, harm | Answer |
|---|---|---|---|
| RISK-1 | `graphql-rest-coverage` is dropped after this change merges, and the record promises a contract nobody builds | low, medium | Accept: the rows stay planned and name that change, so `make check-records` fails when its folder goes |
| RISK-2 | A reader takes the planned decision for a built feature | medium, low | Mitigate: the status paragraph of ADR-021 names the change that builds it and points to what is served today |
| RISK-3 | A stage of `graphql-rest-coverage` is dropped, and the record covers more than is built | low, low | Accept: that EPIC's archive decides; a narrower contract takes a new record |

## No-gos

- No code, setting, test or change of behaviour.
- No change to `rp-graphql-surface`: `graphql-rest-coverage` changes it.
- No change to what ADR-020 or ADR-006 decides, nor to any other decision.
- No edit of the building-block table, of the decision log or of `howto/graphql.adoc` and
  `architecture/api.adoc`: the first two stay true as they are, the last two describe what is built.
- No component, contract, node, risk or rule row.
- No decision here on field names, limits, switches or the form of the JSON-LD context: they are
  `graphql-rest-coverage`'s.
- No release, and nothing in a consumer's repository.

## Open questions

One, for the owner: whether the text of ADR-021 is accepted as drafted (`inputs/qa.md`).

---

## What Changes

- A new page `adr-021-graphql-contract-scope.adoc`, with its row in `decisions.csv`, its line on
  the decisions page, its navigation entry and its question in `questions.adoc`.
- ADR-020 and its line on the decisions page: a pointer to ADR-021.
- `drivers.csv`: a planned DR-9 row that names both decisions.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None (`skip_specs: true`): no required behaviour changes.

## Impact

- Pages and tables under `architecture/`; two files under `docs/`. No code, API or dependency.
- `graphql-rest-coverage` can be planned once this change is archived. Its own archive makes the
  planned rows present (`make records-flip CHANGE=graphql-rest-coverage`).

## As delivered

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 the decision is recorded and read | #1297 | as shaped; the rows ADR-0021 and DR-9 are planned | the pages say "REST, not GraphQL" where the shape says "REST alone", the owner's wording (D-10) |

Not closed here: the rows ADR-0021 and DR-9 become present when `graphql-rest-coverage` is archived
(DEC-4). Each D-n is in `evidence/decisions-log.md`.
