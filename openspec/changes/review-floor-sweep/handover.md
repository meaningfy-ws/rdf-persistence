# Hand-over: review-floor-sweep, after stage 2

## Done
Stage 1, PR #676 (merged). Stage 2 (tasks 2.1 to 2.4), PR on `chore/review-floor-sweep-2`, merged
into `develop` after this note.

## Decided since the PLAN
D-18, D-19, D-20; S2-W1 re-labelled Critical and fixed; the rest under the floor (design.md,
Delivery decisions).

## Open
- The epic's full review (L1, L2, L3, L4+L5) runs once, on stage 3's PR (D-18).
- Issue edits after the stage 3 merge (tasks.md, Open issues).
- The reviewer contract does not take a repository rule (P-0005) as authority for a grouped pass;
  a `skillery-feedback` issue is offered to the owner.

## Next
Stage 3, task 3.1 (lead alone, the toy schema; `make generate`, `make refresh-served-golden`,
`make refresh-snapshot`, committed before builders). Read first: tasks.md §3, design.md D-12 to
D-17 and D-19, inputs/design-details.md D-12 to D-17. `write-rule-hidden-matches` and
`catalogue-port` may have edited `testkit/fakes.py` and the toy schema: rebase first.

## Prompt
Act as the team lead. Deliver stage 3 of openspec/changes/review-floor-sweep from handover.md, on
a new branch from `develop`.
