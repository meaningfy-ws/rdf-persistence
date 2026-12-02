# Hand-over: generation-across-targets, after stage 2

## Done
Stage 1 (#648), PR #678, merged. Stage 2 (#651, `--reset-lock` and `reseeds`), PR on branch
`feat/reset-lock`, merged after this note on the owner's grant (local `make check-all` green; no
wait for GitHub CI).

## Decided since the PLAN
DD-1 to DD-7, the stage 1 and stage 2 review records (design.md, Delivery decisions).

## Open
- End-of-epic fix pass: R1-W1, R1-W3, R1-S1, R2-W2, R2-S1, R2-S2, R2-S3; full review: R2-W4 and
  the L4/L5 notes of stage 1. R1-W2 and R2-W3 (the same E-rows proven at unit and feature tier)
  are the owner's call.
- `make check-all` waits in the shared test queue: run it with the 2-hour background limit.

## Next
Stage 3 (#649, the project IRI check, BREAKING), task 0.1 then 3.1 (lead, alone). Read first:
tasks.md §3, design.md D-1, D-3, D-4, D-6, specs/rp-generation, the second Rule of
features/generation_across_targets.feature.

## Prompt
Act as the team lead. Deliver stage 3 of openspec/changes/generation-across-targets from
handover.md, on a new branch from develop.
