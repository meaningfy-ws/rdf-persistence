> Derives from: [`proposal.md`](proposal.md) (EPIC `graphql-second-contract`), DEC-1 to DEC-5.

`REC`, `PAG`, `LOG` and search P are defined in `design.md`. No task touches a code symbol, so none
has an `impact` line. Each task also adds its lines of D-4 to `evidence/decisions-log.md`. Before
task 1.1 the lead checks that the folder `openspec/changes/graphql-read-write/` is on `develop`; if
it is not, the delivery stops and the lead asks the owner.

## 1. The decision is recorded and read

- [ ] 1.1 Write ADR-020 with its row and its place in the navigation · D-1 · D-2 · D-3 · D-5 · DEC-1
  Files: `PAG/decisions/adr-020-graphql-second-contract.adoc`, `REC/decisions.csv`,
  `docs/modules/ROOT/nav.adoc`
  Reuses: the form of `PAG/decisions/adr-019-rdf-is-data.adoc`.
  Keep: every existing row; `supersedes` empty (DEC-2).
  Done when: `make check-records` and `make check-docs` pass, and the page holds INV-1.
- [ ] 1.2 Correct the three pages that state the old position · D-5 · DEC-2 · DEC-4
  Files: `PAG/decisions/adr-006-api-contract.adoc`, `PAG/decisions/index.adoc`, `PAG/index.adoc`
  Reuses: the existing rows and the status paragraph.
  Keep: everything else on ADR-006 (INV-2); the gated SPARQL row, which is read-only by design.
  Done when: of the lines search P finds, those about GraphQL are all on ADR-006, on ADR-020 or in
  the decisions-page line that points to ADR-020; INV-1 and INV-2 hold; `make check-docs` passes.
- [ ] 1.3 Link the driver, the decision log and the questions to ADR-020 · D-1 · D-5 · DEC-5
  Files: `REC/drivers.csv`, `LOG`, `docs/modules/ROOT/pages/questions.adoc`
  Reuses: the present DR-9 row, copied.
  Keep: the present DR-9 row; the log's column "Decision".
  Done when: `make check-records`, `make check-docs` and `make check-integrity` pass.
- [ ] 1.4 The owner reads the page and records it · D-1 · DEC-3
  Files: `REC/decisions.csv`, `REC/drivers.csv`, `openspec/architecture-read-back.txt`
  Steps:
  1. The lead has tasks 1.1 to 1.3 reviewed and the findings fixed, then builds the site with
     `make build-docs` and runs the first three scenarios of the feature file on `docs/build/site/`.
  2. The lead checks that `openspec/changes/graphql-read-write/` is still on `develop`, as before
     task 1.1. The delivery stops. The owner reads ADR-020, ADR-006 and the architecture page and says so.
  3. The same day the lead writes `temp/reading.patch` in the delivery worktree, not committed: in
     both rows `draft` becomes `planned`, `read_by` the owner's name as in
     `architecture/readers.txt`, `read_on` that day.
  4. The owner runs, in that worktree, `git apply temp/reading.patch` and
     `make page-read READER="<the same name>"`. On a later day, the lead first corrects `read_on`.
  5. The lead commits the three files and runs `make check-all` once.
  Reuses: `make page-read`.
  Keep: no agent runs step 4; no row or page is edited after it.
  Done when: `make check-all` passes with both rows `planned`, and the scenarios of
  `features/graphql-second-contract.feature` hold.

## Roadmap

- [ ] 1.1 · [ ] 1.2 · [ ] 1.3 · [ ] 1.4

## Verification

`make check-all` on the final head, `openspec validate graphql-second-contract --strict`, and the
manual scenarios.
