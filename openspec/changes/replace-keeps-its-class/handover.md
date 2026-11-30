# Hand-over: replace-keeps-its-class, after stage 2

## Done
Stage 1 (tasks 1.0 to 1.6), PR #577, merged. Stage 2 (tasks 2.1 to 2.4), PR 2 (merged by the
watch-and-merge command after this note); it closes #540.

## Decided since the PLAN
D-12 to D-25 (design.md, Delivery decisions); the findings under the floor of stages 1 and 2 are
listed there. D-22 (owner): test runs only where they can tell something new; builders run their
own test files and `make lint check-quality`, no `make test-changed` or `make test-seed`; the lead
runs `make check-all` once per stage.

## Open
- D-18, D-20: GitNexus rates `document_response` CRITICAL and `Aggregates.replace` HIGH; for the
  owner's attention in the final report.
- Todo: one family helper (D-15, S1-W7), tasks.md *Open issues*.
- Findings under the floor go to one follow-up issue after stage 3.

## Next
Stage 3: 3.1 (confirming tests T10, T11, red), then 3.2 → 3.3 in parallel with 3.4 (TypeScript, a
builder in its own worktree off the stage-3 branch, running `make generate` there), 3.5, 3.6.
Read first: tasks.md §3, design.md D-7, D-8, D-9, D-15, D-22, specs/rp-service-api/spec.md (family
filters, `anyOf`) and specs/rp-generation/spec.md (`<Class>Family`). After stage 3: the full review
(D-17), the acceptance record, the archive PR, #540 closing comment check, worktrees removed.

## Prompt
Act as the team lead. Deliver stage 3 of openspec/changes/replace-keeps-its-class from handover.md,
in the worktree `.worktrees/replace-keeps-its-class-stage-3` off origin/develop.
