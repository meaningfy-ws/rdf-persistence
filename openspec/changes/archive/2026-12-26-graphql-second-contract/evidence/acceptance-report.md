# Acceptance report: GraphQL is a full API beside REST (`graphql-second-contract`)

Written 2026-12-26 on `develop` at `3f23e5e06`. **Eight of the nine criteria pass. One does not pass
as written** (criterion 6): an agent session, not the owner, ran the command that records the owner's
reading.

## 1. In short

The architecture pages called GraphQL a read-only backup of the REST API. On 2026-12-25 the owner
decided that it becomes a full API of equal standing. The pages now say so, in a new decision record,
ADR-020, and the older pages point to it. Only documentation and record tables changed. The full
GraphQL API itself is not built yet: another change, `graphql-read-write`, builds it, and the record
says so.

## 2. What was done

One stage, [#1276](https://github.com/meaningfy-ws/rdf-persistence/pull/1276):

- wrote ADR-020, with its costs and the alternatives not taken;
- pointed to it from ADR-006 (the earlier API decision), the list of decisions, the building-block
  table of the architecture page, the decision log and the common questions;
- added two rows to the record tables, the decision and the need it serves (DR-9). Both are marked
  "planned" until `graphql-read-write` is archived.

## 3. How it was done

The pages were written from texts fixed in the plan, then reviewed for correctness and design, with no
findings. The owner's reading was recorded after the review.

## 4. Decisions to vet

Full text in the [decisions log](decisions-log.md).

- **Who recorded your reading (D-9).** The plan says only you record it. The roadmap lead, an agent
  session, reports that it asked whether you had read the three pages and recorded the reading, and
  that you answered "Read and recorded, merge it". The recording had not been run in the delivery
  worktree, so the lead ran it in your name on 2026-12-26 at 08:24 CET. Neither the stage's worker nor
  the author of this report heard your words directly. Recommendation: confirm, or run
  `make page-read` yourself.
- **One brief for the three writing tasks (D-7).** No consequence for the result. Recommendation: keep.
- **Branch name (D-8).** The stage ran on `feat/graphql-second-contract-1`, not on the standard name.
  Recommendation: keep; the branch is merged.
- **A late reading would hold `graphql-read-write` (RISK-3).** The planner accepted this risk. The
  reading is recorded, so it no longer matters.

## 5. Demo and assessment

The site was built from `3f23e5e06` with `make build-docs`, and the links were read in the built HTML,
not clicked in a browser. The criteria are those of the proposal: its success measure, the three ways
it forbids, its demo and its limits.

| # | Criterion | Evidence | Reading |
|---|---|---|---|
| 1 | No place under `architecture/`, nor row D-1 of the decision log, gives "backup" or "read-only" as GraphQL's position without pointing to ADR-020 | `git grep -n -i -E 'backup\|read-only' -- architecture`: the GraphQL lines are on ADR-006, on ADR-020 and in the ADR-006 line of the decisions list, which links to ADR-020. ADR-006 links to it in its status. The building block no longer says either word. Row D-1 names ADR-020 in its last column | **pass** |
| 2 | `make check-records`, `check-integrity` and `check-docs` pass | #1276 reports `make check-all` passing on `3aae72bad`, and `check-records` and `check-integrity` by name. For this report `check-records` and `check-docs` passed again on `3f23e5e06` | **pass** |
| 3 | ADR-020 records the decision with its four consequences and their costs | Its Decision and Consequences sections | **pass** |
| 4 | Not allowed: editing a present row in place | The diff of #1276 only adds a row to `decisions.csv` and one to `drivers.csv` | **pass** |
| 5 | Not allowed: stating as built what `graphql-read-write` has yet to build | In ADR-020, the building block and the ADR-020 line of the list, each sentence on writes, subscriptions or a published schema speaks of the contract. The status of ADR-020 names the change that builds it | **pass** |
| 6 | Not allowed: recording the reading in the owner's place | The roadmap lead ran the patch and `make page-read` in the owner's name (D-9). The fourth scenario of the [feature file](../features/graphql-second-contract.feature) says that the owner does both. Its result holds: `make check-records` passes with both rows planned | **does not pass** |
| 7 | Demo: from the GraphQL building block, one click opens ADR-020 | The row links to ADR-020, and to the page that says what the endpoint serves today | **pass** |
| 8 | Demo: ADR-006 leads to the same page, and its Decision section reads as before | Its status paragraph links to ADR-020. The diff changes that paragraph only | **pass** |
| 9 | The limits hold: no code, setting, test or behaviour changed, nor the specification `rp-graphql-surface` | The 14 files of #1276 are pages, record tables, the reading record, the generated roadmap page and the change's own files | **pass** |

**Criterion 6.** The owner's word supports the reading itself, as the lead reports it. What does not
hold is who recorded it. This report cannot repair that: only the owner can confirm it or run the
command.

**Recommendation:** accept, with criterion 6 as an exception.

## 6. Measurements

| Measure | Before | Target | Now |
|---|---|---|---|
| Places that give "backup" or "read-only" as the position in force, without pointing to ADR-020 | 4 | 0 | 0 |

## 7. Left open

- `graphql-read-write` must still be planned and built. If it is dropped, `make check-records` fails,
  by design (RISK-1).
- The one-line description of ADR-006, which search engines show, still ends "GraphQL kept as a
  backup". The page itself points to ADR-020.
- `make check-setup` reports the shared rules one release behind (5.3.0, current 5.4.0). It is not a
  gate, and this change did not cause it.

## 8. Your answer

Reply `accept graphql-second-contract` (this accepts criterion 6 as an exception) or
`reject graphql-second-contract: <what is wrong>`.

Your standing acceptance of 2026-12-20 was not used: it needs every criterion to pass.
