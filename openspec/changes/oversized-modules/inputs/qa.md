# Questions and answers

Secondary input. The planner ran as a dispatched worker and could not ask the owner a round, so
the seed's instructions are the only answers; every other choice is the planner's, marked
*assumed*, and the two that are the owner's are open (the proposal's *Open questions*).

| Id | Question | Answer | By |
|---|---|---|---|
| Q-1 | Which modules? | The seven of `CEILINGS`, counts verified on `14f0666a7` ([seed.md](seed.md)) | owner, 2026-12-20 |
| Q-2 | Which pattern? | `split-the-themes`: face and parts, no re-export, CHANGELOG lists each moved path | owner, 2026-12-20 |
| Q-3 | Does the layer move of #818 belong here? | The planner weighs it: stays separate (DEC-4) | owner asked for the weighing; planner decides, owner may overrule |
| Q-4 | Where in the roadmap, and after what? | Group `structure`, `starts_after: [model-extension]` | owner, 2026-12-20 |
| Q-5 | Overlap with `public-faces`? | Recorded in the proposal and the roadmap note: files shared, no order imposed | owner asked; planner records |
| Q-6 | Merge policy | Standing accept (owner, 2026-12-20): merge when `make validate`, `make lint` and the docs gates are green and review is done, unless an owner question is open | owner, 2026-12-20 |
| Q-7 | Can `Session` and `ServiceKit` reach 300 lines without a public break? | No: with every delegate cut to its first sentence they measure about 345 and 443 lines. Open question OQ-1 and OQ-2 | planner measured; owner decides |

## Invariants (the test-scenario interview, answered from the seed)

The EPIC moves code and stores nothing, so the invariants are the behaviours a move must not
change (the PLAN's INV-1 to INV-3). *Proposed, not confirmed* by the owner.

## Risks (the risk question, answered from the seed)

The world around the EPIC: another change edits the same file while a stage runs (`model-extension`,
`public-faces`); a split changes behaviour unseen. The PLAN's RISK-1 to RISK-5 hold them.
