# Hand-over: framing-and-context-fixes, after stage 1

## Done
Stage 1 (the only stage), PR #660 (merged after this note). Both `make check-all` runs are in the
PR body.

## Decided since the PLAN
The re-plan (DEC-11, DEC-12, D-8, RISK-7, RISK-8; DEC-3, DEC-9, D-5, RISK-2 withdrawn; T1 and
the `framed_body` case of T2 dropped; T2 at 19/20 accepted), D-9 (design.md, Delivery decisions).
GitNexus `detect_changes` rated the branch CRITICAL, almost all through the generator's
`visit_slot` name match; the owner approved the merge.

## Open
- tasks.md Open issues: the 0.21.0 batch-write CHANGELOG entry; term collisions between
  non-identifier slots; pyld cannot process the API and toy services contexts (RISK-8); the
  consumer trace (D-12).
- Review findings under the floor: W1 to W4, S7 (design.md, Delivery decisions).
- The release is the owner's: the entries sit under *Unreleased*; release-please #638 reads 0.24.0.
- A repository rule conflicted with session hygiene: one fixer waited with `sleep`, against the
  never-poll habit (agents.adoc#never-poll); its work was checked and kept.

## Next
After the merge: archive (`openspec archive framing-and-context-fixes --yes`), row 30 of
`openspec/changes/README.md` to "delivered", comment on #640 and #612. Read first: tasks.md Open
issues.

## Prompt
Act as the team lead. Close framing-and-context-fixes from openspec/changes/framing-and-context-fixes/handover.md:
archive it, sync the specs, mark row 30 delivered, comment on #640 and #612.
