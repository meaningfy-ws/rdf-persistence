# Decisions log

## Shaping and planning

2026-12-27 · start · the owner asked for this change · "Yes, merge and go ahead", on OQ-2 of `graphql-rest-coverage`
2026-12-27 · DEC-5, D-1 · the form is a new record, ADR-021, with draft rows · ADR-0020 is a present row and is not edited; a planned row needs a reader no agent may write
2026-12-27 · DEC-6 · a second DR-9 row names both decisions in `shapes` · every decision traces to a driver; `check_records.py` splits a relation cell on spaces
2026-12-27 · D-2 · plan attack, inline: "the service publishes one JSON-LD context" would claim a built document · the subject is the contract, and "the service" joins the subjects INV-1 forbids
2026-12-27 · D-3 · plan attack, inline: the status date of a record whose list the lead chose · the date is the day the owner accepts the text, and the lead corrects it before task 1.1
2026-12-27 · D-5 · plan attack, inline: the building-block row and the decision log row D-1 stay true as they are · they are left out, two files fewer than the precedent
2026-12-27 · design, Context · no trial of the record checks: the planning worktree has no environment and `uv sync` is not allowed on the shared machine · the plan rests on the precedent's trial and names the two untried points, with an error-matrix row
2026-12-27 · D-3, tasks · gate runs 1 and 2 (8.7, then 8.8): the owner's answer on the text is a precondition of task 1.1, and the scope list names the aggregate itself and who can be assigned · `evidence/clarity-gate.md` lists every gap and its fix
2026-12-27 · D-6 · `openspec/changes/graphql-contract-scope/features/graphql-contract-scope.feature` holds the demo, two invariants and the owner's reading as manual scenarios · the gate asks for manual checks in that form
2026-12-27 · size · proposal, design and tasks are over the 14 KB advised for `SMALL` · the texts are given word for word, because the owner reads them before delivery and a later edit needs a new reading

## Delivery decisions

D-1 architecture/modules/architecture/examples/decisions.csv: ADR-0021 added
D-3 architecture/modules/architecture/pages/decisions/adr-021-graphql-contract-scope.adoc: new page
D-5 architecture/modules/architecture/pages/decisions/adr-020-graphql-second-contract.adoc: ADR-0020 wording only
D-5 architecture/modules/architecture/pages/decisions/index.adoc: the lines of ADR-020 and ADR-021
D-1 architecture/modules/architecture/examples/drivers.csv: DR-9, a row beside the present one

2026-12-27 · D-7 · one worker carries tasks 1.1 to 1.3, as the lead's delivery task says; the review goes to one fresh `code-reviewer` subagent, the review set of `SMALL` · undo: none needed
2026-12-27 · D-8 · the branch is `feat/graphql-contract-scope-1`, the name given with the delivery task, not `feature/graphql-contract-scope` · undo: rename the branch
2026-12-27 · D-9 · the review found nothing Critical, and the accepted text stays as it is. Two remarks on it go to the owner before the reading. One: "stay on REST alone" means "not over GraphQL", but the MCP surface also lists tenants (`docs/modules/ROOT/pages/howto/mcp.adoc`), so a reader could take "alone" too literally. Two: the JSON-LD sentence does not say that a field renamed by the client falls outside the context · undo: the owner asks for another wording, which changes D-3, D-5 and the pages before the reading
2026-12-27 · D-10 · the owner's answer to the first remark of D-9, as the lead relays it: change the wording first. In ADR-021 and in D-3 of the design, "REST alone" becomes "REST, not GraphQL" in the description, the sentence that opens the list and the consequence table; the nine things are the same. The second remark changes nothing · undo: put the three earlier sentences back in both files, before the reading
2026-12-27 · D-10, continued · it applies too to the pointer sentence of ADR-020 and the ADR-021 line of the decisions page, with their texts in D-5 of the design, as the lead confirms · undo: as above
2026-12-27 · D-11 · the owner applied `temp/reading.patch` and ran `make page-read` in the delivery worktree, as the lead reports it; the worker found the three changed files uncommitted there and only committed them · undo: none, the reading is the owner's
2026-12-27 · D-12 · the owner's answer, as the lead relays it, to the question whether GraphQL shall go on to cover everything a user does with documents: "Go ahead with record and plan". It covers this record and the PLAN of `graphql-rest-coverage`; building that change still waits for the owner's word · undo: none for the owner's answer
2026-12-28 · D-13 · close · every criterion passes, tested by an independent verifier, so the change is accepted on the owner's standing words of 2026-12-20, as the lead's delivery task orders ("Merge whatever possible, accept all, and execute next via bot"). The words name no EPIC; `evidence/acceptance.md` says so. No docs stage: `evidence/docs-owed.md` says why · undo: the owner answers `reject graphql-contract-scope: <what is wrong>`
2026-12-28 · D-14 · archive · no spec delta to merge (`skip_specs: true`). The one difference from the shape is in the proposal's As delivered section, so no `deviations.md` is written. No `make records-flip`: the planned rows name `graphql-rest-coverage` and wait for its archive (DEC-4). `openspec/changes/graphql-contract-scope/features/graphql-contract-scope.feature` moves unchanged to `openspec/changes/archive/2026-12-28-graphql-contract-scope/features/graphql-contract-scope.feature`. No review run (records only, no security surface) and no `make test-containers` (no adapter changed) · undo: revert the archive PR
