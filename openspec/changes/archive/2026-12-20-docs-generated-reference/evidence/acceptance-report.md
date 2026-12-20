# Acceptance report: docs-generated-reference

## In short
The toolkit's reference pages (settings, options, routes, the metamodel tables) used to be written by
hand and drifted from the code. They are now generated from the code, a check fails when a page goes
stale, every HTTP operation states what the caller needs ("Needs: ..."), and a new page tells an
adopter's coding agent what to read first.

## What was done
- Stage 1, PR #825: the hand-written tables became generated partials; `make check-docs` and
  `make check-generation` refuse stale or unused ones.
- Stage 2, PR #1110: a `Needs:` sentence on every operation, the routes table, `llms.txt`, the page for
  agents, the changelog and upgrade note, M1 re-run.

## How it was done
Each table has one source in code (descriptions, argparse help, route metadata). Generators write
partials that the pages include; checks compare them with the code on every PR.

## Decisions to vet
None open. DD-10 to DD-12 (M1 fix and re-run, rebase markers, review fixes) were taken in delivery and
are in `design.md`.

## Demo and assessment
Checked on `develop` at the close (2026-12-20): `make check-docs`, `make check-generation`,
`make check-map CHANGE=docs-generated-reference` and `make check-spec` (45 of 45) all pass.
Criteria of the proposal, all pass: tables generated and facts kept (M2, `docs-owed.md`); no stale
table (`check-docs`); metamodel fragments fresh (`check-generation`); no unused partial (check-docs
rule); an agent finds and uses the docs (M1, 3 of 3, `agent-read.md`); every operation has a need
sentence (the generator refuses otherwise, unit test); no consumer terms (`check-docs` scan).

## Measurements
M1: 3 of 3 questions answered from the right pages. M2: every old row traced to its source.

## Left open
The Open issues of `tasks.md` (spans and attributes, exit codes stay prose; tell three planners about
`Needs:`) move to the archive as they are, as do two small todos in `agent-read.md`. B17
(`docs-client-side`) may now start. No release.

## Your answer
Accepted in advance by the owner on 2026-12-20 (see `acceptance.md`).
