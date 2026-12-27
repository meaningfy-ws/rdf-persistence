# Acceptance report: how far the GraphQL contract reaches (`graphql-contract-scope`)

Written 2026-12-28 on `develop` at `d6eb63551`. **All eleven criteria pass.**

## 1. In short

The architecture pages said that GraphQL is a full API "for aggregates" (a document with its parts).
Nothing said whether that includes a document's history, its comments or search, and no record listed
what stays on REST. On 2026-12-27 the owner chose the wider scope. A new decision record, ADR-021, now
says what the GraphQL contract covers, names nine things that stay on REST, and adds one published JSON-LD
context, a file that lets a client read a document in an answer as RDF. Only documentation and record tables changed. The wider
API is not built yet: another change, `graphql-rest-coverage`, builds it, and the record says so.

## 2. What was done

One stage, [#1297](https://github.com/meaningfy-ws/rdf-persistence/pull/1297), after the plan
([#1296](https://github.com/meaningfy-ws/rdf-persistence/pull/1296)):

- wrote ADR-021, with its costs and the alternatives not taken;
- pointed to it from ADR-020 (the earlier decision), the list of decisions, the site's navigation and a
  new common question, "What does GraphQL leave to REST?";
- added two rows to the record tables, the decision and the need it serves (DR-9). Both are marked
  "planned" until `graphql-rest-coverage` is archived;
- recorded the owner's reading of the pages.

## 3. How it was done

The owner accepted the text before it was written into the pages ("Yes, as drafted"). A reviewer then
checked it for correctness and design, and found nothing critical. One remark led the owner to change a
wording. The owner's reading came after that change, and no page or row it covers has changed since.

## 4. Decisions to vet

Full text in the [decisions log](decisions-log.md).

- **"REST, not GraphQL" instead of "REST alone" (D-10).** The owner's wording, as the lead relays it; it
  had no new review. Recommendation: keep.
- **A remark left as it is (D-9).** ADR-021 does not say that a field the client renames falls outside
  the JSON-LD context. Recommendation: keep; `graphql-rest-coverage` settles the form of the context.
- **Who recorded the reading (D-11).** The lead reports that the owner ran the commands. The stage's
  worker found the three changed files and only committed them. Recommendation: keep.
- **One worker for the three tasks, and the branch name (D-7, D-8).** No consequence. Recommendation: keep.

## 5. Demo and assessment

The site was built from `d6eb63551` with `make build-docs`; the pages and links were read in the built
HTML by script, not clicked in a browser. The criteria are those of the proposal: its success measure,
the four ways it forbids, its demo, its limits and the scenarios of the
[feature file](../features/graphql-contract-scope.feature).

| # | Criterion | Evidence | Reading |
|---|---|---|---|
| 1 | ADR-021 says all three: the scope, what stays on REST, the JSON-LD context | Its Decision section: six groups, a numbered list of nine, one paragraph on the context with "no GraphQL-LD" | **pass** |
| 2 | ADR-020, the decisions page, the navigation and one common question lead to ADR-021 | A link in each: the status paragraph of ADR-020, two lines of the decisions page, `nav.adoc`, `questions.adoc` | **pass** |
| 3 | `make check-records`, `check-integrity` and `check-docs` pass with the rows ADR-0021 and DR-9 planned | All three pass on `d6eb63551`, `check-integrity` against `ff284bd17`, the commit before the stage. Both rows read `planned` | **pass** |
| 4 | Not allowed: editing a present row in place | The diff of #1297 only adds one row to `decisions.csv` and one to `drivers.csv` | **pass** |
| 5 | Not allowed: changing what ADR-020 decides | Its diff touches the status paragraph and the date it was checked; its Decision and Consequences are the same | **pass** |
| 6 | Not allowed: stating as built what `graphql-rest-coverage` has yet to build | Each added sentence on what GraphQL offers speaks of the contract. ADR-021 names the change that builds it, and points to what is served today | **pass** |
| 7 | Not allowed: recording the reading in the owner's place | The owner ran the commands: the lead reports it (D-11), and the repository alone cannot prove it. The commit that carries the reading, `47423989a`, holds exactly the three files | **pass** |
| 8 | Demo: from ADR-020, one link in the status paragraph opens ADR-021, which gives the scope, the nine things and how an answer is read as RDF | The link and the three parts are in the built pages | **pass** |
| 9 | The same nine things everywhere | ADR-021 and the common question each name nine, and each is one of the nine of `graphql-rest-coverage` DEC-4. The question shortens four of them | **pass** |
| 10 | The limits hold: no code, setting, test or behaviour changed, nor the specification `rp-graphql-surface`, the building-block table, the decision log or the two pages on what is built. No other decision changed, no component, contract, node, risk or rule row, no name or limit decided, no release | The 13 files of #1297 are pages, record tables, the reading record, the generated roadmap page and the change's own files. The stage released nothing | **pass** |
| 11 | The owner's reading is recorded | `make check-records` passes with both rows planned, read by the owner on 2026-12-27 | **pass** |

**The gate.** `make check-all` passed on `14e3040ee`; after it, only the hand-over note and the generated
roadmap page changed. A first run on `7d76fdb0a` was red: one unit test of 15386 timed out, with the
machine's load average between 16 and 25. It is the test of
[#271](https://github.com/meaningfy-ws/rdf-persistence/issues/271), and this change contains no code.
Between the two runs the branch took in only a `Makefile` change from `develop`.

**The check.** An independent verifier, an agent that did not write this report, tested each row against
the sources: none fails. It found six statements of the report wrong, too strong or incomplete; they are
corrected.

## 6. Measurements

| Measure | Before | Target | Now |
|---|---|---|---|
| Records that say the contract covers what hangs on an aggregate | 0 | 1 | 1 |
| Records that list what stays on REST | 0 | 1 | 1 |
| Records that decide a published JSON-LD context for the GraphQL names | 0 | 1 | 1 |

## 7. Left open

- `graphql-rest-coverage` must still be planned and built. The owner's word covers its plan; building it
  waits for the owner. If it is dropped, `make check-records` fails, by design (RISK-1).
- The test of #271 failed again, once. That issue is closed and says that a recurrence reopens it.

## 8. Your answer

The lead's delivery task applies your standing acceptance of 2026-12-20 when every criterion passes, and
every one does: see `acceptance.md` beside this report. To overrule it, reply
`reject graphql-contract-scope: <what is wrong>`.
