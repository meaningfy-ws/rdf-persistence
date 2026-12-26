<!-- Parents: driver DR-9; ADR-006 (API contract), row D-1 of the decision log.
     Seeds and questions: inputs/qa.md, inputs/seeds/. -->

# EPIC: GraphQL is a full second contract beside REST

**Golden-thread parent:** driver DR-9 (consumer need N-9), ADR-006.

**Starts after:** none. Its delivery needs the folder `openspec/changes/graphql-read-write/` on
`develop` (DEC-3).

**Extends:** `architecture/modules/architecture/pages/decisions/`, `decisions.csv`, `drivers.csv`.

## Why

ADR-006 says GraphQL is "the backup" of the REST contract, for deep nested reads, and the
building-block table calls it "read-only". On 2026-12-25 the owner decided otherwise: GraphQL becomes
a full second contract. The EPIC `graphql-read-write` builds it, but `make check-fit` refuses to
change the record from a development change. Until the record says so, that EPIC contradicts a present
decision and cannot be planned.

## Appetite

`SMALL`: one decision, recorded in the places that state it. No new concept, no code.

## Kind

`architecture`

## Solution outline

One new decision record, ADR-020 (row `ADR-0020`), says what GraphQL is from now on. ADR-006 keeps the
REST half of its decision, which still holds, and points to the new record for the GraphQL half. Each
other place that states the old position is corrected or points to ADR-020.

**What ADR-020 records.** GraphQL is a full API for aggregates beside REST, of equal standing, not a
backup: reads, writes, subscriptions and a published schema. A deployment still switches it on; it is
off by default. REST does not change. The consequences the owner settled with it:

| Consequence | Its cost, stated in the record |
|---|---|
| An update over GraphQL changes only the fields the client names | It differs from REST, which replaces the whole document |
| A refused write is reported in the `errors` list, with REST's problem document | A generated client gets no typed refusal |
| One request stays inside one tenant | A client that needs two tenants sends two requests |
| No GraphQL-LD | A client that thinks in RDF terms uses the gated SPARQL endpoint |

**Alternatives it weighs.** GraphQL stays a read-only backup (a client needs REST for every write);
GraphQL replaces REST (loses the `ETag`, the status codes and the RDF representations; nobody asked).

**Success measure.** Inputs: every sentence under `architecture/` that states GraphQL's position, and
the row D-1 of the decision log. Baseline: four places say "backup" or "read-only" as the position in
force: ADR-006, its row on the decisions page, the building-block table, the decision log. Target:
none does without pointing to ADR-020, and `make check-records`, `check-integrity` and `check-docs`
pass. Not allowed as a way to reach it: editing a present row in place; stating as built what
`graphql-read-write` has yet to build; recording the reading in the owner's place.

**Demo.** A reader opens the architecture page, finds the GraphQL row in the building blocks and
reaches in one click the decision that makes it a full contract. ADR-006 leads to the same page.

## Key decisions

- **DEC-1** The recorded decision is out of date. ADR-020 records that GraphQL is a full API
  beside REST, of equal standing, not a backup, with the four consequences above. Because: the owner
  decided it on 2026-12-25 (`inputs/seeds/owner-decision-2026-12-25.md`) and asked the same day for "a
  serious second" API next to REST (`inputs/seeds/owner-note-2026-12-25.md`). So: the record states the decision and its costs; how
  it is built stays in `graphql-read-write`.
- **DEC-2** ADR-006 holds two decisions, and only one changes. ADR-020 *narrows* ADR-006 and leaves
  the cell `supersedes` empty; ADR-006 gets one pointer in its status line. Because: that cell means
  the whole record is replaced, while the REST half still holds; ADR-005 narrowed ADR-006 in the same
  way. Not: replacing ADR-006 whole; its cost is the REST decision restated in a second place.
- **DEC-3** The contract is decided but not built. The new rows are *planned*, with `realised_by`
  naming `graphql-read-write`, and become present when that change is archived. Because: present means
  true now, and GraphQL writes nothing yet. So: a planned row must name a change that is open on
  `develop`, so the shaped proposal of `graphql-read-write` (pull request 1268) merges before this
  change is delivered. That EPIC may be planned on a planned decision, so its order holds. Not: naming
  this change; its archive would mark the contract present before anything is built.
- **DEC-4** The building-block row must stay true before and after `graphql-read-write`, which edits
  nothing under `architecture/`. It names the block as the second contract, cites ADR-020 and leaves
  what is served today to the page `howto/graphql.adoc`. Because: a list of what is built would be
  wrong the day the first stage merges.
- **DEC-5** An architecture decision traces to a driver by a relation cell. A planned DR-9 row beside
  the present one adds `ADR-0020` to `shapes`; its sentence does not change, since it already asks for
  a published contract, explicit errors and version-checked writes. Not: a new driver; no new need
  was stated.

## Rabbit-holes

- **The owner's reading.** The new rows need `read_by` and `read_on`, and the changed tables a new
  `make page-read`. Only the owner records these; the delivery stops there.
- **Editing the page of ADR-006.** The page of a present decision may change only for wording, named
  in a decision line of the PLAN. The pointer in its status line is that and nothing more.
- **How the decision is confirmed.** By the parity table of `graphql-read-write`, which does not exist
  yet. The PLAN writes a confirmation that is honest on the day it is read.

### Risks

| Id | Risk | Likelihood, harm | Answer |
|---|---|---|---|
| RISK-1 | `graphql-read-write` is dropped after this change merges, and the record promises a contract nobody builds | low, medium | Accept: the row stays planned and names that change, so `make check-records` fails when its folder goes |
| RISK-2 | A reader takes the planned decision for a built feature | medium, low | Mitigate: the status line of ADR-020 names the change that builds the contract, and both it and the building-block row point to what is served today |

## No-gos

- No code, setting, test or change of behaviour.
- No change to `rp-graphql-surface`: it describes what is built, and `graphql-read-write` changes it.
- No change to the REST half of ADR-006, nor to any other decision.
- No component, contract, node, risk or rule row: the endpoint lives in the component `api` and in the
  server that already exists.
- No decision here on the text filter, name mapping, transport, settings or library: they are
  `graphql-read-write`'s.
- No correction of `docs/modules/ROOT/pages/architecture/api.adoc` or `howto/graphql.adoc`: they
  describe the endpoint as built, and `graphql-read-write` lists them.
- No filling of the empty `shapes` cells of the other drivers.
- No release, and nothing in the consumer's repository.

---

## What Changes

- A new page `adr-020-graphql-second-contract.adoc`, with its row in `decisions.csv`, its line on the
  decisions page, its navigation entry and its question in `questions.adoc`.
- ADR-006 and its line on the decisions page: a pointer to ADR-020.
- The building-block table: the GraphQL row.
- `drivers.csv`: a planned DR-9 row that names the decision.
- The decision log, row D-1, column "Now": ADR-020 beside ADR-005.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None (`skip_specs: true`): no required behaviour changes.

## Impact

- Pages and tables under `architecture/`; three files under `docs/`. No code, API or dependency.
- `graphql-read-write` can be planned once this change is archived. Its own archive makes the planned
  rows present (`make records-flip CHANGE=graphql-read-write`).

## As delivered

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 the decision is recorded and read | #1276 | as shaped; the rows ADR-0020 and DR-9 are planned | the roadmap lead ran the recording on the owner's word, a departure from DEC-3 (D-9) |
| acceptance | #1282 | accepted by the owner with one exception (D-11) | criterion 6, no recording of the reading in the owner's place, does not pass as written (D-10) |

Not closed here: the rows ADR-0020 and DR-9 become present when `graphql-read-write` is archived
(DEC-3). Each D-n is in `evidence/decisions-log.md`.
