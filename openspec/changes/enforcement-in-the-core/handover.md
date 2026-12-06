# Hand-over: enforcement-in-the-core, before the epic close

## Done

- **Stage 1** (#838, #845; released in 0.32.0 and 0.33.0) and **the critical fix** (#855, DD-20).
- **Stage 2** (#883): access checked in a caller's session, below every surface.
- **Stage 3** (this PR, `feat!: bound service agents and assignees by the policy`): tasks 3.1 to
  3.5. A relation role holds for an aggregate's assignees only, on every surface and in the read
  headers (`CallerGuard.held`); a background job names its agent
  (`require_principal(..., *, agent)`, required, DD-38); the event stream's promises and an
  observer's queued command are pinned; the access docs are settled, with the Zitadel token
  exchange set-up and the impersonation warning (RISK-6, evidence/agent-token.md). The EPIC is
  reconciled (proposal.md, P-0004). Reviews: stage 3 and the epic-end review, triaged in DD-38;
  checker verdict pass. Gates: `make check-all` and `make test-containers` green.
- **#864** decided: the session's write shorthands stay (DD-39).

## Decided since the PLAN

DD-1 to DD-39 (design.md, Delivery decisions). DD-33: the lead decides as it would recommend and
merges on green local gates; DD-37: no coordinator was reachable at the stage closes, so the lead
took the reindex slot (after checking no other reindex ran) and merged its own PRs.

## Open

- **Owner items (nothing sent without consent):** 4.1, the note to MWBv2's owner; 4.2, the five
  changes `fine-grained-access` needs plus the re-parenting gap (DD-38) and B9's GraphQL through
  `kit.caller_session`. Drafts were shown to the owner in the epic session.
- **The acceptance demo** (the owner's: validation ends with a person).
- **Follow-ups under the floor** (DD-38): `relations_for` for the assignee test in three places;
  narrow `kit.rules` / `AccessPolicy.rules` or add `decide_verb`; a contract against `kit.session`
  for a caller; L23-S5 (Prohibition matching in one place); `test_assignee_condition`'s event
  loops; a route-level pin for an agent creating a tenant; the e2e agent-token test is unrun
  since its fix (it needs the live stack).
- **Open issues in tasks.md** that other changes carry: PROV `actedOnBehalfOf` (B8), a
  commit-time SHACL guard, relations beyond `assignee`, the `access.py` split (P-0059),
  `fine-grained-access`, B9, Q-25, revocation inside a long session.

## Next

The epic close: the acceptance demo, 4.1 and 4.2 with the owner, then archive the change
(`spec-stewardship`: sync the deltas into `openspec/specs/`, move the change to `archive/`).

## Prompt

Act as the team lead. Close openspec/changes/enforcement-in-the-core from handover.md: offer the
owner the acceptance demo, put 4.1 and 4.2 to the owner (send nothing without consent), then
archive the change with `spec-stewardship` in a branch off develop and merge on green
`make check-all` and `make check-spec`.
