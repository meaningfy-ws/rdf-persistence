> Derives from: [`proposal.md`](proposal.md) (EPIC `graphql-contract-scope`), DEC-1 to DEC-6.

`REC`, `PAG`, `DOC` and search S are defined in `design.md`. No task touches a code symbol, so none
has an `impact` line. Each task also adds its lines of D-4 to `evidence/decisions-log.md`.

Two preconditions of task 1.1, checked by the lead. The owner has answered "yes" to the open
question of `inputs/qa.md`, and the date in D-3 and D-5 is the day of that answer; with no answer,
no task starts. The folder `openspec/changes/graphql-rest-coverage/` is on `develop`; if it is not,
the delivery stops and the lead asks the owner.

## 1. The decision is recorded and read

- [x] 1.1 Write ADR-021 with its row and its place in the navigation · D-1 · D-2 · D-3 · D-5 · DEC-1 · DEC-2 · DEC-3 · DEC-4
  Files: `PAG/decisions/adr-021-graphql-contract-scope.adoc`, `REC/decisions.csv`, `DOC/nav.adoc`
  Steps: copy the page of D-3 as it stands, with `<today>` filled in; add the first row of D-1
  last in the table; add the navigation line of D-5.
  Reuses: the form of `PAG/decisions/adr-020-graphql-second-contract.adoc`.
  Keep: every existing row; `supersedes` empty (DEC-5); not one word of D-3 changed.
  Done when: `make check-records` and `make check-docs` pass, and the page holds INV-1.
- [x] 1.2 Point ADR-020, the decisions page, the driver and the questions to ADR-021 · D-1 · D-5 · DEC-5 · DEC-6
  Files: `PAG/decisions/adr-020-graphql-second-contract.adoc`, `PAG/decisions/index.adoc`,
  `REC/drivers.csv`, `DOC/pages/questions.adoc`
  Steps: add the texts of D-5; add the second row of D-1 under the present DR-9 row, its title
  copied from that row.
  Reuses: the present DR-9 row; the question "Is GraphQL a backup of the REST API?" as the form.
  Keep: everything else on ADR-020 (INV-2); the present DR-9 row; the building-block table.
  Done when: `make check-records`, `make check-docs` and `make check-integrity` pass; INV-1, INV-2
  and INV-3 hold.
- [x] 1.3 The owner reads the page and records it · D-1 · D-6 · DEC-4
  Files: `REC/decisions.csv`, `REC/drivers.csv`, `openspec/architecture-read-back.txt`
  Steps:
  1. The lead has tasks 1.1 and 1.2 reviewed and the findings fixed, then builds the site with
     `make build-docs` and runs the first three scenarios of the feature file on `docs/build/site/`.
  2. The lead checks that `openspec/changes/graphql-rest-coverage/` is still on `develop`. The
     delivery stops. The owner reads ADR-021, ADR-020, the decisions page and the architecture
     page, whose tables the reading records, and says so.
  3. The same day the lead writes `temp/reading.patch` in the delivery worktree, not committed: in
     both rows `draft` becomes `planned`, `read_by` the owner's name as in
     `architecture/readers.txt`, `read_on` that day.
  4. The owner runs, in that worktree, `git apply temp/reading.patch` and
     `make page-read READER="<the same name>"`. On a later day, the lead first corrects `read_on`.
  5. The lead commits the three files and runs `make check-all` once.
  Reuses: `make page-read`.
  Keep: no agent runs step 4; no row or page is edited after it.
  Done when: `make check-all` passes with both rows `planned`, and the scenarios of
  `features/graphql-contract-scope.feature` hold.

## Roadmap

- [x] 1.1 · [x] 1.2 · [x] 1.3

## Verification

`make check-all` on the final head, `openspec validate graphql-contract-scope --strict`, and the
manual scenarios.
