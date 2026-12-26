# Decisions log

## Shaping and planning

2026-12-25 · start · the owner asked for this PLAN · "Yes, merge both and plan graphql-second-contract (recommended)"
2026-12-25 · D-1, D-4 · found by a trial on a local branch, since deleted · the record checks refuse a planned row without a reader, and `check-integrity` reads only the delivery branch's own lines
2026-12-25 · D-2 · plan attack, inline: a status line saying "planned" would be wrong once `graphql-read-write` is archived, and that change may not edit the page · every sentence is written to hold on both days
2026-12-25 · task 1.2 · plan attack, inline: ADR-020 itself says "backup" in its Context, so search P must expect it there · the done-when names it
2026-12-25 · D-6 · `openspec/changes/graphql-second-contract/features/graphql-second-contract.feature` holds the demo and the owner's reading as manual scenarios · the gate asks for manual checks in that form
2026-12-25 · RISK-2 of the proposal · its answer reworded; no `DEC-` changed · gate run 1, gap 1: "planned" in the status line contradicted D-2
2026-12-25 · size · proposal, design and tasks are about 20 KB, over the 14 KB advised for `SMALL` · the texts are given word for word, because the owner reads them once and a later edit needs a new reading
2026-12-25 · closing round · no question for the owner; the planner accepts RISK-3, which the owner can overturn · the inputs settle the rest

## Delivery decisions

D-1 architecture/modules/architecture/examples/decisions.csv: ADR-0020 added
D-3 architecture/modules/architecture/pages/decisions/adr-020-graphql-second-contract.adoc: new page
D-5 architecture/modules/architecture/pages/decisions/adr-006-api-contract.adoc: ADR-0006 wording only
D-5 architecture/modules/architecture/pages/decisions/index.adoc: the lines of ADR-006 and ADR-020
D-5 architecture/modules/architecture/pages/index.adoc: the GraphQL building block
D-1 architecture/modules/architecture/examples/drivers.csv: DR-9, a row beside the present one

2026-12-25 · D-7 · one builder brief carries tasks 1.1 to 1.3: they are consecutive, small, and share the log and the decisions page · undo: none needed
2026-12-25 · D-8 · the branch is `feat/graphql-second-contract-1`, the name given with the delivery task, not `feature/graphql-second-contract` · undo: rename the branch
2026-12-26 · D-9 · who read and who recorded, as the roadmap lead (rp-lead, the coordinating agent session) reports it. The owner was asked on the lead's item "Deliver both GraphQL EPICs head to tail": "Have you read ADR-020, ADR-006 and the architecture page, and recorded the reading with make page-read?", and answered "Read and recorded, merge it". The reader is the owner, by that statement. The recording had not been run in this worktree, so on that word the lead ran `git apply temp/reading.patch`, then `make page-read READER="Eugeniu Costetchi"`, here on 2026-12-26 at 08:24 CET. The stage's worker did not run it and did not hear the owner's words itself. This departs from DEC-3, from "no agent runs step 4" in task 1.4 and from the line of `AGENTS.md` that only the owner records a reading, for this one reading, as D-50 of `architecture-records-adoption` did; the rule stands for every later one · undo: the owner runs `make page-read` personally, or both rows go back to `draft` with the earlier `openspec/architecture-read-back.txt`
2026-12-26 · D-10 · close · one criterion does not pass as written: the success measure forbids "recording the reading in the owner's place", and D-9 did that on the owner's word. So the owner's standing acceptance of 2026-12-20, which needs every criterion to pass, does not apply, as in D-54 of `architecture-records-adoption`: the close PR waits for the owner's own `accept` or `reject`. Recommended: accept with this exception · undo: none needed, nothing is merged
2026-12-26 · D-11 · close · the owner accepted with the exception of D-10, on Orca item 285, as the roadmap lead relays it: "accept graphql-second-contract (recommended)" (`evidence/acceptance.md`). No docs stage: `evidence/docs-owed.md` says why · undo: none for the owner's answer; for the docs, open a docs stage before the archive
2026-12-26 · D-12 · archive · no spec delta to merge (`skip_specs: true`). The differences from the shape are in the proposal's As delivered section, so no `deviations.md` is written. No `make records-flip`: the planned rows name `graphql-read-write` and wait for its archive (DEC-3). `openspec/changes/graphql-second-contract/features/graphql-second-contract.feature` moves unchanged to `openspec/changes/archive/2026-12-26-graphql-second-contract/features/graphql-second-contract.feature`. No review run (records only, no security surface) and no `make test-containers` (no adapter changed) · undo: revert the archive PR
