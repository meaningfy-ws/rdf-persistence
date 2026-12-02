# Hand-over: generation-across-targets, after stage 1

## Done
Stage 1 (#648, the UML converter writes `python_package` from its settings file), PR on branch
`feat/converter-python-package`, merged after this note on the owner's grant (local `make check-all`
green; no wait for GitHub CI).

## Decided since the PLAN
DD-1 to DD-7 and the stage 1 review record (design.md, Delivery decisions). DD-4 is settled: PR
#672 with `evidence/signoff.md` merged before this stage's PR.

## Open
- R1-W1, R1-W3, R1-S1 go to the end-of-epic fix pass; R1-W2 (cut the E-1 outline) is the owner's
  call, offered at the end.
- `make check-all` waits in the shared test queue (600 s to 1600 s per lane this stage): run it with
  the 2-hour background limit.

## Next
Stage 2 (#651, `--reset-lock`), task 0.1 then 2.1 (lead, alone). Read first: tasks.md §2, design.md
D-1 and D-5, specs/rp-schema-migrations, the third Rule of features/generation_across_targets.feature.

## Prompt
Act as the team lead. Deliver stage 2 of openspec/changes/generation-across-targets from
handover.md, on a new branch from develop.
