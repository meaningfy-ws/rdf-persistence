# Hand-over: class-hierarchy-parts, after stage 2

## Done
Stage 2, "the rule's other users" (tasks 2.1 to 2.5, D-15), PR #783 (merged by the
watch-and-merge command after this note). Both build stages are done: stage 1 PR #764 (in 0.28.0),
stage 2 PR #783. One L2+L3 pass and one checker (pass); two findings re-labelled Critical and
lead-fixed (DD-20), every other one under the floor. `make check-all` passed on f34b9d73a; the
fix pass re-ran the checks it could break (P-0049, DD-20). proposal.md reconciled (Delivered,
P-0004).

## Decided since the PLAN
DD-1 to DD-20 (design.md, Delivery decisions), with the findings under the floor of both stages.

## Open
- The developer validates DD-1 to DD-20 at the acceptance (R-0007).
- #736 is still open on GitHub although #740 fixed it; its case passed here (DD-18): the
  developer may close it.
- Follow-ups 4.1 to 4.6 are drafted, not filed; the message to the first consumer (4.2) is
  drafted, not sent. Both in the stage-2 session's scratchpad
  (`/tmp/claude-1000/-home-lps-work-workspace-charm-rdf-persistence/edd6a896-4de5-414d-9409-953eb1cf0eab/scratchpad/followups-4.1-4.3-4.4.md`
  and `followups-4.5-4.6-and-4.2.md`; may be gone after a reboot). Each needs the developer's yes.
- `make check-all` took 66 minutes on the shared machine (unit 9 min, the rest queue and other
  sessions' load); the events-route flake (TC-36) timed out once under load (DD-19).
- The full review (L1, L2, L3 apart, L4+L5) named in the stage-1 note was not run: the developer's
  stage-2 brief set one L2+L3 pass and one checker. Whether to run it before the archive is the
  developer's.
- `epic-delivery` and the `code-reviewer` contract still list no L2+L3 group (DD-6): a skillery
  feedback item, not filed.

## Next
Acceptance (tasks.md §3): 3.1 the demo, a `@manual` feature
`tests/manual/class_hierarchy_parts_demo.feature` (DD-2) walking S1 to S11 on the toy and the
converter refusal on its fixture; the developer accepts or lists what is missing, and validates
DD-1 to DD-20. 3.2 is done by the two PRs (#669, #673, #670, #693, #694, #691 closed; mark row 43
of `openspec/changes/README.md` delivered). Then the archive in its own PR
(`openspec archive class-hierarchy-parts --yes`, then `make fix-spec-links`). No release (the
developer's). Read first: design.md Scenarios and Delivery decisions; proposal.md Delivered;
`epic-delivery` `references/verification-validation.md`.

## Prompt
Act as the team lead (`epic-delivery`) for the OpenSpec change `class-hierarchy-parts`, after its
last build stage, from openspec/changes/class-hierarchy-parts/handover.md. Work in a new worktree
`.worktrees/class-hierarchy-parts-accept` on a branch from origin/develop; never touch the main
checkout (P-0017). Run the acceptance demo (3.1) with me, record the verdict in
`evidence/acceptance.md`, show me DD-1 to DD-20 for validation, then archive the change in its own
PR. Follow-ups 4.1 to 4.6 and the consumer message are shown to me, never filed or sent.
