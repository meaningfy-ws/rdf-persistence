<!-- SECONDARY INPUT: the shaping session of 2026-12-27. Never groomed. The EPIC (../proposal.md)
     is the shaped truth. -->

# Q&A record for graphql-contract-scope, session 2026-12-27

fit: 1 · architecture: it widens the decision of ADR-020 · consulted: DR-9, ADR-0006, ADR-0020, `architecture/modules/architecture/pages/index.adoc` (building-block table)

need: no · needed by `graphql-rest-coverage` DEC-3, which starts after this change is archived · extends `architecture/modules/architecture/pages/decisions/` · smallest: one decision record, the two rows that carry it and the four places that must point to it; left out: everything about how the fields are built

## Inputs read

- `seeds/owner-answers-2026-12-27.md`: the owner's answers and the lead's scope.
- `openspec/changes/graphql-rest-coverage/`: `proposal.md` (DEC-1, DEC-3, DEC-4, DEC-12),
  `inputs/qa.md`, `inputs/assessment.md`.
- The archived `graphql-second-contract` (`openspec/changes/archive/2026-12-26-graphql-second-contract/`):
  proposal, design, tasks, feature file, gate record and decisions log. It is the precedent.
- ADR-020, ADR-006, the decisions page, the building-block table, the record tables
  `decisions.csv` and `drivers.csv`, `questions.adoc`, `nav.adoc`.
- The record checks: `check_records.py`, `check_fit.py`, the description of `check_page.py`.

## Settled by the inputs

| Id | Fact | Source |
|---|---|---|
| S-1 | The scope of GraphQL is *balanced*: aggregates and what hangs on them | the owner, 2026-12-27 |
| S-2 | The service publishes a JSON-LD context for the GraphQL names, "as its small last stage" | the owner, 2026-12-27 |
| S-3 | This change goes first and is delivered: "Yes, merge and go ahead" | the owner, 2026-12-27 |
| S-4 | Nine things stay on REST alone | the lead, on the assessment's list (`graphql-rest-coverage` DEC-4) |
| S-5 | ADR-0020 and DR-9 are present rows; a present row is not edited, a row of the same id goes beside it | `decisions.csv`, `drivers.csv`, `living-specification` |
| S-6 | A planned row names an open change, its reader and the day; only the owner records a reading | `check_records.py`, `AGENTS.md` |
| S-7 | The page of a present decision may change for wording only, named in a decision line on the delivery branch | precedent D-4, found there by a trial |
| S-8 | The next free record is ADR-021, row `ADR-0021` | `decisions.csv`, the decisions folder |
| S-9 | The GraphQL field names are the terms of `/context.jsonld` but for mapped names; `version`, the page envelope and the `Rp…` types are not terms | the reader's check of 2026-12-27, recorded in `graphql-rest-coverage` `inputs/qa.md` |

## Questions

### Q: Do you accept the text of ADR-021 as the record? (answered by the owner, 2026-12-27)

**Asked in plain words.** GraphQL will be recorded as covering one document and everything around
it: its history, its comments, who holds it, what refers to it, and search. Nine things will be
recorded as REST only: file bytes, tenant dump and restore, the RDF representations, the streamed
listing, the public model documents, listing and creating tenants, the whole replace, tenant
administration, and the atomic batch. One JSON-LD context will be recorded for the GraphQL names;
there is still no GraphQL-LD. Is this the decision you want on the record?

**Where to read it.** The whole page is drafted in `../design.md`, section D-3; the lead's message
carries a link to its exact lines.

**Recommendation.** Yes, as drafted. The scope and the JSON-LD context are your own answers of
today. The list of nine is the lead's and is the only part you have not decided yourself: read
that list first. One point to weigh: the list is closed, so to offer one of the nine over GraphQL
later takes a new decision; the prefix registry and an upload handshake are on neither list, so a
later change may add them without one.

**Answer.** The owner, 2026-12-27, as the lead relays it. Asked: "Do you accept this text as the
architecture record for what GraphQL covers and what stays on REST?" Answered: "Yes, as drafted".
So 2026-12-27 is the date in D-3 and D-5 of the design. The yes accepts the wording only; the
reading of the delivered page and tables is recorded later, by the owner, with `make page-read`
(task 1.3).

**The plan.** Accepted at gate score 8.8: the owner accepts 8.7 or more
(`seeds/owner-answers-2026-12-27.md`, `../evidence/clarity-gate.md`).

## Taken as known, with no question

**Facts that must stay true:** no page says that GraphQL serves history, comments, search or a
JSON-LD context before it does (breaks: "the endpoint serves comments"); ADR-020 reads as before
but for one pointer; the list of what stays on REST names the same nine things in every place.

**What the change must prove:** the record checks pass after the owner's reading; a reader of
ADR-020 reaches ADR-021 in one click; the nine things of ADR-021 are the nine of
`graphql-rest-coverage` DEC-4.
